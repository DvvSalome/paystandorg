"""
Eva's results in Supabase (table eva_results), so the team dashboard's
Export CSV can show them next to each application.

One self-contained module, so it can be added to Eva's server without
touching the rest of the pipeline:

  * after the sheet is written, the pipeline calls
        eva_results.publish(applications, config, run_id, version)
  * once, to copy what the sheet already holds:
        python3 eva_results.py --environment production --backfill

Only codes and numbers go out (colour, score, flag names), never applicant
text. Off unless intake_sheets_config.json has
ingest.supabase.publish_results = true, and only on production runs. Never raises into the pipeline: the
sheet is already written when it runs.
"""
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TABLE = "eva_results"
DEFAULT_KEY_PATH = "~/.openclaw/secrets/supabase_service_key.txt"
COLORS = {"GREEN", "YELLOW", "RED", "PENDING"}
# Info-only notes: never block green (same list as P1_INFO_FLAGS in intake_pipeline.py).
INFO_FLAGS = [
    "participant_count_mismatch", "template_text", "measure_pillar_mismatch",
    "partners_not_named", "for_profit_applicant", "same_person_multiple_apps",
]
BATCH = 200


def _supabase_cfg(config):
    ing = (config or {}).get("ingest", {}) or {}
    return ing, (ing.get("supabase", {}) or {})


def enabled(config):
    """Only production runs write: a TEST run reads the same Supabase, and its
    results must not replace what the team sees in the dashboard."""
    ing, sb = _supabase_cfg(config)
    return ((ing.get("source") or "sheets").lower() == "supabase" and sb.get("publish_results") is True
            and (config or {}).get("active_env") == "production")


def _key(sb):
    try:
        k = Path(os.path.expanduser(sb.get("key_file", DEFAULT_KEY_PATH))).read_text().strip()
        return k or None
    except Exception:
        return None


HARD_GATES = {"ofac_flag", "eligibility_incomplete", "child_protection_missing",
              "disclosure_present", "missing_legal_name"}


def split_hold(hold):
    """
    Semaforo_Hold -> (hard gates, review holds), classified by code, not by
    position: 'ofac_flag; review: a, b:E4/F2' -> (['ofac_flag'], ['a', 'b:E4/F2']).
    The live server also writes labels such as 'verify documents: address_mismatch'
    and bare soft codes such as 'address_mismatch'; only the five hard-gate codes
    count as hard gates, everything else is a review hold.
    """
    gates, review = [], []
    for part in str(hold or "").split(";"):
        part = part.strip()
        if part.startswith("review:"):
            part = part[len("review:"):]
        for item in (x.strip() for x in part.split(",")):
            if not item:
                continue
            code = item.split(":")[-1].strip() if not item.startswith("required_answer_missing") else item
            (gates if code in HARD_GATES else review).append(item)
    return gates, review


def _num(v):
    if isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def result_record(app, run_id, version=""):
    """One eva_results row for an application, or None when it has no ID."""
    score = app.get("score") or {}
    app_id = str(app.get("app_id") or score.get("App_ID") or "").strip()
    if not app_id:
        return None
    flags = app.get("flags") or {}
    gates, review = split_hold(score.get("Semaforo_Hold", ""))
    color = str(score.get("Semaforo") or "PENDING").upper()
    if color not in COLORS:
        color = "PENDING"
    by_score = str(score.get("Semaforo_By_Score") or "").upper()
    if by_score not in ("GREEN", "YELLOW", "RED"):
        by_score = None
    total = score.get("Total_Normalized")
    if total in (None, ""):
        total = score.get("Total_Score")
    return {
        "application_id": app_id,
        "scored_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": str(run_id or ""),
        "scorecard_version": str(version or ""),
        "total_score": _num(total),
        "score_max_available": _num(score.get("Score_Max_Available")),
        "color": color,
        "color_by_score": by_score,
        "hard_gates": ", ".join(gates),
        "review_holds": ", ".join(review),
        "info_notes": ", ".join(k for k in INFO_FLAGS if flags.get(k) == "YES"),
    }


def _request(url, key, data=None, method="GET", prefer=None):
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if prefer:
        headers["Prefer"] = prefer
    return urllib.request.Request(url, data=data, method=method, headers=headers)


def known_ids(url, key, opener):
    """application_id of every completed application in Supabase."""
    with opener(_request(f"{url}/rest/v1/applications?select=application_id&status=eq.complete", key), timeout=30) as r:
        rows = json.loads(r.read().decode("utf-8"))
    return {x.get("application_id") for x in rows if isinstance(x, dict)}


def publish(applications, config, run_id, version="", opener=None):
    """
    Upsert Eva's results. Only IDs that exist in Supabase are sent: a
    generated or suffixed ID would make Supabase refuse the whole batch.
    Returns {"status": "skipped"|"ok"|"error", "sent": n, "error": str}.
    """
    if not enabled(config):
        return {"status": "skipped", "sent": 0, "error": ""}
    records = [r for r in (result_record(a, run_id, version) for a in applications or []) if r]
    if not records:
        return {"status": "ok", "sent": 0, "error": ""}
    _, sb = _supabase_cfg(config)
    try:
        url = (sb.get("url") or "").rstrip("/")
        key = _key(sb)
        if not url or not key:
            raise ValueError("supabase url or key not configured")
        open_url = opener or urllib.request.urlopen
        known = known_ids(url, key, open_url)
        records = [r for r in records if r["application_id"] in known]
        sent = 0
        for i in range(0, len(records), BATCH):
            chunk = records[i:i + BATCH]
            req = _request(f"{url}/rest/v1/{TABLE}?on_conflict=application_id", key,
                           json.dumps(chunk).encode("utf-8"), "POST",
                           "resolution=merge-duplicates,return=minimal")
            with open_url(req, timeout=30) as resp:
                code = getattr(resp, "status", 200)
                if code not in (200, 201, 204):
                    raise ValueError(f"Supabase answered {code}")
            sent += len(chunk)
        return {"status": "ok", "sent": sent, "error": ""}
    except Exception as e:
        return {"status": "error", "sent": 0, "error": f"{type(e).__name__}: {str(e)[:200]}"}


def apps_from_sheet_rows(score_rows, flag_rows):
    """Rebuild app dicts from the Scorecard and Flags tabs (first row = headers)."""
    def as_dicts(rows):
        if not rows:
            return []
        hdr = [str(h).strip() for h in rows[0]]
        return [{h: (r[i] if i < len(r) else "") for i, h in enumerate(hdr)} for r in rows[1:]]
    flags_by = {str(d.get("App_ID", "")).strip(): d for d in as_dicts(flag_rows)}
    apps = {}
    for d in as_dicts(score_rows):
        aid = str(d.get("App_ID", "")).strip()
        if aid:
            apps.pop(aid, None)          # the same ID twice: the later row is the newer score
            apps[aid] = {"app_id": aid, "score": d, "flags": flags_by.get(aid, {})}
    return list(apps.values())


def backfill(sheets_api, config, run_id, version="", score_tab="5. Scorecard", flags_tab="4. Flags", opener=None):
    sheet_id = config["active"]["intake_sheet_id"]

    def read(tab):
        return sheets_api.spreadsheets().values().get(spreadsheetId=sheet_id, range=f"'{tab}'").execute().get("values", [])
    apps = apps_from_sheet_rows(read(score_tab), read(flags_tab))
    print(f"  Sheet: {len(apps)} scored applications")
    return publish(apps, config, run_id, version, opener)


if __name__ == "__main__":
    import argparse
    import sys
    p = argparse.ArgumentParser(description="Copy Eva's results to Supabase eva_results")
    p.add_argument("--environment", choices=["test", "production"], default="test")
    p.add_argument("--backfill", action="store_true", help="Copy what the sheet already holds")
    a = p.parse_args()
    if not a.backfill:
        p.print_help()
        sys.exit(1)
    sys.path.insert(0, str(Path(__file__).parent))
    import intake_pipeline as ip
    cfg = ip.load_config()
    cfg["active"] = cfg[a.environment]
    cfg["active_env"] = a.environment
    res = backfill(ip.get_sheets_service(), cfg, "backfill-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"),
                   (ip.load_scorecard_config() or {}).get("_version", ""))
    print(f"eva_results: {res}")
    sys.exit(0 if res["status"] in ("ok", "skipped") else 1)
