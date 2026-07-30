# ============================================================================
# WARNING: THIS SCRIPT CONTAINS A KNOWN BUG, PRESERVED HERE FOR TRANSPARENCY.
#
# This script uses N_TOTAL_STEPS = 3000 for the nested-CDT false-positive
# test, while the single-level comparison it was benchmarked against uses
# N_TOTAL_STEPS = 1500 (see cdt_experiment_part2.py). This is a mismatched
# observation window: a longer window mechanically increases the chance of
# a rare jump event triggering a false positive, making the two figures NOT
# comparable. This bug produced an early, INCORRECT nested-CDT false-positive
# figure of 63.8% under the hardest benign scenario.
#
# The corrected figure (~41.6%, matched-window, multi-seed verified) and the
# script that produced it are in roc_sweep_experiment.py. Do NOT use this
# file's nested false-positive numbers to reproduce anything reported in
# the paper -- they have been superseded and corrected. This file is kept
# only so the error-and-correction process is fully auditable.
# ============================================================================

import random, math
random.seed(21)
MINUTES_PER_YEAR = 365*24*60
EPS = 1.25
N_TRIALS = 500
N_TOTAL_STEPS = 3000

def simulate_gbm(n_steps, sigma_annual, s0=100.0, dt_minutes=1):
    dt = dt_minutes/MINUTES_PER_YEAR
    prices=[s0]; s=s0
    for _ in range(n_steps):
        z = random.gauss(0,1)
        s = s*math.exp((0-0.5*sigma_annual**2)*dt + sigma_annual*math.sqrt(dt)*z)
        prices.append(s)
    return prices

def simulate_jump_diffusion(n_steps, sigma_annual, jump_prob_per_step, jump_size_range, s0=100.0, dt_minutes=1):
    dt = dt_minutes/MINUTES_PER_YEAR
    prices=[s0]; s=s0
    for _ in range(n_steps):
        z = random.gauss(0,1)
        s = s*math.exp((0-0.5*sigma_annual**2)*dt + sigma_annual*math.sqrt(dt)*z)
        if random.random() < jump_prob_per_step:
            s = s*random.uniform(*jump_size_range)
        prices.append(s)
    return prices

def secplf_single_window_check(prices, epsilon):
    stored=[prices[0]]
    for i in range(1,len(prices)):
        stored.append(min(prices[i], stored[-1]*epsilon))
    return stored

def inject_subthreshold_drift(prices, start_idx, theta, n_steps):
    p=list(prices); base=p[start_idx]
    for k in range(1, n_steps+1):
        if start_idx+k < len(p):
            p[start_idx+k] = base*(theta**k)
    return p

def nested_cdt_check(stored_prices, window_configs):
    """
    window_configs: list of (W, eps_cum) pairs, e.g. multi-timescale.
    A flag is raised if ANY level's anchor-ratio check trips.
    Returns per-level flag arrays and combined 'any level' flags.
    """
    n = len(stored_prices)
    per_level_flags = []
    for W, eps_cum in window_configs:
        anchor_idx = 0
        anchor_price = stored_prices[0]
        flags = [False]
        for i in range(1, n):
            if i - anchor_idx >= W:
                anchor_idx = i
                anchor_price = stored_prices[i]
            flags.append(stored_prices[i]/anchor_price > eps_cum)
        per_level_flags.append(flags)
    combined = [any(per_level_flags[l][i] for l in range(len(window_configs))) for i in range(n)]
    return per_level_flags, combined

# Nested config: short/medium/long timescales, tighter cumulative bound at longer windows
NESTED = [(10, 2.0), (60, 2.5), (360, 3.0)]  # 10min / 1hr / 6hr anchors

print("=== Experiment H: nested multi-window CDT vs the pacing-evasion attack from single-level CDT ===")
print("(single-level CDT(W=10,eps=2.0) was shown to miss slow-paced attackers entirely; does adding")
print(" a longer-horizon anchor at W=60 or W=360 catch what the short window misses?)")
for w_attack in [10, 20, 30, 60, 90]:
    eps_cum_ref = 2.0
    theta_evade = eps_cum_ref ** (1.0/w_attack) * 0.98
    n_steps = w_attack*4  # sustain across 4 of the attacker's own reference windows
    detections_nested = 0
    detections_single = 0
    cum_achieved_list = []
    for _ in range(N_TRIALS):
        prices = simulate_gbm(N_TOTAL_STEPS, sigma_annual=0.8)
        start = N_TOTAL_STEPS//2
        attacked = inject_subthreshold_drift(prices, start, theta_evade, n_steps)
        stored = secplf_single_window_check(attacked, epsilon=EPS)
        _, combined = nested_cdt_check(stored, NESTED)
        if any(combined[start+1:start+n_steps+1]):
            detections_nested += 1
        # single-level baseline at the matching short window for comparison
        anchor_idx = start; anchor_price = stored[start]; single_hit=False
        for i in range(start+1, start+n_steps+1):
            if i-anchor_idx >= 10:
                anchor_idx = i; anchor_price = stored[i]
            if stored[i]/anchor_price > 2.0:
                single_hit = True
        if single_hit:
            detections_single += 1
        cum_achieved_list.append(stored[start+n_steps]/stored[start])
    mean_cum = sum(cum_achieved_list)/len(cum_achieved_list)
    print(f"attack window ~{w_attack:3d} steps, theta_evade={theta_evade:.4f}, sustained {n_steps} steps: "
          f"mean cumulative drift achieved={mean_cum:.2f}x | "
          f"single-level(W=10) detect={detections_single/N_TRIALS*100:5.1f}% | "
          f"nested(10/60/360) detect={detections_nested/N_TRIALS*100:5.1f}%")

print()
print("=== Experiment I: false-positive rate of nested CDT under the same benign/jump scenarios ===")
def run_benign_nested(sigma=0.8):
    prices = simulate_gbm(N_TOTAL_STEPS, sigma_annual=sigma)
    stored = secplf_single_window_check(prices, epsilon=EPS)
    _, combined = nested_cdt_check(stored, NESTED)
    return any(combined)

def run_jump_nested(jump_range, jump_prob):
    prices = simulate_jump_diffusion(N_TOTAL_STEPS, sigma_annual=0.8, jump_prob_per_step=jump_prob, jump_size_range=jump_range)
    stored = secplf_single_window_check(prices, epsilon=EPS)
    _, combined = nested_cdt_check(stored, NESTED)
    return any(combined)

fps_benign = sum(run_benign_nested() for _ in range(N_TRIALS))/N_TRIALS
print(f"Nested CDT false-positive rate, pure benign GBM (sigma=0.8): {fps_benign*100:.1f}%")

for jr, jp in [((0.4,1.8),0.001), ((0.3,2.2),0.001), ((0.3,2.2),0.003), ((0.2,2.5),0.002)]:
    fps = sum(run_jump_nested(jr, jp) for _ in range(N_TRIALS))/N_TRIALS
    print(f"Nested CDT FPR, jump_range={jr}, jump_prob={jp}: {fps*100:.1f}%")
