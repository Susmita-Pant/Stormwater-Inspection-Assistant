# v3 Builder improvements

- Replaced substring-based validation of model-written text with an exact, constrained summary plan. The model receives canonical statements with stable IDs and returns only an ordered list. All statements must appear once, with the overall decision first; Python renders their exact text and citations. A model cannot alter or negate an approved claim or omit a required statement. This does not independently establish the truth of source inputs or correctness of the rule engine.
- Regression tests mutate valid statements with genuine citations: 28 instead of 0.28 inches, a claim of a dry gauge, and a claim that no inspection is necessary. Additional tests reject omitted, duplicate, invented, wrongly typed or reordered headline IDs and extra prose. A fake HTTP server exercises good and malicious replies; it is not a live model.
- Added a prominently visible historical six-site inspection due list to the app. The list is independent of interactive one-site cases. The dates are rendered in Mountain time.
- Removed user-entered free-text observations from the model's summary facts (retained separately in field notes); escaped rendered summary text in the browser. Unknown inspection history is no longer presented as a confirmed routine deadline in the summary. Display station distance consistently to two decimal places.
- Updated the panel script and regenerated sealed example outputs so code hashes agree with v3.

## Verification and outstanding work
- In the build environment: 69 discovered tests, 68 passed, 1 blocked (Streamlit unavailable; package install failed due to network access). No failures in the executed backend checks. Run the full test suite on the presentation computer; the updated UI was syntax-checked but not launched here.
- Real Ollama and live IEM retrieval were not verified in this environment. Mock HTTP tests and cached data tests are not live-service tests. Run `py check_ollama.py` and one real report export.
- Original Word report from Claude is not included as an updated report; use this changelog and the revised documentation to update it before submission.
- Domain lead must verify the actual permit coverage, NMDOT project source/coordinates, station representativeness, multi-day storm and trace handling, and contractor inspection system. The field-app adapter is simulated. Time-savings/energy assumptions are not measured operational outcomes. The Verifier must independently assess performance.
