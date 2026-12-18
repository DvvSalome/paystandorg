# Scorecard Rubric Reference — 2027 Grant Intake (v3)

**Purpose:** how Eva scores each 2027 application, so anyone can check a score
against the `Score_*` and `*_Reason` columns of the Scorecard tab. It is
deterministic: no LLM call is made in step 5 (SCORE), so the same answers get
the same score every time.

This replaces the earlier reference with 7 criteria (Mission 20, Pillar 15,
Measurability 15, Budget 10, Sustainability 10, Track record 20, Docs 10) and
cut-offs of 70/50. That version described the v2 form; the code and the form
moved to v3 in November 2026. `test_scoring_doc.py` fails if this file and
`data/scorecard_config.json` disagree on the weights or the cut-offs.

Source of truth: `intake_pipeline.py` (`step_score`) and
`data/scorecard_config.json`. Field IDs are the v3 form's.

---

## Total and colour

**100 points in 4 criteria:** Resilience fit 30, Measurable result 25,
Ability to deliver 20, Value and sustainability 25.

| Normalized score | Colour by score |
|---|---|
| 90 or more | GREEN |
| 70 to 89 | YELLOW |
| under 70 | RED |

Cut-offs live in `scorecard_config.json` → `semaphore` (`green: 90`,
`yellow: 70`). They were 70/50 until 17 Dec 2026 and were recalibrated against
the 21 applications Marisa reviewed, keeping the other 15 as a control. Check
them again after the first 2027 review round.

**Normalized score:** when a sub-criterion cannot be computed for the whole
cycle (today only cost per participant, if no cycle median exists), its points
leave the maximum and the total is scaled to 100. Both `Total_Score` and
`Total_Normalized` are written.

**The colour shown (`Semaforo`) can differ from the colour by score
(`Semaforo_By_Score`).** `Semaforo_Hold` always says why:

- **Hard gates → RED until a person releases them:** `ofac_flag` (a full
  OFAC match), `eligibility_incomplete`, `child_protection_missing`,
  `disclosure_present`, `missing_legal_name`.
- **Review holds → a GREEN by score shows YELLOW:** a partial OFAC match
  (`ofac_review`), an OFAC check that did not run (`ofac_not_checked`), a
  flag step that failed (`flags_error`, `flags_not_evaluated`), a required
  answer that is empty, and every flag in `SOFT_HOLD_FLAGS` (for example
  grant-funded sats, participants who look like the team, high-risk
  jurisdiction, prior-grant discrepancy, renewal without results, missing
  documents, a budget that does not add up, impact measured in price or
  downloads, a list of named participants, random text).
- **Information only, never changes the colour:** `template_text`,
  `measure_pillar_mismatch`, `partners_not_named`, `for_profit_applicant`,
  `participant_count_mismatch`, `same_person_multiple_apps`, an address that
  does not match, and the dependency ratio. Marisa asked that these inform the
  reviewer without blocking.

---

## 1. Resilience fit (30)

| Sub-criterion | Pts | Fields | Rule |
|---|---|---|---|
| Economic barrier | 8 | E4 | 3 parts: at least 15 words, names who is affected, names the financial problem. 3 parts = 8, 2 = 5, 1 = 2, 0 = 0 |
| Stage logic | 12 | E7, F1 | 4 if a stage can be inferred; 4 if F1 is one of the measures expected for that stage; 4 if E7 has both a number and a date |
| Real opportunity | 10 | E8, E9 | 5 if E8 names a concrete partner; 2 if E8 has at least 15 words; 3 if E9 selects a Bitcoin use, 1 if it only says "Other" |

Expected measures by stage: Awareness → Skills; Useful adoption → Access or
Skills; Local circulation → Commerce or Remittances; Resilience → Recovery.

## 2. Measurable result (25)

| Sub-criterion | Pts | Fields | Rule |
|---|---|---|---|
| Primary result | 8 | E7 | 4 for a quantity (2 if it counts outputs such as people trained or items published rather than an economic result) + 4 for a date |
| Baseline | 7 | F2 | 7 for a real value (a year or a date is not a value); 7 for an Inicial profile with a collection plan; 4 for an Establecida with only a plan; 2 for text without a value or plan |
| Target and verification | 6 | F3, F4 | 2 if F3 has a value, 2 if F3 has a date, 2 if F4 names a method (a bare "Other" does not count) |
| Milestones | 4 | E10 | 2 for three or more dated milestones, 2 if the evidence is named (report, photos, attendance list, registry…) |

## 3. Ability to deliver (20)

| Sub-criterion | Pts | Fields | Rule |
|---|---|---|---|
| Experience | 8 | F5, J1 | One judgement on the best source: 8 if F5 or J1 shows prior results with numbers (a year alone does not count); 3 if prior work is described without numbers; 4 for an Inicial with no history but a team-capacity answer; else 0. A 2026 renewal may skip F5 and be judged on J1 |
| Team capacity | 5 | H1 | Option 1 = 5, option 2 = 3, option 3 = 1 |
| Risks | 4 | E11 | 2 for a concrete risk, 2 for a mitigation |
| Participants | 3 | E5, E6 | 1 for a participant count above 0; 2 if E6 names at least two specific groups in 15 words or more. A list of named people earns nothing and is flagged |

## 4. Value and sustainability (25)

| Sub-criterion | Pts | Fields | Rule |
|---|---|---|---|
| Cost per participant | 7 | G2, E5 | G2 ÷ E5 against the cycle median (fixed at 183.33 for 2027): up to 1.5× the median = 7, up to 3× = 3, above = 0 |
| Other funders | 5 | G3 | 5 with at least one confirmed co-funder, 2 if all are pending or the status is unclear, 0 if Paystand.org is the only funder |
| Continuity | 10 | G7 | 4 if it describes what continues in 15 words or more, 3 if it names who sustains it, 3 if it names the resources |
| Budget coherence | 3 | G4 or G5 | Establecida: 3 if the G4 categories add up to G2. Inicial: 3 if G5 describes the uses of funds in 15 words or more, 1 if thin |

The **dependency ratio** (G2 ÷ last year's budget) is shown in
`Dependency_Note` as context and scores nothing (decision D5, Iván,
2026-11-10).

---

## How to verify a score

1. Open the intake sheet → Scorecard tab, find the row by App_ID.
2. Each `*_Reason` lists the parts in the order of the tables above, with the
   points each one earned.
3. If the colour differs from what the score suggests, read `Semaforo_Hold`.
4. To change a weight or a cut-off, edit `data/scorecard_config.json` and run
   the tests; the sub-weights are provisional until the board confirms them.
