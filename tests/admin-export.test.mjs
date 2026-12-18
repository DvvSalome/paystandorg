// The dashboard's Export CSV (site/admin/admin.js) must add Eva's columns, leave them empty when Eva has not
// scored an application, and keep guarding against spreadsheet formulas. admin.js is a browser script, so this
// test reads exportCsv's column list from the source instead of running the page.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../site/admin/admin.js", import.meta.url), "utf8");
const fn = src.slice(src.indexOf("function exportCsv()"), src.indexOf("/* ---------- wiring"));
assert.ok(fn.length > 100, "exportCsv not found");
const want = ["eva_color", "eva_score", "eva_color_by_score", "eva_hard_gates", "eva_review_holds", "eva_info_notes", "eva_scored_at", "eva_scorecard"];
for (const c of want) assert.ok(fn.includes('"' + c + '"'), "missing CSV column " + c);
// Eva's columns come after the applicant's answers and files, so existing column positions do not move.
assert.ok(fn.indexOf('"files"') < fn.indexOf('"eva_color"'), "Eva columns must come after files");

// Run the helper the export uses on invented rows.
const evMatch = fn.match(/function ev\(a, k\) \{[^}]*\}/);
assert.ok(evMatch, "ev() helper not found");
const ev = new Function(evMatch[0] + "; return ev;")();
assert.equal(ev({ eva: null }, "color"), "");
assert.equal(ev({}, "color"), "");
assert.equal(ev({ eva: { score: 0 } }, "score"), 0);
assert.equal(ev({ eva: { color: "GREEN" } }, "color"), "GREEN");
assert.equal(ev({ eva: { score: null } }, "score"), "");

// The formula guard still covers every cell (Eva's codes never start with = + - @, but applicant text can).
const cell = src.slice(src.indexOf("function csvCell"), src.indexOf("function exportCsv"));
assert.ok(/\[=\+\\-@\\t\\r\]/.test(cell), "csvCell formula guard missing");
console.log("admin export: ok");
