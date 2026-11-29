# Lab 13 prompts

Copy each block into ChatGPT, Claude or Gemini exactly as written. Fill in anything in [brackets].
Keep the whole conversation in one chat. If you have to switch assistants, paste PROMPT 0 again first.

---

## PROMPT 0: context (paste this first, or paste your context.md from Lab 3)

```
I am a civil engineering student with no coding background, working through a one-hour lab.
I run Python 3 from a terminal on [macOS / Windows PowerShell]. I run scripts with [python3 / py].
I cannot install packages except openpyxl, which is already installed; otherwise use only the
Python standard library.
Give me complete files I can save and run, never fragments. Put the filename on the first line
as a comment. Keep explanations to three sentences or less. When I paste an error, tell me the
one-line cause first, then give me the full corrected file.
```

---

## PROMPT 1: the three-option model

```
Write a single Python script called roi_model.py. It runs from the folder it is saved in.

Input: roi_inputs.json in the same folder if it exists, otherwise data/roi_inputs_sample.json
(print one line saying which). Ignore any key that starts with an underscore. Every other key is
an input with four fields: value, unit, provenance, source. Stop with a clear message if any
field is missing or provenance is not one of measured, owned, assumed.

Put all the arithmetic in one function model(V) where V maps input name to value, so it can be
called many times later. For each of three options (manual, local, cloud) and each year y from
1 to years:
- queries q = queries_per_month * 12 * (1 + query_growth_per_year) ** (y - 1)
- manual: labor = q * manual_minutes_per_query / 60 * loaded_labor_rate;
  error_exposure = q * manual_error_rate * consequence_per_error; everything else 0.
- local and cloud: review minutes per query = escalation_rate * oversight_minutes_per_escalation
  + spot_check_rate * spot_check_minutes, plus cloud_data_review_minutes for cloud only;
  oversight = q * review minutes / 60 * loaded_labor_rate;
  error_exposure = q * error rate * (1 - oversight_catch_rate) * consequence_per_error, where the
  error rate is tool_error_rate for local and cloud_error_rate for cloud;
  maintenance = maintenance_hours_per_year * loaded_labor_rate;
  local only: hardware = workstation_cost / years, energy = q * energy_kwh_per_query *
  electricity_price; cloud only: api_fees = q * cloud_cost_per_query.
- total = labor + oversight + error_exposure + hardware + energy + api_fees + maintenance.
Setup (year 0) is 0 for manual, build_hours_local * loaded_labor_rate for local,
build_hours_cloud * loaded_labor_rate for cloud.
Then for each option: savings per year = manual total that year minus the option's total;
pv_savings = savings / (1 + discount_rate) ** y; NPV = sum of pv_savings minus setup;
ROI = (sum of savings minus setup) / setup; payback months = setup / (year 1 savings / 12) if
year 1 savings is positive, else None. Verdict = whichever of local or cloud has the higher NPV,
or manual if neither NPV is positive.

Output:
1. Print a table with one row per option: setup, year 1 total, 3-year savings, ROI as a
   percent, payback in months, NPV. Then print VERDICT: and the option.
2. Write outputs/roi_summary.md with: an inputs table (input, value, unit, provenance, source)
   and a count of measured, owned and assumed inputs; one table per option with a row per year
   and a column per cost line plus total and savings; and a verdict table with setup, 3-year
   savings, ROI, payback and NPV for local and cloud.
3. Write outputs/roi_model.csv with one row per option and year and every cost line, then a
   blank line, then setup, npv, roi, payback_months per option.
Create outputs/ if it does not exist. Format money with a dollar sign and thousands separators,
no decimals. Standard library only for this step (json, csv, sys, pathlib). Give me the
complete file.
```

---

## PROMPT 2: sensitivity, break-even, narrative, spreadsheet

```
Extend roi_model.py. Keep everything from before. Add:

1. A tornado: for every input except years, rerun model(V) with that one input at 75% and at
   125% of its value (cap a fraction at 1.0) and record the NPV of the verdict option each time.
   Sort by the size of the swing (absolute difference between the two NPVs), largest first.
   Print the top five with each input's provenance, and print "Dominant:" with the top two.
   Add the full table to roi_summary.md with rank, input, provenance, NPV at -25%, NPV at +25%,
   swing, and a sentence naming the two that dominate and whether either is assumed.
2. Break-even on queries_per_month: find by bisection between 0 and the current value the
   volume at which the verdict option's NPV is zero. Print it and add it to the markdown.
3. One model call, and only one. In the same folder there is llm.py that I must not edit:
       from llm import ask
       text = ask(prompt, tag="narrative")
   Build a prompt that hands the model the verdict, both NPVs, the payback in months, and the
   two dominant inputs with their provenance, and asks for exactly three plain sentences for a
   manager using only those numbers. Put the reply at the end of roi_summary.md under a heading
   that says the model drafted it from the numbers above and never produced a number.
4. outputs/roi_model.xlsx using openpyxl. Sheet "Inputs": columns input, value, unit,
   provenance, source, one row per input. Sheet "Model": one row per option and year with
   columns option, year, queries, labor, oversight, error_exposure, hardware, energy, api_fees,
   maintenance, total, savings_vs_manual, pv_savings, where every cell from queries onward is a
   FORMULA that references the Inputs sheet cells (for example =Inputs!$B$2*12*(1+Inputs!$B$23)^(1-1)),
   not a pasted number. Below that, a block with option, setup, npv, roi, payback_months, also
   as formulas. Use =IF(...,..., "never") for payback.
   Wrap the openpyxl import and the xlsx writing in try/except ImportError so that if openpyxl
   is missing the script still writes the markdown and CSV and prints one line saying to run
   python3 -m pip install openpyxl.

Give me the complete updated file.
```

---

## FIX PROMPTS (paste the whole error message under one of these)

```
That crashed. Here is the full error. Tell me the one-line cause, then give me the complete
corrected file.
```

```
The Model sheet in the .xlsx has numbers in the cells, not formulas. Every cell from queries
onward must be a formula string starting with = that points at the Inputs sheet, so that
changing an input cell changes the verdict. Give me the complete file.
```

```
The narrative contains a number that is not in the tables (or a different rounding). The model
must only restate the numbers it was given. Put the exact numbers in the prompt, tell it not to
compute anything, and print a warning if any dollar figure in the reply is not one you passed
in. Give me the complete file.
```

```
You used a package that is not in the standard library ([name]). I cannot install anything
except openpyxl. Rewrite it using only json, csv, sys, pathlib and openpyxl.
```

---

## PROMPT 3 (optional, for the last five minutes): your own capstone

```
Here is what my capstone agent does: [two sentences]. Here are the numbers I have actually
logged from Labs 10 and 11: [queries per month, escalation rate, tool error rate, minutes per
escalation, kWh per query, or "none yet"]. Write me a roi_inputs.json in the same shape as
data/roi_inputs_sample.json with every input, and set provenance honestly: measured only for
numbers I gave you from logs, owned for numbers I can get from my firm's records (say which
record), and assumed for everything else, with a source field that says "assumed" and why.
```
