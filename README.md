# Code for "Detecting Sub-Threshold Cumulative Price Drift in Bound-Based DeFi Monitors"

This paper has no real-world dataset — its results come entirely from
simulation (Geometric Brownian Motion and jump-diffusion price models). What
is released here is the simulation and analysis code, not incident records.

## Files, and what each one produced in the paper

| File | Produces | Status |
|---|---|---|
| `cdt_experiment.py` | The core gap-confirmation result (Section VI-A): a paced sub-threshold attack achieves 6.19x cumulative distortion while triggering 0% single-window flags across 500 trials. Also generates `figure1_attack_trace.png`. | Correct, matches paper |
| `cdt_experiment_part2.py` | Single-level CDT false-positive sweep under six benign scenarios (Table III), and the false-positive-vs-volatility results (Section VI-B). | Correct, matches paper |
| `roc_sweep_experiment.py` | The operating-point sweep for both single-level and nested CDT (Section VI-H, Tables VIII-IX, Figure 2) — the paper's central quantitative result. Includes a correction note documenting a bug found and fixed during review. | Correct, matches paper; **this is the authoritative script for all nested-CDT numbers** |
| `nested_cdt_experiment.py` | An early nested-CDT exploration. **Contains a known bug**: it runs the nested false-positive test over a 3000-step window against a 1500-step single-level baseline — a mismatched comparison that produced an early, incorrect 63.8% figure, since corrected to ~41.6% in `roc_sweep_experiment.py`. | **Superseded — do not use for reproduction.** Kept only so the error-and-correction process is auditable; see the warning block at the top of the file. |

## Reproducing the paper's headline numbers

```bash
python3 cdt_experiment.py            # gap confirmation, Fig. 1
python3 cdt_experiment_part2.py      # single-level FPR sweep, Table III
python3 roc_sweep_experiment.py      # operating-point sweep, Tables VIII-IX, Fig. 2
```

All three use a fixed random seed for reproducibility; expect results within
Monte Carlo noise of the paper's reported figures (500-1000 trials per
configuration; the paper reports rule-of-three 95% bounds for any exact 0%/100%
result, e.g. ±0.6% around 0%).

## Citation

- Arora et al., "SecPLF: Secure Protocols for Loanable Funds against Oracle
  Manipulation Attacks," ASIA CCS 2024 (source of the single-window check formalized here).
- Xie et al., "DeFort: Automatic Detection and Analysis of Price Manipulation
  Attacks in DeFi Applications," ISSTA 2024 (source of the bound-calculation mechanism).
