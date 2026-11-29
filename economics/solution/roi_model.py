"""
roi_model.py (Lab 13 solution): a three-year business case for an agent, built from
inputs that each say where they came from.

    python3 solution/roi_model.py             (live model for the three-sentence narrative)
    python3 solution/roi_model.py --offline   (canned narrative from fixtures/)

Run it from the starter folder. Reads roi_inputs.json if you have written one, otherwise
data/roi_inputs_sample.json (and says so).
Writes outputs/roi_summary.md, outputs/roi_model.csv and, if openpyxl is installed,
outputs/roi_model.xlsx with live formulas in the Model sheet.

Three options, side by side, for every year of the horizon:
  manual   an engineer does every lookup by hand
  local    the agent runs on a workstation in the office (Lab 11)
  cloud    the same agent, but the model is a paid API

Every number in the tables comes from arithmetic in this file. The model is called
exactly once, at the end, to draft three sentences of narrative from numbers it is
handed. It never produces a number.
"""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from llm import ask  # noqa: E402

INPUTS = ROOT / "roi_inputs.json"
SAMPLE = ROOT / "data" / "roi_inputs_sample.json"
OUT = ROOT / "outputs"
OPTIONS = ["manual", "local", "cloud"]
COLS = ["labor", "oversight", "error_exposure", "hardware", "energy", "api_fees", "maintenance"]


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def load_inputs(path=None):
    if path is None:
        path = INPUTS if INPUTS.exists() else SAMPLE
        if path == SAMPLE:
            print("No roi_inputs.json in the starter folder; using data/roi_inputs_sample.json.")
    if not path.exists():
        sys.exit(f"Missing {path}. Run  python3 make_data.py  first.")
    raw = json.loads(path.read_text(encoding="utf-8"))
    inputs = {k: v for k, v in raw.items() if not k.startswith("_")}
    for k, v in inputs.items():
        for field in ("value", "unit", "provenance", "source"):
            if field not in v:
                sys.exit(f"input {k} is missing its {field} field")
        if v["provenance"] not in ("measured", "owned", "assumed"):
            sys.exit(f"input {k}: provenance must be measured, owned or assumed, got {v['provenance']!r}")
    inputs.setdefault("routine_review_minutes", {"value":2.0,"unit":"minutes/query","provenance":"assumed","source":"V5 illustrative routine review; measure in pilot"})
    return path, inputs


def values(inputs):
    return {k: v["value"] for k, v in inputs.items()}


# ---------------------------------------------------------------------------
# The model. Plain arithmetic, one function, so the tornado can call it 40 times.
# ---------------------------------------------------------------------------
def model(V):
    years = int(V["years"])
    rate = V["loaded_labor_rate"]
    res = {}
    for opt in OPTIONS:
        rows = []
        for y in range(1, years + 1):
            q = V["queries_per_month"] * 12 * (1 + V["query_growth_per_year"]) ** (y - 1)
            r = {c: 0.0 for c in COLS}
            r["year"], r["queries"] = y, q
            if opt == "manual":
                r["labor"] = q * V["manual_minutes_per_query"] / 60 * rate
                r["error_exposure"] = q * V["manual_error_rate"] * V["consequence_per_error"]
            else:
                review_min = (V.get("routine_review_minutes",0) + V["escalation_rate"] * V["oversight_minutes_per_escalation"]
                              + V["spot_check_rate"] * V["spot_check_minutes"])
                if opt == "cloud":
                    review_min += V["cloud_data_review_minutes"]
                r["oversight"] = q * review_min / 60 * rate
                err = V["tool_error_rate"] if opt == "local" else V["cloud_error_rate"]
                # expected loss = probability an error reaches the output x what one costs
                r["error_exposure"] = q * err * (1 - V["oversight_catch_rate"]) * V["consequence_per_error"]
                r["maintenance"] = V["maintenance_hours_per_year"] * rate
                if opt == "local":
                    r["hardware"] = V["workstation_cost"] / years
                    r["energy"] = q * V["energy_kwh_per_query"] * V["electricity_price"]
                else:
                    r["api_fees"] = q * V["cloud_cost_per_query"]
            r["total"] = sum(r[c] for c in COLS)
            rows.append(r)
        setup = {"manual": 0.0, "local": V["build_hours_local"] * rate, "cloud": V["build_hours_cloud"] * rate}[opt]
        res[opt] = {"rows": rows, "setup": setup}

    # savings against the manual baseline, then ROI, payback and NPV
    for opt in OPTIONS:
        o = res[opt]
        for r, m in zip(o["rows"], res["manual"]["rows"]):
            r["savings"] = m["total"] - r["total"]
            r["pv_savings"] = r["savings"] / (1 + V["discount_rate"]) ** r["year"]
        total_sav = sum(r["savings"] for r in o["rows"])
        o["npv"] = sum(r["pv_savings"] for r in o["rows"]) - o["setup"]
        o["roi"] = (total_sav - o["setup"]) / o["setup"] if o["setup"] else None
        y1 = o["rows"][0]["savings"]
        o["payback_months"] = o["setup"] / (y1 / 12) if y1 > 0 and o["setup"] else None
    best = max(("local", "cloud"), key=lambda k: res[k]["npv"])
    res["verdict"] = best if res[best]["npv"] > 0 else "manual"
    return res


# ---------------------------------------------------------------------------
# Sensitivity: one input at a time, every input, on the NPV of the verdict option
# ---------------------------------------------------------------------------
def tornado(V, opt, swing=0.25):
    base = model(V)[opt]["npv"]
    out = []
    for k in V:
        if k == "years":
            continue
        lo_v, hi_v = V[k] * (1 - swing), V[k] * (1 + swing)
        if isinstance(V[k], float) and V[k] <= 1 and k not in ("cloud_cost_per_query", "electricity_price", "energy_kwh_per_query"):
            hi_v = min(hi_v, 1.0)                       # a rate cannot exceed 1
        lo = model({**V, k: lo_v})[opt]["npv"]
        hi = model({**V, k: hi_v})[opt]["npv"]
        out.append({"input": k, "low": lo, "high": hi, "swing": abs(hi - lo), "base": base})
    out.sort(key=lambda r: -r["swing"])
    return out


def break_even(V, opt, key="queries_per_month"):
    """The value of one input at which the verdict option's NPV is zero (bisection)."""
    def f(x):
        return model({**V, key: x})[opt]["npv"]
    lo, hi = 0.0, V[key]
    if f(hi) <= 0:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            hi = mid
        else:
            lo = mid
    return hi


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def money(x):
    return f"${x:,.0f}"


def write_markdown(path, src, inputs, res, torn, be, narrative):
    V = values(inputs)
    verdict = res["verdict"]
    L = [f"# ROI and TCO: three-year business case", "",
         f"Inputs from `{src.name}`. Every number below is arithmetic on those inputs; "
         f"the narrative uses calculated facts; offline runs use a deterministic narrative.", "",
         "## Inputs and where they came from", "",
         "| Input | Value | Unit | Provenance | Source |", "|---|---|---|---|---|"]
    for k, v in inputs.items():
        L.append(f"| {k} | {v['value']} | {v['unit']} | {v['provenance']} | {v['source']} |")
    counts = {p: sum(1 for v in inputs.values() if v["provenance"] == p) for p in ("measured", "owned", "assumed")}
    L += ["", f"{counts['measured']} measured, {counts['owned']} owned, {counts['assumed']} assumed.", ""]

    L += ["## Annual cost by option", ""]
    for opt in OPTIONS:
        L += [f"### {opt}", "", "| Year | Queries | Labor | Oversight | Error exposure | Hardware | Energy | API fees | Maintenance | Total | Savings vs manual |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in res[opt]["rows"]:
            L.append(f"| {r['year']} | {r['queries']:,.0f} | " + " | ".join(money(r[c]) for c in COLS)
                     + f" | {money(r['total'])} | {money(r['savings'])} |")
        L.append("")

    L += ["## Verdict", "", "| Option | Setup (year 0) | Total cost of ownership | 3-year operating savings | ROI | Payback (months) | NPV at "
          f"{V['discount_rate']:.0%} |", "|---|---|---|---|---|---|---|"]
    for opt in OPTIONS:
        o = res[opt]
        sav = sum(r["savings"] for r in o["rows"])
        pb = f"{o['payback_months']:.1f}" if o["payback_months"] else "never"
        roi = f"{o['roi']:.0%}" if o["roi"] is not None else "n/a"
        L.append(f"| {opt} | {money(o['setup'])} | {money(o['setup']+sum(r['total'] for r in o['rows']))} | {money(sav)} | {roi} | {pb} | {money(o['npv'])} |")
    L += ["", f"**Verdict: {verdict}** (highest positive NPV against the manual baseline).", ""]

    sensitivity_option=verdict if verdict != "manual" else "local"
    L += [f"## Sensitivity: one input at a time, plus or minus 25%, on the NPV of the {sensitivity_option} option", "",
          "| Rank | Input | Provenance | NPV at -25% | NPV at +25% | Swing |", "|---|---|---|---|---|---|"]
    for i, t in enumerate(torn, 1):
        L.append(f"| {i} | {t['input']} | {inputs[t['input']]['provenance']} | {money(t['low'])} | {money(t['high'])} | {money(t['swing'])} |")
    top = torn[:2]
    L += ["", f"The two inputs that dominate: **{top[0]['input']}** ({inputs[top[0]['input']]['provenance']}) and "
          f"**{top[1]['input']}** ({inputs[top[1]['input']]['provenance']}). "
          "If either is assumed, the case rests on a number nobody measured.", ""]

    L += ["## Break-even volume", ""]
    if be is None:
        L.append(f"The {sensitivity_option} option has no positive NPV within the tested volume range (0 to the scenario volume).")
    else:
        L.append(f"The {sensitivity_option} option breaks even at about **{be:,.0f} queries per month** "
                 f"(scenario: {V['queries_per_month']:,.0f}). Below that, stay manual.")
    L += ["", "## Narrative (from calculated facts; offline runs use a deterministic narrative)", "",
          narrative.strip(), ""]
    path.write_text("\n".join(L), encoding="utf-8")


def write_csv(path, res):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["option", "year", "queries"] + COLS + ["total", "savings_vs_manual", "pv_savings"])
        for opt in OPTIONS:
            for r in res[opt]["rows"]:
                w.writerow([opt, r["year"], round(r["queries"])] + [round(r[c], 2) for c in COLS]
                           + [round(r["total"], 2), round(r["savings"], 2), round(r["pv_savings"], 2)])
        w.writerow([])
        w.writerow(["option", "setup", "npv", "roi", "payback_months", "tco"])
        for opt in ("local", "cloud"):
            o = res[opt]
            w.writerow([opt, round(o["setup"], 2), round(o["npv"], 2),
                        round(o["roi"], 4) if o["roi"] is not None else "",
                        round(o["payback_months"], 1) if o["payback_months"] else "never",round(o["setup"]+sum(r["total"] for r in o["rows"]),2)])


def write_xlsx(path, inputs, res):
    """Inputs sheet holds the numbers; Model sheet holds FORMULAS that point at them,
    so a reviewer can change a cell and watch the verdict move."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Inputs"
    ws.append(["input", "value", "unit", "provenance", "source"])
    ref = {}
    for i, (k, v) in enumerate(inputs.items(), start=2):
        ws.append([k, v["value"], v["unit"], v["provenance"], v["source"]])
        ref[k] = f"Inputs!$B${i}"
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["E"].width = 60

    R = ref
    m = wb.create_sheet("Model")
    hdr = ["option", "year", "queries", "labor", "oversight", "error_exposure", "hardware", "energy",
           "api_fees", "maintenance", "total", "savings_vs_manual", "pv_savings"]
    m.append(hdr)
    for c in m[1]:
        c.font = Font(bold=True)
    years = int(inputs["years"]["value"])
    row_of = {}
    for opt in OPTIONS:
        for y in range(1, years + 1):
            r = m.max_row + 1
            row_of[(opt, y)] = r
            q = f"={R['queries_per_month']}*12*(1+{R['query_growth_per_year']})^({y}-1)"
            f = {c: "=0" for c in hdr[3:10]}
            if opt == "manual":
                f["labor"] = f"=C{r}*{R['manual_minutes_per_query']}/60*{R['loaded_labor_rate']}"
                f["error_exposure"] = f"=C{r}*{R['manual_error_rate']}*{R['consequence_per_error']}"
            else:
                review = f"({R['routine_review_minutes']}+{R['escalation_rate']}*{R['oversight_minutes_per_escalation']}+{R['spot_check_rate']}*{R['spot_check_minutes']}"
                review += f"+{R['cloud_data_review_minutes']})" if opt == "cloud" else ")"
                f["oversight"] = f"=C{r}*{review}/60*{R['loaded_labor_rate']}"
                err = R["tool_error_rate"] if opt == "local" else R["cloud_error_rate"]
                f["error_exposure"] = f"=C{r}*{err}*(1-{R['oversight_catch_rate']})*{R['consequence_per_error']}"
                f["maintenance"] = f"={R['maintenance_hours_per_year']}*{R['loaded_labor_rate']}"
                if opt == "local":
                    f["hardware"] = f"={R['workstation_cost']}/{R['years']}"
                    f["energy"] = f"=C{r}*{R['energy_kwh_per_query']}*{R['electricity_price']}"
                else:
                    f["api_fees"] = f"=C{r}*{R['cloud_cost_per_query']}"
            total = f"=SUM(D{r}:J{r})"
            mrow = row_of.get(("manual", y), r)
            sav = f"=K{mrow}-K{r}"
            pv = f"=L{r}/(1+{R['discount_rate']})^B{r}"
            m.append([opt, y, q] + [f[c] for c in hdr[3:10]] + [total, sav, pv])

    m.append([])
    m.append(["option", "setup", "npv", "roi", "payback_months", "tco"])
    for c in m[m.max_row]:
        c.font = Font(bold=True)
    for opt in ("local", "cloud"):
        r1, rn = row_of[(opt, 1)], row_of[(opt, years)]
        setup = f"={R['build_hours_' + opt]}*{R['loaded_labor_rate']}"
        rr = m.max_row + 1
        m.append([opt, setup, f"=SUM(M{r1}:M{rn})-B{rr}", f"=(SUM(L{r1}:L{rn})-B{rr})/B{rr}",
                  f'=IF(L{r1}>0,B{rr}/(L{r1}/12),"never")',f"=B{rr}+SUM(K{r1}:K{rn})"])
    m.column_dimensions["A"].width = 12
    for col in "CDEFGHIJKLM":
        m.column_dimensions[col].width = 15
    wb.save(path)


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    src, inputs = load_inputs()
    V = values(inputs)
    res = model(V)
    verdict = res["verdict"]
    torn = tornado(V, verdict if verdict != "manual" else "local")
    be = break_even(V, verdict if verdict != "manual" else "local")

    print(f"\nThree-year case, inputs from {src.name}")
    print(f"{'option':8} {'setup':>10} {'yr1 total':>12} {'3yr savings':>12} {'ROI':>7} {'payback':>9} {'NPV':>12}")
    for opt in OPTIONS:
        o = res[opt]
        sav = sum(r["savings"] for r in o["rows"])
        roi = f"{o['roi']:.0%}" if o["roi"] is not None else "n/a"
        pb = f"{o['payback_months']:.1f} mo" if o["payback_months"] else ("never" if opt != "manual" else "-")
        print(f"{opt:8} {money(o['setup']):>10} {money(o['rows'][0]['total']):>12} {money(sav):>12} {roi:>7} {pb:>9} {money(o['npv']):>12}")
    print(f"\nVERDICT: {verdict}")
    print(f"\nSensitivity (NPV of {verdict if verdict != 'manual' else 'local'}, each input +/-25%), top five:")
    for t in torn[:5]:
        print(f"  {t['input']:34} {inputs[t['input']]['provenance']:9} swing {money(t['swing']):>10}")
    print(f"Dominant: {torn[0]['input']} and {torn[1]['input']}")
    if be:
        print(f"Break-even: {verdict} pays off above about {be:,.0f} queries/month (scenario {V['queries_per_month']:,.0f})")

    # The one model call. It gets the numbers; it does not make any.
    facts = (f"Verdict: {verdict}. Three-year NPV of local {money(res['local']['npv'])}, cloud {money(res['cloud']['npv'])}. "
             f"Payback of the {verdict} option: {res[verdict]['payback_months']:.1f} months. " if verdict != "manual" else
             f"Verdict: stay manual; neither agent option has a positive NPV. ")
    facts += (f"The two inputs the answer depends on most: {torn[0]['input']} ({inputs[torn[0]['input']]['provenance']}) "
              f"and {torn[1]['input']} ({inputs[torn[1]['input']]['provenance']}).")
    narrative = facts if "--offline" in sys.argv else ask(
        "Write exactly three plain sentences for a manager summarizing this business case. "
        "Use only the numbers given; do not invent or round differently. Say which option is "
        "recommended, what the payback is, and which input the case depends on and whether it "
        "was measured.\n\n" + facts, tag="narrative")

    write_markdown(OUT / "roi_summary.md", src, inputs, res, torn, be, narrative)
    write_csv(OUT / "roi_model.csv", res)
    print(f"\nWrote {OUT / 'roi_summary.md'} and {OUT / 'roi_model.csv'}")
    try:
        write_xlsx(OUT / "roi_model.xlsx", inputs, res)
        print(f"Wrote {OUT / 'roi_model.xlsx'} (Model sheet is formulas, not pasted values)")
    except ImportError:
        print("openpyxl is not installed, so no .xlsx this time; the markdown and CSV are complete. "
              "Install with: python3 -m pip install openpyxl")
