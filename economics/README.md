# Lab 13 starter: ROI and TCO, Measured Not Guessed

Open a terminal in this folder. Then, in order:

```
python3 -m pip install openpyxl         # once. Windows: py -m pip install openpyxl
python3 check_setup.py                  # Windows: py check_setup.py
python3 make_data.py                    # writes data/sample_metrics.json and data/roi_inputs_sample.json
```

Then follow the handout. With your chat assistant you will write `roi_model.py` in this folder,
using the prompts in `PROMPTS.md`. It reads `roi_inputs.json` (your numbers) or, if you have not
written one, `data/roi_inputs_sample.json` (the sample numbers).

```
python3 roi_model.py
```

Have your own Lab 10 and 11 logs? Copy `data/roi_inputs_sample.json` to `roi_inputs.json`, replace
the five inputs marked "measured" with yours, and keep the provenance tags honest.

Stuck? The tested answer is in `solution/`. Run it from this folder, not from inside `solution/`:

```
python3 solution/roi_model.py
python3 solution/break_it.py
```

Add `--offline` to any script to use canned model replies from `fixtures/` (no model needed).
The only model call in this lab drafts three sentences of narrative. Every number is arithmetic.

Files:
- `llm.py` talks to the model. Do not edit it. Scripts do `from llm import ask`.
- `llm_config.txt` points at Ollama by default. Edit it to use your own API key.
- `data/` and `outputs/` are created by the scripts. Delete them any time; they come back.
- `outputs/roi_model.xlsx` needs openpyxl. Without it you still get `roi_summary.md` and `roi_model.csv`.
- All sample data is SYNTHETIC. A fictional team, a fictional agent, fictional rates.
