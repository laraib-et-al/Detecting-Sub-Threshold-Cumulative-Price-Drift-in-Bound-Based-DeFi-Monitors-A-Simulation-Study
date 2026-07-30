"""
Cumulative Drift Tracking (CDT) simulation experiment.

Data provenance disclosure:
- Price paths are SIMULATED via Geometric Brownian Motion (GBM), NOT pulled
  from a live feed (no such labeled slow-drift attack corpus exists publicly,
  which is itself the gap this paper argues for). Annualized volatility
  parameters are chosen within the range documented for major crypto assets
  in SecPLF's own market analysis (Arora et al., ASIA CCS'24, Section 7.1),
  which studied assets from $90M to $750B market cap.
- The single-window check (per-block ratio bound epsilon) directly implements
  SecPLF's Rule 3 (Algorithm 1) as published.
- The CDT extension (rolling anchor + cumulative ratio bound) is this paper's
  proposed addition, implemented exactly as specified in Section 3.
"""

import random
import math
import statistics

random.seed(42)

MINUTES_PER_YEAR = 365 * 24 * 60

def simulate_gbm(n_steps, sigma_annual, mu_annual=0.0, s0=100.0, dt_minutes=1):
    """Simulate a GBM price path sampled every dt_minutes."""
    dt = dt_minutes / MINUTES_PER_YEAR
    prices = [s0]
    s = s0
    for _ in range(n_steps):
        z = random.gauss(0, 1)
        s = s * math.exp((mu_annual - 0.5 * sigma_annual**2) * dt + sigma_annual * math.sqrt(dt) * z)
        prices.append(s)
    return prices


def secplf_single_window_check(prices, epsilon):
    """
    Implements SecPLF Rule 3 / Algorithm 1: stored price can move at most
    a factor epsilon per update. Returns list of booleans: True = flagged
    (rejected/capped) at that step.
    Also returns the resulting *stored* price series P_A actually used
    downstream (i.e., after applying the min(O_A, A.p * epsilon) cap).
    """
    stored = [prices[0]]
    flagged = [False]
    for i in range(1, len(prices)):
        cap = stored[-1] * epsilon
        oracle_p = prices[i]
        new_stored = min(oracle_p, cap)
        flagged.append(oracle_p > cap)  # True if oracle price exceeded the single-step bound
        stored.append(new_stored)
    return stored, flagged


def cdt_check(stored_prices, epsilon_cum, window_w):
    """
    Proposed CDT extension: maintain an anchor price refreshed every W steps;
    flag whenever stored_price / anchor_price exceeds epsilon_cum.
    Returns list of booleans (True = cumulative-drift flag raised) and the
    step index of first flag (or None).
    """
    anchor_idx = 0
    anchor_price = stored_prices[0]
    flags = [False]
    first_flag = None
    for i in range(1, len(stored_prices)):
        if i - anchor_idx >= window_w:
            anchor_idx = i
            anchor_price = stored_prices[i]
        ratio = stored_prices[i] / anchor_price
        flag = ratio > epsilon_cum
        flags.append(flag)
        if flag and first_flag is None:
            first_flag = i
    return flags, first_flag


def inject_subthreshold_drift(prices, start_idx, theta, n_steps):
    """
    Replace n_steps of the price path starting at start_idx with an
    attacker-controlled multiplicative drift of factor theta per step
    (theta chosen strictly below the single-window epsilon so every
    individual step is designed to pass the SecPLF check).
    """
    p = list(prices)
    base = p[start_idx]
    for k in range(1, n_steps + 1):
        if start_idx + k < len(p):
            p[start_idx + k] = base * (theta ** k)
    return p


# ---------------------------------------------------------------------------
# Experiment A: does the attack actually evade the single-window check, and
# does CDT catch it? (single run, illustrative trace + confirmed mechanism)
# ---------------------------------------------------------------------------
print("=== Experiment A: single trace, attack evasion + CDT catch ===")
EPS = 1.25
THETA = 1.20
N_STEPS = 10
n_total = 2000
legit = simulate_gbm(n_total, sigma_annual=0.8)
attacked = inject_subthreshold_drift(legit, start_idx=1000, theta=THETA, n_steps=N_STEPS)

stored, flagged_single = secplf_single_window_check(attacked, epsilon=EPS)
n_flagged_during_attack = sum(flagged_single[1001:1001+N_STEPS])
print(f"Single-window (SecPLF Rule 3) flags raised during the {N_STEPS}-step attack window: "
      f"{n_flagged_during_attack} / {N_STEPS} steps")
print(f"Cumulative distortion actually achieved (stored price ratio, attack start->end): "
      f"{stored[1000+N_STEPS]/stored[1000]:.3f}x  (theta^N = {THETA**N_STEPS:.3f}x)")

for w, eps_cum in [(10, 2.0), (10, 1.5), (20, 2.0), (5, 2.0)]:
    flags_cdt, first_flag = cdt_check(stored, epsilon_cum=eps_cum, window_w=w)
    triggered_during_attack = any(flags_cdt[1001:1001+N_STEPS+5])
    step_offset = (first_flag - 1000) if (first_flag is not None and 1000 <= first_flag <= 1000+N_STEPS+5) else None
    print(f"CDT(W={w:2d}, eps_cum={eps_cum}): triggered during attack window = {triggered_during_attack}, "
          f"first flag at attack-step {step_offset}")

# ---------------------------------------------------------------------------
# Experiment B: Monte Carlo over many independent legitimate paths and many
# independent attack injections, to get real detection-rate / false-positive-
# rate numbers across a grid of (epsilon_cum, W) settings.
# ---------------------------------------------------------------------------
print("\n=== Experiment B: Monte Carlo detection rate vs false positive rate ===")

N_TRIALS = 500
N_TOTAL_STEPS = 1500
SIGMA = 0.8  # 80% annualized vol, mid-range for a volatile altcoin

def run_attack_trial(theta, n_steps, epsilon, epsilon_cum, window_w, sigma=SIGMA):
    prices = simulate_gbm(N_TOTAL_STEPS, sigma_annual=sigma)
    start = N_TOTAL_STEPS // 2
    attacked = inject_subthreshold_drift(prices, start, theta, n_steps)
    stored, _ = secplf_single_window_check(attacked, epsilon=epsilon)
    flags_cdt, _ = cdt_check(stored, epsilon_cum=epsilon_cum, window_w=window_w)
    detected = any(flags_cdt[start+1:start+n_steps+1])
    return detected

def run_benign_trial(epsilon, epsilon_cum, window_w, sigma=SIGMA):
    prices = simulate_gbm(N_TOTAL_STEPS, sigma_annual=sigma)
    stored, _ = secplf_single_window_check(prices, epsilon=epsilon)
    flags_cdt, _ = cdt_check(stored, epsilon_cum=epsilon_cum, window_w=window_w)
    return any(flags_cdt)  # any false trigger anywhere in a purely benign path

grid = [
    (10, 1.5), (10, 2.0), (10, 2.5),
    (20, 1.5), (20, 2.0), (20, 2.5),
    (30, 2.0), (30, 3.0),
]

print(f"{'W':>4s} {'eps_cum':>8s} {'DetectRate(theta=1.20,N=10)':>28s} {'FalsePosRate(benign)':>22s}")
results = []
for w, eps_cum in grid:
    detections = sum(run_attack_trial(theta=1.20, n_steps=10, epsilon=EPS,
                                       epsilon_cum=eps_cum, window_w=w)
                      for _ in range(N_TRIALS))
    fps = sum(run_benign_trial(epsilon=EPS, epsilon_cum=eps_cum, window_w=w)
              for _ in range(N_TRIALS))
    det_rate = detections / N_TRIALS
    fp_rate = fps / N_TRIALS
    results.append((w, eps_cum, det_rate, fp_rate))
    print(f"{w:4d} {eps_cum:8.1f} {det_rate*100:26.1f}% {fp_rate*100:20.1f}%")

# ---------------------------------------------------------------------------
# Experiment C: baseline confirmation -- single-window-only detection rate
# on the same attack (should be ~0% by construction, since theta < epsilon)
# ---------------------------------------------------------------------------
print("\n=== Experiment C: single-window-only baseline detection rate on the same attack ===")
def run_attack_trial_baseline_only(theta, n_steps, epsilon, sigma=SIGMA):
    prices = simulate_gbm(N_TOTAL_STEPS, sigma_annual=sigma)
    start = N_TOTAL_STEPS // 2
    attacked = inject_subthreshold_drift(prices, start, theta, n_steps)
    _, flagged = secplf_single_window_check(attacked, epsilon=epsilon)
    return any(flagged[start+1:start+n_steps+1])

baseline_detect = sum(run_attack_trial_baseline_only(1.20, 10, EPS) for _ in range(N_TRIALS)) / N_TRIALS
print(f"Single-window-only detection rate over {N_TRIALS} trials: {baseline_detect*100:.1f}%")

# ---------------------------------------------------------------------------
# Experiment D: sensitivity to attack stealth (theta closer to 1 = slower,
# stealthier drift) at a fixed, reasonably-performing CDT setting
# ---------------------------------------------------------------------------
print("\n=== Experiment D: detection rate vs attack stealth (theta), fixed CDT(W=10, eps_cum=2.0) ===")
for theta in [1.05, 1.10, 1.15, 1.20, 1.25]:
    n_steps_needed = math.ceil(math.log(2.0) / math.log(theta))  # steps to cross eps_cum=2.0 at this theta
    det = sum(run_attack_trial(theta=theta, n_steps=max(n_steps_needed, 10), epsilon=EPS,
                                epsilon_cum=2.0, window_w=10)
              for _ in range(N_TRIALS)) / N_TRIALS
    print(f"theta={theta:.2f} (steps to reach 2x cumulative = {n_steps_needed:3d}): detection rate = {det*100:.1f}%")

print("\nDone.")
