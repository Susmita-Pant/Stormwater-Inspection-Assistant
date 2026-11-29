# Panel demonstration — Final V5
**One story:** Python keeps the clock, Ollama helps with language and repair options, the human decides. Cached real IEM rainfall, synthetic sites/history/deficiencies and SWPPP. No real field certification. Use the original September replay as a stress test, not the primary demo.

| Step | Do this | Explain this |
|---|---|---|
| 1 | Dashboard | Nov 16–22, evaluated Nov 23 00:00 MST; 7 obligations (6 routine, 1 storm), 1 overdue. 3 normal, 1 action, 2 urgent sites. |
| 2 | Show individual reasons | ABQ station not approved (REVIEW), overdue storm (URGENT), open D01 (ACTION). Roswell has a missing hour and possible discharge. No missing values filled. |
| 3 | Start an inspection > Albuquerque > Before a storm inspection sample > Generate practice case > Save field data | Different replay clock (Nov 18 5 AM MST), before deadline. Real airport rain 0.30 in on Nov 17; no field observations recorded. |
| 4 | Show station map and checks | Airport is about 8.48 km away; proximity is not approval. For this teaching run, enter `Practice inspector (synthetic confirmation)` only as a simulated confirmation. Do not represent this as real gauge approval. |
| 5 | Run agent with Ollama selected | Python computes deadline Nov 18 10 PM MST; AI route cannot skip tools. Inspect actual model-call log, mode and validation. |
| 6 | Select After a field visit — damaged silt fence, generate and save, confirm simulated station again, run | Sample field visit Nov 18 at 8 AM; assessment at 10 AM; damaged silt fence; Python computes corrective deadlines; Ollama selects a cited repair if response validates; deterministic fallback is labeled. |
| 7 | Review, export HTML | Map, rain source, cited checklist, corrective action and draft status. Confirming action plan or transferring draft does not certify an inspection. |
| 8 | Change possible discharge to Yes, save, run | Urgent human assessment, no automatic repair resolution. Governance refusal test in Review & reports / admin section; AI cannot close inspection. |
| 9 | System admin | Actual latency, tokens, estimated energy (65 W x elapsed seconds / 3,600,000), 98 regression tests, human timing, economics. Fixture run not live AI evidence. |

If Ollama is unavailable use fixture mode, explicitly labeled. The exercise is independent of the batch records. The real vendor app remains unconnected; simulated adapter produces a draft export. The 100% escalation economic baseline is an assumption, not changed to 2/6 merely to make ROI positive. Measure paired human work first.

Offline examples in `outputs/demo_examples/` are labeled fixture runs. Original September stress test: `archive/september/outputs/six_demo/report.html`. Verify it from that archive directory with its own `replay.py`.
