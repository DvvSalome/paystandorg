-- Eva's results, one row per application, so the admin dashboard (and its Export CSV) can show them.
-- Eva writes it with the service-role key after it writes the Google Sheet; the Edge Function reads it.
-- Only codes and numbers live here (flag names, colours, scores), never applicant text.
create table if not exists eva_results (
  application_id      text primary key references applications (application_id) on delete cascade,
  scored_at           timestamptz not null default now(),
  run_id              text,
  scorecard_version   text,
  total_score         numeric,          -- points on the 100-point scale, normalized when a sub-criterion was deferred
  score_max_available numeric,
  color               text check (color in ('GREEN', 'YELLOW', 'RED', 'PENDING')),   -- final colour after gates and holds
  color_by_score      text check (color_by_score in ('GREEN', 'YELLOW', 'RED')),     -- colour by points alone
  hard_gates          text not null default '',   -- comma-separated flag codes, e.g. ofac_flag
  review_holds        text not null default '',   -- comma-separated codes that keep it out of green
  info_notes          text not null default ''    -- comma-separated codes that never block green
);
alter table eva_results enable row level security;
revoke all on eva_results from anon, authenticated;
grant  all on eva_results to service_role;
