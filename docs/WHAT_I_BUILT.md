# What I built, in plain language

**The app.** A small web page that runs on my laptop. An inspector picks a construction site, such as the
Comanche Road bridge over I-25 in Albuquerque, and the page answers four questions: which site this is, where the
rain was measured, why the site needs (or does not need) a storm inspection, and what the inspector should do next.
It can load a practice case in one click or take the inspector's own field notes. When the inspector is done, it
saves a one-file report with a map that opens on any computer, even without internet.

**The rule engine (plain Python).** This is the part that decides. It adds up hourly rain at the chosen weather station,
compares the 24-hour total with the permit's 0.25-inch trigger, works out the deadline for the storm inspection and the
next routine inspection, measures the distance from the site to the station, and checks whether the station's data are
complete and recent. If an hour of rain is missing, it says "unknown," never "zero." The same inputs always give the same
answer, and every run can be replayed later to prove that nothing was changed.

**Ollama (the local language model).** Ollama runs a small model on my laptop. It chooses the next allowed tool, proposes an exact cited checklist, and orders approved summary statement IDs. Python renders every summary statement. The model cannot supply any prose, numbers or statuses in that summary. Unknown IDs, missing or repeated statements, extra text and attempts to change the headline are rejected. If Ollama is unavailable, the run is explicitly labeled fixture replay. If its summary plan is rejected, the summary falls back to the deterministic order; the report records the rejection. The model never decides whether it rained.

**What the human inspector decides.** The inspector confirms whether the weather station really represents the site, goes to
the site, records what they see, classifies any problem, and approves or holds the draft. Only after a named person approves
does a draft go to the field-app outbox, and it is always marked as a draft. Completing and certifying the inspection stays
with the inspector of record in the real field app.
