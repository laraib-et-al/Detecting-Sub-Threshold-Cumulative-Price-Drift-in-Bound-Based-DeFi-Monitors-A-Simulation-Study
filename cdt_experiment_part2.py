import random, math
random.seed(7)
MINUTES_PER_YEAR = 365*24*60

def simulate_gbm(n_steps, sigma_annual, mu_annual=0.0, s0=100.0, dt_minutes=1):
    dt = dt_minutes / MINUTES_PER_YEAR
    prices=[s0]; s=s0
    for _ in range(n_steps):
        z = random.gauss(0,1)
        s = s*math.exp((mu_annual-0.5*sigma_annual**2)*dt + sigma_annual*math.sqrt(dt)*z)
        prices.append(s)
    return prices

def simulate_jump_diffusion(n_steps, sigma_annual, jump_prob_per_step, jump_size_range, s0=100.0, dt_minutes=1):
    """GBM plus occasional genuine large jumps (real flash-crash / news-shock
    style moves), to stress-test whether CDT confuses real volatility events
    with an adversarial slow-drift attack."""
    dt = dt_minutes/MINUTES_PER_YEAR
    prices=[s0]; s=s0
    for _ in range(n_steps):
        z = random.gauss(0,1)
        s = s*math.exp((0-0.5*sigma_annual**2)*dt + sigma_annual*math.sqrt(dt)*z)
        if random.random() < jump_prob_per_step:
            jump = random.uniform(*jump_size_range)
            s = s*jump
        prices.append(s)
    return prices

def secplf_single_window_check(prices, epsilon):
    stored=[prices[0]]
    for i in range(1,len(prices)):
        cap = stored[-1]*epsilon
        stored.append(min(prices[i], cap))
    return stored

def cdt_check(stored_prices, epsilon_cum, window_w):
    anchor_idx=0; anchor_price=stored_prices[0]
    flags=[False]
    for i in range(1,len(stored_prices)):
        if i-anchor_idx>=window_w:
            anchor_idx=i; anchor_price=stored_prices[i]
        flags.append(stored_prices[i]/anchor_price > epsilon_cum)
    return flags

EPS=1.25
N_TRIALS=500
N_TOTAL_STEPS=1500

print("=== Experiment E: false-positive rate under HIGHER volatility benign regimes ===")
print(f"{'sigma_annual':>13s} {'W=10,eps=2.0 FPR':>18s} {'W=20,eps=2.0 FPR':>18s} {'W=10,eps=2.5 FPR':>18s}")
for sigma in [0.8, 1.5, 2.5, 4.0, 6.0]:
    fpr_results = []
    for w, eps_cum in [(10,2.0),(20,2.0),(10,2.5)]:
        fps = 0
        for _ in range(N_TRIALS):
            prices = simulate_gbm(N_TOTAL_STEPS, sigma_annual=sigma)
            stored = secplf_single_window_check(prices, epsilon=EPS)
            flags = cdt_check(stored, epsilon_cum=eps_cum, window_w=w)
            if any(flags):
                fps += 1
        fpr_results.append(fps/N_TRIALS)
    print(f"{sigma:13.1f} {fpr_results[0]*100:17.1f}% {fpr_results[1]*100:17.1f}% {fpr_results[2]*100:17.1f}%")

print("\n=== Experiment F: false-positive rate under genuine flash-crash jump events (sigma=0.8 base) ===")
print("(jump = a real, legitimate sudden market move, e.g. news shock / cascading liquidation,")
print(" magnitude drawn uniformly from the given range, applied once per step with given probability)")
print(f"{'jump_range':>18s} {'jump_prob/step':>15s} {'W=10,eps=2.0 FPR':>18s} {'W=20,eps=2.0 FPR':>18s}")
scenarios = [
    ((0.85,1.15), 0.002),   # frequent small jumps
    ((0.7, 1.3),  0.001),   # occasional medium jumps
    ((0.5, 1.5),  0.0005),  # rare large jumps (genuine flash-crash-scale event)
]
for jr, jp in scenarios:
    fpr = {}
    for w, eps_cum in [(10,2.0),(20,2.0)]:
        fps=0
        for _ in range(N_TRIALS):
            prices = simulate_jump_diffusion(N_TOTAL_STEPS, sigma_annual=0.8, jump_prob_per_step=jp, jump_size_range=jr)
            stored = secplf_single_window_check(prices, epsilon=EPS)
            flags = cdt_check(stored, epsilon_cum=eps_cum, window_w=w)
            if any(flags):
                fps+=1
        fpr[(w,eps_cum)] = fps/N_TRIALS
    print(f"{str(jr):>18s} {jp:15.4f} {fpr[(10,2.0)]*100:17.1f}% {fpr[(20,2.0)]*100:17.1f}%")

print("\n=== Experiment G: attacker evasion by pacing slower than the anchor window W ===")
print("(theta chosen so that theta^W stays just under eps_cum: attacker resets pace as anchor refreshes)")
def inject_subthreshold_drift(prices, start_idx, theta, n_steps):
    p=list(prices); base=p[start_idx]
    for k in range(1, n_steps+1):
        if start_idx+k < len(p):
            p[start_idx+k] = base*(theta**k)
    return p

for w in [10, 20, 30]:
    eps_cum = 2.0
    theta_evade = eps_cum ** (1.0/w) * 0.98  # just under the per-window compounding bound
    n_steps = w*3  # attacker sustains pace across 3 anchor windows
    detections=0
    for _ in range(N_TRIALS):
        prices = simulate_gbm(N_TOTAL_STEPS, sigma_annual=0.8)
        start = N_TOTAL_STEPS//2
        attacked = inject_subthreshold_drift(prices, start, theta_evade, n_steps)
        stored = secplf_single_window_check(attacked, epsilon=EPS)
        flags = cdt_check(stored, epsilon_cum=eps_cum, window_w=w)
        if any(flags[start+1:start+n_steps+1]):
            detections+=1
    cum_achieved = theta_evade**n_steps
    print(f"W={w:2d}: theta_evade={theta_evade:.4f}, sustained over {n_steps} steps ({n_steps//w} anchor windows), "
          f"cumulative distortion achieved={cum_achieved:.2f}x, CDT detection rate={detections/N_TRIALS*100:.1f}%")
