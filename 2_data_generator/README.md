# Person 2 scripts (run from this folder)
Put these in data/: events.csv, sessions.csv, users.csv, real_logins.csv, ml_risk_real.csv,
config_frozen.json, rba_small.csv, and rules_real.csv once Person 4 sends it.
Needs: pandas, numpy, scikit-learn, matplotlib.

1. python p2_task1_freeze_check.py      -> results/DATA_FREEZE.txt
2. python p2_task7_ato_breakdown.py     -> results/ato_breakdown.csv
3. python p2_task4_realism_table.py     -> results/realism_table.csv, realism_chart.png
4. python p2_task5_real_results.py      -> results/real_data_results.csv (PREVIEW until rules_real.csv exists)
