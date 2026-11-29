# Runbook

Exact install, Ollama, launch, test and export commands are in `START_HERE.txt`. This page explains
what each step does and what to do when it fails.

## The inspector workflow in the app
1. Pick a **study location** (six New Mexico locations; Albuquerque is the default) and a **construction site**.
   Albuquerque defaults to the Comanche Rd NE bridge at I-25. Other locations offer the six-site fixture point
   or a **Simulated worksite** you place by typing coordinates or clicking the schematic map. Points must sit in
   the location's practice area, an approximate rectangle that is not an official boundary.
2. Press **Generate practice case** (choose one of three presets) or **Enter field data**. Both open an editable
   form. Blank fields mean "not recorded", never "passed".
3. Read **where rain was measured**. The app lists nearby IEM gauges with each check met, failed, unknown or
   pending. The nearest qualifying gauge is pre-selected for review only. Type your name and press
   **Confirm station** if you have checked it represents the site; that confirmation is sealed in the run.
4. Press **Run agent**. The status box answers why the site was flagged or not; the next-steps list says what to do.
5. **Export HTML report**. The file is self-contained and opens offline. Export again after a review.
6. **Human review**: type a name, choose Hold or Approve. Approve writes a draft (never a completed inspection)
   to `field_app_sim/outbox/` (SIMULATED field app).

## Data and sources
- Rain: real IEM processed hourly precipitation, Nov 6–27 local dates plus UTC hour boundaries, stored unchanged as `sources/november_hourly.csv`. Main replay is Nov 16–22 MST. `data/rain.csv` is normalized hourly intervals. The source SHA-256 and download time are in `sources/november_hourly.meta.json`. Missing data are not filled.
- The original September archive is retained in `archive/september/` with its own code/data/audit. Date-selected practice uses the matching cache. November app presets never fall back to synthetic rain. The earlier synthetic presets are retained for regression testing only (`practice_cli.py --legacy-fixture`).
- Station list: `sources/NM_ASOS.geojson` (IEM). Permit: `sources/epa_2022_cgp.pdf`.
- Practice records: `practice/cases/`. Runs: `outputs/practice/<case>/<run>/` (sealed inputs, audit, report).

## When something fails
| Symptom | Fix |
|---|---|
| Sidebar says Ollama not reachable | Start the Ollama app or run `ollama serve`; press Recheck Ollama. Runs are labeled "Fixture replay" meanwhile. |
| Model not pulled | `ollama pull llama3.2:3b` (needs internet once). |
| First Ollama run is slow | Normal: the model loads. Warm it with `ollama run llama3.2:3b "READY"` before class. |
| `replay.py` says Input changed | A code or source file changed after that run. Rerun the case; old runs stay as evidence. |
| Live weather toggle shows "Live IEM download failed" | No internet; the cached snapshot is used and labeled. |
| "No qualifying station" | No gauge passed the checks; the case routes for review. This is a designed outcome. |
| Port 8501 busy | `py -m streamlit run app.py --server.port 8502` |

## Handoffs to teammates
- Domain lead: confirm the 10 km and 2 h screens, multi-day storm handling, and the real field app and form.
- Verifier: extend `tests/` into the graded evaluation suite (pass rates by category, adversarial cases).
- Adoption lead: replace assumed Lab 13 inputs with measured operator minutes and live Ollama energy.
