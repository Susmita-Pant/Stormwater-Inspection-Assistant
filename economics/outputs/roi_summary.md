# ROI and TCO: three-year business case

Inputs from `roi_inputs.json`. Every number below is arithmetic on those inputs; the narrative uses calculated facts; offline runs use a deterministic narrative.

## Inputs and where they came from

| Input | Value | Unit | Provenance | Source |
|---|---|---|---|---|
| queries_per_month | 120 | queries/month | assumed | Scenario: six locations times twenty workdays |
| tool_error_rate | 0.036 | fraction of queries | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| escalation_rate | 1.0 | fraction of queries | assumed | Conservative 100% scenario; V4 rainy-week observation is not representative of V5 queries |
| oversight_minutes_per_escalation | 12.4 | minutes | assumed | V5 scenario: additional escalation review beyond routine review; assumed, avoid double counting in paired pilot |
| energy_kwh_per_query | 0.00018 | kWh/query | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| loaded_labor_rate | 95.0 | USD/hour | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| manual_minutes_per_query | 12.0 | minutes | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| consequence_per_error | 600.0 | USD/error | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| spot_check_minutes | 5.0 | minutes | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| workstation_cost | 3200.0 | USD | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| electricity_price | 0.13 | USD/kWh | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| build_hours_local | 120.0 | hours | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| build_hours_cloud | 80.0 | hours | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| discount_rate | 0.07 | fraction/year | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| manual_error_rate | 0.015 | fraction of queries | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| cloud_error_rate | 0.02 | fraction of queries | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| oversight_catch_rate | 0.6 | fraction of errors caught | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| spot_check_rate | 0.1 | fraction of queries | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| cloud_cost_per_query | 0.045 | USD/query | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| cloud_data_review_minutes | 1.5 | minutes/query | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| maintenance_hours_per_year | 40.0 | hours/year | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| query_growth_per_year | 0.1 | fraction/year | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| years | 3 | years | assumed | Lab 13 illustrative input; replace with stormwater pilot evidence |
| routine_review_minutes | 2.0 | minutes/query | assumed | V5 illustrative routine review; separate from additional escalation and spot checks; measure in paired pilot |

0 measured, 0 owned, 24 assumed.

## Annual cost by option

### manual

| Year | Queries | Labor | Oversight | Error exposure | Hardware | Energy | API fees | Maintenance | Total | Savings vs manual |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1,440 | $27,360 | $0 | $12,960 | $0 | $0 | $0 | $0 | $40,320 | $0 |
| 2 | 1,584 | $30,096 | $0 | $14,256 | $0 | $0 | $0 | $0 | $44,352 | $0 |
| 3 | 1,742 | $33,106 | $0 | $15,682 | $0 | $0 | $0 | $0 | $48,787 | $0 |

### local

| Year | Queries | Labor | Oversight | Error exposure | Hardware | Energy | API fees | Maintenance | Total | Savings vs manual |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1,440 | $0 | $33,972 | $12,442 | $1,067 | $0 | $0 | $3,800 | $51,280 | $-10,960 |
| 2 | 1,584 | $0 | $37,369 | $13,686 | $1,067 | $0 | $0 | $3,800 | $55,922 | $-11,570 |
| 3 | 1,742 | $0 | $41,106 | $15,054 | $1,067 | $0 | $0 | $3,800 | $61,027 | $-12,240 |

### cloud

| Year | Queries | Labor | Oversight | Error exposure | Hardware | Energy | API fees | Maintenance | Total | Savings vs manual |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1,440 | $0 | $37,392 | $6,912 | $0 | $0 | $65 | $3,800 | $48,169 | $-7,849 |
| 2 | 1,584 | $0 | $41,131 | $7,603 | $0 | $0 | $71 | $3,800 | $52,606 | $-8,254 |
| 3 | 1,742 | $0 | $45,244 | $8,364 | $0 | $0 | $78 | $3,800 | $57,486 | $-8,699 |

## Verdict

| Option | Setup (year 0) | Total cost of ownership | 3-year operating savings | ROI | Payback (months) | NPV at 7% |
|---|---|---|---|---|---|---|
| manual | $0 | $133,459 | $0 | n/a | never | $0 |
| local | $11,400 | $179,629 | $-34,770 | -405% | never | $-41,740 |
| cloud | $7,600 | $165,861 | $-24,802 | -426% | never | $-29,245 |

**Verdict: manual** (highest positive NPV against the manual baseline).

## Sensitivity: one input at a time, plus or minus 25%, on the NPV of the local option

| Rank | Input | Provenance | NPV at -25% | NPV at +25% | Swing |
|---|---|---|---|---|---|
| 1 | oversight_minutes_per_escalation | assumed | $-21,362 | $-62,118 | $40,755 |
| 2 | manual_minutes_per_query | assumed | $-61,460 | $-22,020 | $39,441 |
| 3 | oversight_catch_rate | assumed | $-55,191 | $-28,289 | $26,903 |
| 4 | escalation_rate | assumed | $-21,362 | $-41,740 | $20,378 |
| 5 | loaded_labor_rate | assumed | $-31,631 | $-51,849 | $20,218 |
| 6 | manual_error_rate | assumed | $-51,081 | $-32,399 | $18,682 |
| 7 | tool_error_rate | assumed | $-32,773 | $-50,708 | $17,935 |
| 8 | queries_per_month | assumed | $-37,348 | $-46,132 | $8,784 |
| 9 | routine_review_minutes | assumed | $-38,453 | $-45,027 | $6,573 |
| 10 | build_hours_local | assumed | $-38,890 | $-44,590 | $5,700 |
| 11 | maintenance_hours_per_year | assumed | $-39,247 | $-44,233 | $4,986 |
| 12 | discount_rate | assumed | $-42,756 | $-40,778 | $1,978 |
| 13 | spot_check_minutes | assumed | $-40,918 | $-42,562 | $1,643 |
| 14 | spot_check_rate | assumed | $-40,918 | $-42,562 | $1,643 |
| 15 | workstation_cost | assumed | $-41,040 | $-42,440 | $1,400 |
| 16 | query_growth_per_year | assumed | $-41,337 | $-42,150 | $813 |
| 17 | consequence_per_error | assumed | $-42,114 | $-41,366 | $747 |
| 18 | energy_kwh_per_query | assumed | $-41,740 | $-41,740 | $0 |
| 19 | electricity_price | assumed | $-41,740 | $-41,740 | $0 |
| 20 | build_hours_cloud | assumed | $-41,740 | $-41,740 | $0 |
| 21 | cloud_error_rate | assumed | $-41,740 | $-41,740 | $0 |
| 22 | cloud_cost_per_query | assumed | $-41,740 | $-41,740 | $0 |
| 23 | cloud_data_review_minutes | assumed | $-41,740 | $-41,740 | $0 |

The two inputs that dominate: **oversight_minutes_per_escalation** (assumed) and **manual_minutes_per_query** (assumed). If either is assumed, the case rests on a number nobody measured.

## Break-even volume

The local option has no positive NPV within the tested volume range (0 to the scenario volume).

## Narrative (from calculated facts; offline runs use a deterministic narrative)

Verdict: stay manual; neither agent option has a positive NPV. The two inputs the answer depends on most: oversight_minutes_per_escalation (assumed) and manual_minutes_per_query (assumed).
