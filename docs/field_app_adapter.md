# Field inspection app adapter (SIMULATED)

The Option 4 brief asks which inspection app or form the contractor uses and how the report gets into it.
**The team has not named the contractor's app yet.** This adapter is a labeled simulation that shows the
interface an integration needs; it does not connect to any vendor product.

| Direction | Folder | Content | Who triggers it |
|---|---|---|---|
| Read (export from field app) | `field_app_sim/export/<case>.json` | `simulated-field-app-export/1`: completed inspections signed by a named inspector, current visit fields, field findings, record source label | Written for each run from the practice case; the agent reads it back with `read_export()` |
| Write (draft import to field app) | `field_app_sim/outbox/<case>__<run>.json` | `simulated-field-app-draft-import/1`: sections of the EPA CGP inspection report template (site, inspector, date and times, weather, reason, controls with observed condition, corrective actions, certification left empty) | Only `governance.review_case()` after a named person chooses Approve. Status is always `DRAFT_PENDING_INSPECTOR`; `inspection_completed` is always false |

Enforcement: `export_draft_to_field_app` is tier 3 (human only) in `data/policy.json`, an invariant in
`governance.py` refuses any policy that lowers it, it is not an agent tool, and `write_outbox()` refuses
anything but a draft. Tests: `tests/test_inspector_app.py` (`test_human_only_field_app_write`, `test_policy_invariants`).

Export cadence assumed for the simulation: one export per practice run. A real deployment needs the actual app's
export format, cadence (for example nightly CSV or API), owner, and authentication. That is a Domain lead and
Adoption lead handoff; until it is done, "integration" in this project means this simulation.
