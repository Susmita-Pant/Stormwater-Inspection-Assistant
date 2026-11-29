# Stormwater Inspection Assistant — Final V5
CIVE 580C8 Option 4 | Builder prototype

**November update:** real cached rainfall for Nov 16–22, with September stress test preserved.

**Start with `START_HERE.txt`** for Windows commands, then `docs/V5_USER_GUIDE.md` for the current user guide, demo, methods and remaining work. V3/V4 historical changelogs and earlier handoff documents remain for reference, not current operating instructions.

- `app.py`: four-page Streamlit interface
- `agent.py`, `engine.py`: deterministic engineering tools, bounded local AI, audit
- `attention.py`: routine actions vs exceptional engineering and technical review
- `practice.py`, `stations.py`: scenarios, station screening, weather sources and history
- `report_html.py`, `svgmap.py`: offline report and coordinate map
- `governance.py`, `action_review.py`, `field_app_adapter.py`: human-only decisions and simulated integration
- `admin_v5.py`: performance, timing evidence and economic scenario calculator
- `economics/`: financial model, inputs and outputs for Adoption Lead
- `outputs/attention_scenarios.csv`, `outputs/builder_test_results.json`: fixture and regression evidence

No certification, real vendor integration, or actual cloud deployment. Synthetic materials are labeled. Actual Streamlit and Ollama checks on your laptop remain necessary for this revision. See `docs/DEMO_SCRIPT.md` for a concise presentation guide and `economics/november_replay_evidence.md` for the adoption handoff.
