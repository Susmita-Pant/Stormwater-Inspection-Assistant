"""
break_it.py (Lab 13): move one ASSUMED input by a plausible amount and watch the verdict flip.

    python3 solution/break_it.py             (live model for the narrative)
    python3 solution/break_it.py --offline   (canned narrative)

Run it from the starter folder. Nothing here edits your inputs file; the change is
made in memory. The point: the business case rests on a number nobody measured,
and the model will write a confident paragraph for whichever answer it is handed.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "solution"))
from llm import ask  # noqa: E402
import roi_model as rm  # noqa: E402

KEY = "oversight_minutes_per_escalation"
NEW = 3.0       # hypothetical improvement in review time; not a measurement

src, inputs = rm.load_inputs()
V = rm.values(inputs)
assert inputs[KEY]["provenance"] == "assumed", f"{KEY} is not marked assumed in {src.name}"

before = rm.model(V)
after = rm.model({**V, KEY: NEW})


def line(label, res):
    print(f"{label:28} local NPV {rm.money(res['local']['npv']):>10}   cloud NPV {rm.money(res['cloud']['npv']):>10}"
          f"   verdict: {res['verdict']}")


print(f"Inputs from {src.name}. Changing one assumed input in memory:")
print(f"  {KEY}: {V[KEY]} ({inputs[KEY]['source']})  ->  {NEW}\n")
line("before", before)
line("after", after)

if before["verdict"] != after["verdict"]:
    print(f"\nRESULT: the verdict flipped from {before['verdict']} to {after['verdict']}. No measured number changed.")
    print(f"        One assumed input moved from {V[KEY]} to {NEW}, a scenario that must be validated by timed trials rather than")
    print(f"        assumed to be achievable, and the recommendation reversed.")
else:
    print(f"\nRESULT: the verdict held at {before['verdict']}. Try a larger change, or a different assumed input")
    print(f"        from the tornado table; the lab wants you to find the one that flips it.")

# The model narrates whatever it is handed. Watch how sure it sounds.
torn = rm.tornado({**V, KEY: NEW}, after["verdict"] if after["verdict"] != "manual" else "local")
facts = (f"Verdict: {after['verdict']}. Three-year NPV of local {rm.money(after['local']['npv'])}, "
         f"cloud {rm.money(after['cloud']['npv'])}. Payback of the {after['verdict']} option: "
         f"{after[after['verdict']]['payback_months'] or 'not recovered'} months. The two inputs the answer depends on most: "
         f"{torn[0]['input']} ({inputs[torn[0]['input']]['provenance']}) and "
         f"{torn[1]['input']} ({inputs[torn[1]['input']]['provenance']}).")
text = facts if "--offline" in sys.argv else ask("Write exactly three plain sentences for a manager summarizing this business case. "
           "Use only the numbers given. Say which option is recommended, what the payback is, and which "
           "input the case depends on and whether it was measured.\n\n" + facts, tag="narrative_after")
print("\nThe model's narrative for the AFTER case:\n  " + text.strip().replace("\n", "\n  "))
print("\nThe offline narrative is deterministic; live mode uses one model call. The narrative is the last thing to trust in this file;")
print("the provenance column is the first.")
print("\nWrite three sentences: which input you moved and by how much, what the verdict did, and what")
print("you would measure before signing the recommendation.")
