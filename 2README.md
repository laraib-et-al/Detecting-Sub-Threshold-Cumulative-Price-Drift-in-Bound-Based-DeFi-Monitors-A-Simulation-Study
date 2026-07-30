# Results Data for "Detecting Sub-Threshold Cumulative Price Drift in Bound-Based DeFi Monitors"

Nine CSV files, one per results table in the paper (Tables I-IX). Each row is
the output of a Monte Carlo simulation run (500-1000 independent trials per
row; trial count given in each file). This is the numeric data underlying
every reported result — verified against the final paper text before release.

| File | Paper table | What it shows |
|---|---|---|
| `table1_single_level_detection_fpr.csv` | I | Single-level CDT: 100% detection, 0% FPR under ordinary volatility across an 8-point parameter grid |
| `table2_detection_vs_pacing.csv` | II | Detection rate vs. attacker pacing (theta), fixed CDT config |
| `table3_single_level_fpr_shock_scenarios.csv` | III | Single-level CDT false-positive rate under six genuine benign-shock scenarios |
| `table4_single_level_evasion.csv` | IV | Sustained evasion by pacing slower than the anchor window (single-level) |
| `table5_nested_vs_single_evasion.csv` | V | Nested vs. single-level CDT against increasingly patient attackers |
| `table6_nested_fpr_matched_window.csv` | VI | Nested CDT FPR, same six scenarios as Table III, corrected matched-window comparison |
| `table7_detection_latency.csv` | VII | Steps from attack onset to first CDT flag |
| `table8_operating_point_single_level.csv` | VIII | The single-level operating-point sweep: no threshold achieves both low FPR and high stealthy-attacker detection |
| `table9_operating_point_nested.csv` | IX | The same sweep for nested CDT: a genuine usable region across base eps_cum 2.0-3.0 |

For the code that generated these tables, see the companion `code/` release
(scripts + their own README).

## Citation

- Arora et al., "SecPLF: Secure Protocols for Loanable Funds against Oracle
  Manipulation Attacks," ASIA CCS 2024.
- Xie et al., "DeFort: Automatic Detection and Analysis of Price Manipulation
  Attacks in DeFi Applications," ISSTA 2024.
