# Final V5 — inspector-centered interface

- Removed academic banner and lab names from operator screens. Historical and sample data remain explicitly labeled.
- Dashboard: plain-English priorities, deficiency descriptions next to IDs, local timestamps, separate Nov 23 assessment.
- Inspection: sample scenario labels, automatic 48-hour search window with prior-inspection extension retained; assessment date/time remains available for cases with no visit. Invalid previous dates blocked before saving; unsaved forms cannot run.
- Main Albuquerque sample: Nov 18, 8 AM field visit; 10 AM assessment; real Nov 17 rain unchanged. Next steps acknowledge recorded visit and do not certify it.
- Report: consolidated corrective action, local deadlines, both permit citations, immediate action, repair plan and confirmation. Clear exceptional-review versus ordinary approval. Technical evidence collapsed; audit JSON remains accessible. Re-export required after human review.
- System admin: human-readable test and financial tables, case/run labels, technical logs in expanders. Financial calculations/assumptions unchanged.
- Ollama health-check JSON schema incorporates the user's verified Windows fix. Strict code-word validation retained.
- Fresh November audit and two fixture case examples; September archive retained. No original input rainfall or permit policy changes.
- Limits: build has no Streamlit or Ollama server; browser and actual model tests must be repeated on target laptop. Not independently verified for production compliance. No live vendor write. Confirm permission for post-freeze revisions.
