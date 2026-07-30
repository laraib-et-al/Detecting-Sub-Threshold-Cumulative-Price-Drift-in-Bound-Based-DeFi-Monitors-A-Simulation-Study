"""
Generates concrete, saved raw price-path data (not just summary statistics)
for the key experiments in Paper 2. This is the actual simulated "input
data" the paper's tables are computed from -- there is no external dataset
being read, since this paper is a pure Monte Carlo simulation study.
"""
import random, math, csv

random.seed(42)
MINUTES_PER_YEAR = 365 * 24 * 60
EPS = 1.25

def simulate_gbm(n_steps, sigma_annual, s0=100.0, dt_minutes=1):
    dt = dt_minutes / MINUTES_PER_YEAR
    prices = [s0]; s = s0
    for _ in range(n_steps):
        z = random.gauss(0, 1)
        s = s * math.exp((0 - 0.5*sigma_annual**2)*dt + sigma_annual*math.sqrt(dt)*z)
        prices.append(s)
    return prices

def inject_subthreshold_drift(prices, start_idx, theta, n_steps):
    p = list(prices); base = p[start_idx]
    for k in range(1, n_steps+1):
        if start_idx+k < len(p): p[start_idx+k] = base*(theta**k)
    return p

def secplf_single_window_check(prices, epsilon):
    stored = [prices[0]]
    flagged = [False]
    for i in range(1, len(prices)):
        cap = stored[-1]*epsilon
        stored.append(min(prices[i], cap))
        flagged.append(prices[i] > cap)
    return stored, flagged

def cdt_check(stored_prices, eps_cum, window_w):
    anchor_idx=0; anchor=stored_prices[0]; flags=[False]
    for i in range(1, len(stored_prices)):
        if i-anchor_idx>=window_w:
            anchor_idx=i; anchor=stored_prices[i]
        flags.append(stored_prices[i]/anchor > eps_cum)
    return flags

# 1. The exact raw trace behind Figure 1 (attack + single-window + CDT flag)
N_TOTAL, START, THETA, N_ATTACK = 200, 100, 1.20, 10
prices = simulate_gbm(N_TOTAL, sigma_annual=0.8)
attacked = inject_subthreshold_drift(prices, START, THETA, N_ATTACK)
stored, flagged_single = secplf_single_window_check(attacked, EPS)
flags_cdt = cdt_check(stored, eps_cum=2.0, window_w=10)

with open('raw_trace_figure1.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['step', 'raw_oracle_price', 'secplf_stored_price', 'single_window_flag', 'cdt_flag_eps2.0_W10'])
    for i in range(len(attacked)):
        w.writerow([i, attacked[i], stored[i], flagged_single[i], flags_cdt[i]])
print(f"Saved raw_trace_figure1.csv ({len(attacked)} rows)")

# 2. 20 representative raw price paths (benign, no attack) at the baseline
#    volatility used throughout the paper, for anyone who wants to inspect
#    the actual simulated data rather than only the aggregate statistics.
with open('raw_benign_paths_sample.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['trial'] + [f'step_{i}' for i in range(0, 1501, 1)])
    random.seed(2024)
    for trial in range(20):
        path = simulate_gbm(1500, sigma_annual=0.8)
        w.writerow([trial] + path)
print("Saved raw_benign_paths_sample.csv (20 representative 1500-step GBM paths, sigma=0.8)")

# 3. 20 representative raw attack traces (theta=1.20, N=10) underlying Table 1/2
with open('raw_attack_paths_sample.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['trial'] + [f'step_{i}' for i in range(0, 1501, 1)])
    random.seed(3033)
    for trial in range(20):
        prices = simulate_gbm(1500, sigma_annual=0.8)
        attacked = inject_subthreshold_drift(prices, 750, 1.20, 10)
        w.writerow([trial] + attacked)
print("Saved raw_attack_paths_sample.csv (20 representative attack traces, theta=1.20, N=10, attack at step 750)")
