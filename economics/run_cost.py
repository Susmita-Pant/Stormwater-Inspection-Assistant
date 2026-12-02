"""run_cost.py: what it costs to run this app on a local workstation (total cost of ownership).

Same rules as the Lab 13 ROI model: every input says whether it is measured, owned or
assumed, and every number is plain arithmetic. Shared inputs (labor rate, volume, review
minutes, error rates, workstation, maintenance) come from roi_inputs.json so the two models
agree. workstation_cost is $0 there because inspectors already own suitable laptops. The compute time per assessment is measured from live Ollama runs when any exist.

    python economics/run_cost.py
"""
import json
import statistics
from pathlib import Path

ECON = Path(__file__).resolve().parent
APP_ROOT = ECON.parent
EXTRA = ECON / "run_cost_inputs.json"

# Category -> the inputs it depends on (for the provenance column).
CATEGORIES = {
    "Human review time": ["routine_review_minutes", "escalation_rate", "oversight_minutes_per_escalation",
                          "spot_check_rate", "spot_check_minutes", "loaded_labor_rate"],
    "Maintenance and support": ["maintenance_hours_per_year", "loaded_labor_rate"],
    "Residual error exposure": ["tool_error_rate", "oversight_catch_rate", "consequence_per_error"],
    "Additional hardware (amortized)": ["workstation_cost", "years"],
    "Compute electricity": ["seconds_per_assessment", "rated_power_w", "electricity_price"],
    "Software licenses": ["software_license_usd_per_year"],
    "Weather data": ["weather_data_usd_per_year"],
}
ONE_TIME = {
    "Build and setup": ["build_hours_local", "loaded_labor_rate"],
    "Inspector training": ["inspectors_using_app", "training_hours_per_user", "loaded_labor_rate"],
}


def measured_runtime(root=APP_ROOT):
    """Median runtime of live Ollama assessments saved under outputs/practice, or None."""
    secs = []
    for p in (root / "outputs" / "practice").glob("*/*/metrics.json"):
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if m.get("mode") == "ollama" and m.get("runtime_seconds"):
            secs.append(float(m["runtime_seconds"]))
    if not secs:
        return None
    return {"median": statistics.median(secs), "runs": len(secs), "min": min(secs), "max": max(secs)}


def load_inputs(roi_inputs, root=APP_ROOT):
    """Merge the ROI inputs with the extra run-cost inputs and the measured runtime."""
    raw = json.loads(EXTRA.read_text(encoding="utf-8"))
    inputs = {k: dict(v) for k, v in roi_inputs.items()}
    inputs.update({k: v for k, v in raw.items() if not k.startswith("_")})
    rt = measured_runtime(root)
    if rt:
        inputs["seconds_per_assessment"] = {
            "value": round(rt["median"], 2), "unit": "seconds/assessment", "provenance": "measured",
            "source": f"Median of {rt['runs']} live Ollama runs in outputs/practice "
                      f"(range {rt['min']:.1f}-{rt['max']:.1f} s; first run includes model load)"}
    else:
        fb = inputs["fallback_seconds_per_assessment"]
        inputs["seconds_per_assessment"] = {**fb, "source": "No live runs found; " + fb["source"]}
    return inputs, rt


def model(V):
    """Annual operating cost by category for each year, plus one-time costs."""
    rate = V["loaded_labor_rate"]
    years = int(V["years"])
    review_min = (V.get("routine_review_minutes", 0) + V["escalation_rate"] * V["oversight_minutes_per_escalation"]
                  + V["spot_check_rate"] * V["spot_check_minutes"])
    rows = []
    for y in range(1, years + 1):
        q = V["queries_per_month"] * 12 * (1 + V["query_growth_per_year"]) ** (y - 1)
        kwh = q * V["seconds_per_assessment"] * V["rated_power_w"] / 3_600_000
        r = {
            "Human review time": q * review_min / 60 * rate,
            "Maintenance and support": V["maintenance_hours_per_year"] * rate,
            "Residual error exposure": q * V["tool_error_rate"] * (1 - V["oversight_catch_rate"]) * V["consequence_per_error"],
            "Additional hardware (amortized)": V["workstation_cost"] / years,
            "Compute electricity": kwh * V["electricity_price"],
            "Software licenses": V["software_license_usd_per_year"],
            "Weather data": V["weather_data_usd_per_year"],
        }
        rows.append({"year": y, "assessments": q, "kwh": kwh, "costs": r, "total": sum(r.values())})
    one_time = {
        "Build and setup": V["build_hours_local"] * rate,
        "Inspector training": V["inspectors_using_app"] * V["training_hours_per_user"] * rate,
    }
    y1 = rows[0]
    return {
        "rows": rows,
        "one_time": one_time,
        "review_minutes_per_assessment": review_min,
        "year1_total": y1["total"],
        "per_assessment_year1": y1["total"] / y1["assessments"],
        "monthly_year1": y1["total"] / 12,
        "compute_per_assessment": y1["costs"]["Compute electricity"] / y1["assessments"],
        "tco": sum(one_time.values()) + sum(r["total"] for r in rows),
        "total_assessments": sum(r["assessments"] for r in rows),
    }


def provenance_of(names, inputs):
    """Weakest provenance among the inputs a category depends on."""
    order = ["assumed", "owned", "measured"]
    found = [inputs[n]["provenance"] for n in names if n in inputs]
    return min(found, key=order.index) if found else "n/a"


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(APP_ROOT))
    from economics.solution import roi_model as rm
    _, roi = rm.load_inputs()
    inputs, rt = load_inputs(roi)
    res = model({k: v["value"] for k, v in inputs.items()})
    print(f"Seconds per assessment: {inputs['seconds_per_assessment']['value']} ({inputs['seconds_per_assessment']['provenance']})")
    for k, v in res["rows"][0]["costs"].items():
        print(f"  {k:<26} ${v:>10,.2f}   {provenance_of(CATEGORIES[k], inputs)}")
    print(f"Year 1: ${res['year1_total']:,.0f}  per month ${res['monthly_year1']:,.0f}  "
          f"per assessment ${res['per_assessment_year1']:,.2f}  compute per assessment ${res['compute_per_assessment']:.6f}")
    print(f"One-time: {res['one_time']}  3-year TCO: ${res['tco']:,.0f}")
