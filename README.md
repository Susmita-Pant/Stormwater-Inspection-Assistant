# Stormwater Inspection Assistant

**Know when an inspection is due, record site conditions, and prepare a clear inspection report.**

The Stormwater Inspection Assistant is a local application for construction stormwater inspectors and compliance managers. It brings rainfall records, inspection schedules, site-specific checklists, corrective actions and reporting into one workflow.

The application prepares and checks drafts. The inspector remains responsible for field observations, engineering judgment, approval of corrective actions and inspection certification.

## 1. Start the application

For first-time installation and troubleshooting, follow [START_HERE.txt](START_HERE.txt). You will need Python 3.11 (recommended) and Ollama with the `llama3.2:3b` model for live AI-assisted recommendations. Fixture mode can run without Ollama.

**Already installed?** Open PowerShell in the project folder (the folder containing `app.py`) and run:

```powershell
$py = "$HOME\sw_env\Scripts\python.exe"
& $py -m streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser if it does not open automatically. To stop the application, press `Ctrl+C` in PowerShell. You do not need to reinstall packages each time.

## 2. Find your way around

| Page | What you can do |
| --- | --- |
| **Dashboard** | See the inspection due list, overdue obligations and priority issues across construction sites. |
| **Inspection** | Select a site, record field observations, review rainfall information and prepare an assessment. |
| **Review & reports** | Check the assessment, review corrective actions, record human decisions and export an inspection report. |
| **System admin** | Review test results, AI performance, audit records, governance checks and cost assumptions. Mainly for managers and technical staff. |

## 3. Understand the dashboard

Start here to decide which sites need attention. Each site can have more than one inspection obligation: a routine inspection and, where the applicable schedule requires it, an additional storm inspection.

| Attention level | What it means | What you should do |
| --- | --- | --- |
| **Normal** | No exceptional issue or additional action identified. | Continue the regular inspection schedule. |
| **Action** | A known task is required, such as a storm inspection or an open repair. | Complete the task by its deadline and record the result. |
| **Review** | Information is missing, uncertain or requires confirmation. | Check the evidence and resolve the uncertainty before relying on the draft. |
| **Urgent** | A serious or time-sensitive issue, such as a possible discharge or overdue inspection. | Contact the responsible inspector or compliance manager promptly and follow applicable procedures. |

A site's overall status reflects its most serious issue. Deficiency IDs such as `D01` identify records for tracking; they do not indicate severity. Read the associated description and deadline. These attention labels guide work and are not official regulatory determinations.

**About the demonstration dates:** The dashboard is a saved weekly assessment of six sites in New Mexico, using real rainfall from November 16–22, 2026, evaluated at midnight MST on November 23. It shows seven inspection obligations, one overdue storm inspection and two sites needing exceptional review. The separate individual inspection examples have their own assessment dates and do not update this saved dashboard. Neither screen represents today's conditions unless supported by appropriately dated inputs and observations.

## 4. Prepare an inspection report

Follow these steps in order.

### Step 1 — Select your site

Click **Start an inspection** or open **Inspection** in the sidebar. Select the study location and construction site. For the main demonstration, choose Albuquerque and the Comanche Road NE / I-25 site.

Choose **Enter field data** to enter observations, or **Generate practice case** to try a ready-made sample. The sample scenarios are:

| Sample scenario | When to use it |
| --- | --- |
| Before a storm inspection | Check the rainfall trigger, deadline and checklist before a field visit. |
| After a field visit — damaged silt fence | Practice the complete reporting and corrective-action workflow. |
| Routine schedule — no qualifying storm | See how routine inspections remain due even when rainfall does not trigger an additional inspection. |

For the main demonstration, select the second scenario. In the sidebar, select **Ollama (local model)** under **Draft with** and leave **Try live IEM download** off. The cached rainfall is real historical weather. The practice field observations are simulated.

### Step 2 — Record field information

Check the inspection date and time, inspector name, prior completed inspection and applicable inspection schedule. Record the condition of each control measure and describe any deficiency. Confirm the deficiency classification only when supported by your assessment. Indicate whether a possible discharge was observed.

Click **Save field data**. Missing observations mean *not recorded*, not *working* or *passed*. Saving information does not complete or certify an inspection.

### Step 3 — Check the weather station

Review the suggested station, distance from the site, rainfall coverage and station checks. A nearby gauge is not automatically representative of site conditions. Confirm station suitability using appropriate local evidence and enter your name with **Confirm station**. For a practice case, any such approval is simulated and must not be represented as an actual field determination.

The application keeps missing rainfall observations as missing. It does not assume that no rain occurred. The rainfall history is selected automatically, including necessary lookback for rolling 24-hour totals; the app flags unresolved history or uncertain conditions.

### Step 4 — Run the assessment

Click **Run agent**. The application evaluates rainfall and inspection schedules, retrieves the site-specific Stormwater Pollution Prevention Plan (SWPPP) checklist, calculates corrective-action deadlines and prepares a draft. It then opens **Review & reports**.

Check the attention level, reasons, next steps, field findings, station map and cited checklist. If a field visit has already been recorded, review the draft rather than treating the visit as automatically complete.

### Step 5 — Review corrective actions and escalations

For each deficiency, check the observed problem, immediate action, recommended repair, documentation deadline, repair deadline and source references. If a repair suggestion is offered, review or edit it, enter the inspector name requested by the form, add supporting evidence if available, check the confirmation box and click **Confirm corrective action**.

Confirming an action plan does **not** confirm that the repair is finished. Where an exceptional review or urgent escalation is identified, resolve the stated uncertainty or serious issue with the responsible person. Do not approve a draft simply to clear a warning. Even when there is no exceptional escalation, normal human review is still required.

### Step 6 — Approve or hold the draft, then export

In **Human review of this draft**, enter the reviewer name, choose **Hold** or **Approve draft for simulated field-app transfer**, and click **Record review**. Approval is subject to the application's review gates. An allowed transfer writes a draft to `field_app_sim/outbox/`; it does not send anything to a real vendor system or certify the inspection.

Click **Export HTML report**, then **Download the exported report**. The report opens offline in a browser and includes site information, rainfall evidence, inspection obligations, field findings, corrective actions, relevant citations and human-review status. Export again after a review or action-plan change so the downloaded report reflects the current record.

## 5. How decisions are made

| Python — engineering logic | Ollama — AI assistance | Inspector — human authority |
| --- | --- | --- |
| Rainfall checks, inspection deadlines, corrective-action deadlines, source retrieval, validation and escalation rules. | Bounded tool selection and selection of source-supported repair suggestions when eligible. | Site observations, gauge suitability, deficiency classification, action-plan review, draft disposition and certification. |

Python assembles the cited checklist and factual summary. The model cannot choose its own engineering threshold or deadline, bypass required checks, invent an approved field observation or mark an inspection complete. Fixture replay uses predefined responses and does not constitute live AI inference.

## 6. For the project team

This repository is the Builder implementation for **CIVE 580C8, Option 4 — Construction stormwater inspection agent**. Each role has a separate owner; the supporting tools do not replace independent domain, verification or adoption work.

| Role | Owner | Responsibility and starting files |
| --- | --- | --- |
| Builder | Susmita Pant | Code, tools, orchestration and runbook. Start with `app.py`, `agent.py`, `RUNBOOK.md`. |
| Domain Lead | To be filled by the team | Validate permit applicability, engineering rules, deadlines, site plans, station suitability and intended field-app integration. Start with `engine.py`, `data/policy.json`, `sources/`. |
| Verifier | To be filled by the team | Independent evaluation, adversarial cases and failure register. Start with `tests/`, `fixtures/`, `archive/september/` and `outputs/`. |
| Adoption Lead | To be filled by the team | Timing study, cost assumptions, financial model, adoption brief and pitch. Start with `economics/` and System admin. |

Work in separate branches and coordinate before merging. Preserve source data and sealed audit evidence; do not upload virtual environments, credentials or private inspection information. Obtain instructor approval for revisions after the course code freeze.

### Documentation and evidence

- [START_HERE.txt](START_HERE.txt) — installation, launch and verification commands.
- [RUNBOOK.md](RUNBOOK.md) — operating instructions and troubleshooting.
- [Inspector and Builder guide](docs/V5_USER_GUIDE.md) — detailed workflow and implementation notes.
- [Demonstration script](docs/DEMO_SCRIPT.md) — suggested panel walkthrough.
- [Source provenance](sources/README.md) — rainfall, permit and teaching-data sources.
- [Economic handoff](economics/november_replay_evidence.md) — evidence and limitations for the Adoption Lead.
- `outputs/six_demo/` — saved November dashboard and audit; `outputs/demo_examples/` — sample fixture reports, when included in the checkout.

The Final V5 release includes 98 regression tests. The packaged build passed 97, with one Streamlit smoke test skipped because Streamlit was unavailable in the build environment. Run the full checks locally and retain actual results; regression tests and a successful model connection do not establish independent real-world accuracy. The packaged November audit reproduced 24 deterministic tool results without regenerating the model. Financial assumptions remain subject to measured trials; the selected week is not a representative operational escalation rate.

## 7. Data and operating limits

This release is a prototype, not a production compliance system. The cached Iowa Environmental Mesonet (IEM) rainfall observations and weather station locations are real. The construction register, field observations, SWPPP clauses and repair guidance are synthetic teaching materials. The EPA 2022 Construction General Permit is the reference for the configured rules; the Domain Lead must verify the applicable permit, amendments and site-specific requirements. The teaching checklist is not a complete approved SWPPP or official inspection form.

The saved dashboard is a historical snapshot, not a live monitoring service. The individual case history has a bounded retrieval window and cannot guarantee recovery of all earlier unresolved obligations. The field-app integration is simulated; no real vendor system is connected. Do not use the application as a substitute for actual inspection, engineering judgment or official certification.
