"""
make_data.py (Lab 13): writes a realistic example of what Labs 10 and 11 would have
logged for a small agent, plus a complete set of business-case inputs built from it.

    python3 make_data.py   ->  data/sample_metrics.json      three months of logged numbers
                               data/roi_inputs_sample.json   every input the model needs,
                                                             each with a provenance tag

SYNTHETIC. A fictional two-person team running a fictional permit-lookup agent.
If you have your own Lab 10 and 11 logs, copy data/roi_inputs_sample.json to
roi_inputs.json in the starter folder and replace the five "measured" numbers with
yours. Everything tagged "assumed" is a number nobody measured; that is the point
of the lab.
"""

import json
import random
from pathlib import Path

random.seed(13)
OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)

# ---- three months of logs, the way Lab 10's audit log and Lab 11's metrics panel would report them
months = []
for m in ("2026-08", "2026-09", "2026-10"):
    q = int(random.gauss(140, 12))
    months.append({
        "month": m,
        "queries": q,
        "median_latency_s": round(random.gauss(9.5, 0.6), 1),
        "tool_errors": int(q * random.gauss(0.040, 0.004)),
        "escalations": int(q * random.gauss(0.18, 0.015)),
        "oversight_minutes_total": 0,     # filled below
        "energy_kwh_estimate": 0.0,        # filled below, Lab 11 method: watts x seconds
    })
for mo in months:
    mo["oversight_minutes_total"] = int(mo["escalations"] * random.gauss(12.0, 0.8))
    # Lab 11 estimate: a 65 W laptop at full tilt for the median latency, per query
    mo["energy_kwh_estimate"] = round(mo["queries"] * 65 * mo["median_latency_s"] / 3.6e6, 3)

tq = sum(m["queries"] for m in months)
summary = {
    "queries_per_month": round(tq / 3),
    "median_latency_s": round(sum(m["median_latency_s"] for m in months) / 3, 1),
    "tool_error_rate": round(sum(m["tool_errors"] for m in months) / tq, 3),
    "escalation_rate": round(sum(m["escalations"] for m in months) / tq, 3),
    "oversight_minutes_per_escalation": round(
        sum(m["oversight_minutes_total"] for m in months) / sum(m["escalations"] for m in months), 1),
    "energy_kwh_per_query": round(sum(m["energy_kwh_estimate"] for m in months) / tq, 5),
}
metrics = {
    "_note": "SYNTHETIC. Fictional agent, fictional team. What Labs 10 and 11 would have logged over three months.",
    "period": "2026-08 to 2026-10",
    "months": months,
    "summary": summary,
}
(OUT / "sample_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")


# ---- the business-case inputs. provenance: measured (from the logs above), owned (from the
# firm's own records: rates, invoices, timesheets), assumed (nobody measured it)
def inp(value, unit, provenance, source):
    return {"value": value, "unit": unit, "provenance": provenance, "source": source}


inputs = {
    "_note": "SYNTHETIC. Copy to roi_inputs.json and replace with your own numbers. Keep the provenance honest.",
    "queries_per_month": inp(summary["queries_per_month"], "queries/month", "measured", "sample_metrics.json summary"),
    "tool_error_rate": inp(summary["tool_error_rate"], "fraction of queries", "measured", "sample_metrics.json summary"),
    "escalation_rate": inp(summary["escalation_rate"], "fraction of queries", "measured", "sample_metrics.json summary"),
    "oversight_minutes_per_escalation": inp(summary["oversight_minutes_per_escalation"], "minutes", "measured", "sample_metrics.json summary"),
    "energy_kwh_per_query": inp(summary["energy_kwh_per_query"], "kWh/query", "measured", "Lab 11 estimate: 65 W x median latency"),

    "loaded_labor_rate": inp(95.0, "USD/hour", "owned", "firm billing rate sheet, engineer II, loaded"),
    "manual_minutes_per_query": inp(12.0, "minutes", "owned", "timesheet sample, 40 lookups, Aug 2026"),
    "consequence_per_error": inp(600.0, "USD/error", "owned", "average rework cost on the last 12 permit corrections"),
    "spot_check_minutes": inp(5.0, "minutes", "owned", "timesheet sample"),
    "workstation_cost": inp(3200.0, "USD", "owned", "IT quote, 32 GB workstation"),
    "electricity_price": inp(0.13, "USD/kWh", "owned", "utility bill, Sep 2026"),
    "build_hours_local": inp(120.0, "hours", "owned", "Sprint 1 to 3 timesheets"),
    "build_hours_cloud": inp(80.0, "hours", "owned", "Sprint 1 to 3 timesheets, less the deployment sprint"),
    "discount_rate": inp(0.07, "fraction/year", "owned", "firm capital planning rate"),

    "manual_error_rate": inp(0.015, "fraction of queries", "assumed", "nobody has counted manual lookup errors"),
    "cloud_error_rate": inp(0.02, "fraction of queries", "assumed", "vendor claim; never measured on our queries"),
    "oversight_catch_rate": inp(0.60, "fraction of errors caught", "assumed", "guess from the Lab 10 review sessions"),
    "spot_check_rate": inp(0.10, "fraction of queries", "assumed", "proposed QA policy, not yet in force"),
    "cloud_cost_per_query": inp(0.045, "USD/query", "assumed", "token estimate x list price, no invoice yet"),
    "cloud_data_review_minutes": inp(1.5, "minutes/query", "assumed", "time to confirm nothing confidential leaves; never timed"),
    "maintenance_hours_per_year": inp(40.0, "hours/year", "assumed", "guess"),
    "query_growth_per_year": inp(0.10, "fraction/year", "assumed", "guess"),
    "years": inp(3, "years", "owned", "planning horizon set by the group lead"),
}
(OUT / "roi_inputs_sample.json").write_text(json.dumps(inputs, indent=2), encoding="utf-8")

n_meas = sum(1 for v in inputs.values() if isinstance(v, dict) and v.get("provenance") == "measured")
n_own = sum(1 for v in inputs.values() if isinstance(v, dict) and v.get("provenance") == "owned")
n_ass = sum(1 for v in inputs.values() if isinstance(v, dict) and v.get("provenance") == "assumed")
print(f"Wrote {OUT / 'sample_metrics.json'}  (3 months, {tq} queries)")
print("  summary:", json.dumps(summary))
print(f"Wrote {OUT / 'roi_inputs_sample.json'}  ({n_meas} measured, {n_own} owned, {n_ass} assumed inputs)")
print("Planted on purpose:")
print("  - cloud_error_rate is a vendor claim marked assumed. The whole verdict rests on it.")
print("  - the five measured inputs come from the sample logs; replace them with yours if you have them.")
