// Read-only access for the Paystand team (dashboard at site/admin/). Pure JS, testable in node.
// Access = one personal code per person, kept in the Edge Function secret ADMIN_CODES:
//   "ana:long-random-code,luis:another-long-code"   (name:code, comma separated)
// Codes shorter than 16 characters are ignored, so a weak one cannot be set by mistake.

export const MIN_CODE_LEN = 16;
export const MAX_APPS = 1000;

export function parseCodes(secret) {
  const out = [];
  for (const part of String(secret || "").split(",")) {
    const i = part.indexOf(":");
    if (i < 1) continue;
    const name = part.slice(0, i).trim(), code = part.slice(i + 1).trim();
    if (name && code.length >= MIN_CODE_LEN) out.push({ name, code });
  }
  return out;
}

// Constant-time comparison of hashes: never compare the codes themselves with ===.
function sameHash(a, b) {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
// sha256: async (string) -> hex. Returns the person's name, or null.
export async function findViewer(codes, provided, sha256) {
  const p = String(provided || "");
  if (!p || p.length > 200) return null;
  const hp = await sha256(p);
  let who = null;
  for (const c of codes) if (sameHash(await sha256(c.code), hp)) who = c.name;   // no early exit
  return who;
}

// One application as the dashboard needs it. `files` rows come from application_files.
export function shapeApplication(row, files, eva) {
  return {
    application_id: row.application_id,
    finalized_at: row.finalized_at,
    created_at: row.created_at,
    profile: row.profile || null,
    route: row.route || null,
    answers: row.answers || {},
    files: (files || []).map((f) => ({ question: f.question, name: f.file_name, size: f.size_bytes, type: f.mime_type })),
    eva: shapeEva(eva),
  };
}

// Eva's result for one application (table eva_results), or null when Eva has not scored it yet.
// Only these fields leave the server; run_id is internal.
const EVA_COLORS = ["GREEN", "YELLOW", "RED", "PENDING"];
export function shapeEva(r) {
  if (!r || typeof r !== "object") return null;
  const num = (v) => (v === null || v === undefined || v === "" || isNaN(Number(v)) ? null : Number(v));
  const color = EVA_COLORS.includes(r.color) ? r.color : null;
  return {
    scored_at: r.scored_at || null,
    version: r.scorecard_version || null,
    score: num(r.total_score),
    max: num(r.score_max_available),
    color,
    color_by_score: EVA_COLORS.includes(r.color_by_score) ? r.color_by_score : null,
    hard_gates: String(r.hard_gates || ""),
    review_holds: String(r.review_holds || ""),
    info_notes: String(r.info_notes || ""),
  };
}

export function groupEva(rows) {
  const by = {};
  for (const r of rows || []) if (r && r.application_id) by[r.application_id] = r;
  return by;
}

export function groupFiles(rows) {
  const by = {};
  for (const f of rows || []) (by[f.application_id] = by[f.application_id] || []).push(f);
  return by;
}

// ---- Drafts (unfinished applications) ----
export const MAX_DRAFTS = 500;

// A draft as the dashboard needs it. The resume code is NEVER included: whoever has it can open and overwrite the
// applicant's draft. `id` is a short hash of the code, enough to link to a draft inside the dashboard.
export function shapeDraft(row, id) {
  const st = row.state && typeof row.state === "object" && !Array.isArray(row.state) ? row.state : {};
  const answers = st.answers && typeof st.answers === "object" && !Array.isArray(st.answers) ? st.answers : null;
  return {
    id,
    email: row.email || null,
    created_at: row.created_at,
    updated_at: row.updated_at,
    saved_sections: Array.isArray(row.saved_sections) ? row.saved_sections : [],
    files: st.files && typeof st.files === "object" && !Array.isArray(st.files) ? st.files : {},   // names only: drafts do not keep files
    answers,                                                  // newer drafts carry the answers as the form built them
    fields: answers ? null : (st.fields && typeof st.fields === "object" ? st.fields : {}),   // older drafts: control values to decode
  };
}
