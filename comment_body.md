**Metamorphic + exhaustive differential testing of the six engines — 2 findings**

I ran a stdlib-only harness (seeded, 9 s) against `v0.1.0-preview` at `31a25e2`:
`https://github.com/ciperx/dartlab-metamorphic` (report.md, run.py, results.json, out3.txt).

**Metamorphic relations (no reference needed):** connectivity 1800/1800 (relabel, duplicate edges, edge-addition monotonicity over 600 graphs n=2..30); queue_mm1 1200/1200 (scale invariance over 12 orders of magnitude, stability↔λ<μ, monotone Wq); push_sum 1600/1600 (edge order, self-loops, relabel — bit-identical; mass_error exact); ramsey: witnesses n=3,4,5 re-verified by an independent triangle scan, n=6 EXHAUSTED, deterministic.

**Finding 1 — `causal.identify` abstains `unknown node` when any declared node occurs in no edge.**
Exact enumeration: all 543 labelled DAGs on 4 nodes × 12 ordered (t,y) × every Z = **26,064 cases**, compared with a from-scratch path-based d-separation reference → **2,232 mismatches (8.6 %)**, every one with `reason == 'unknown node'`. Minimal repro:

```python
identify(dict(treatment='t', outcome='y', estimand='ATE', selection='unselected',
  confounders=[], mediators=[], colliders=[], adjust=[], observed=['t','y'], edges=[],
  consistency=True, exchangeability=True, measurement=True, temporal_order=True,
  no_interference=True, positivity=True))
# {'status': 'ABSTAIN', 'reason': 'unknown node'}   # ATE of an edgeless graph is identified with adjust=[]
```
`order` comes from `TopologicalSorter(parents)` and `parents` gets keys only from edges, so a declared node of degree 0 is called "unknown". Fix: build the sorter from `set(observed) | {t, y} | edge endpoints`. (The remaining 732 mismatches vs my reference are the deliberate `reverse temporal order` guard when y is an ancestor of t — intended abstention, not a defect.)

**Finding 2 — regret matching is not numerically scale-equivariant.** For the 5×2 game `[[-1,1],[-2,0],[3,-2],[-2,-1],[0,0]]` (exact value 1/7), scaling payoffs by k=2,10,100,1000 reproduces the unscaled averaged policies exactly, but k=7 does not: at T=1000 lower/upper are 0.0780/0.1458 unscaled vs 0.0993/0.1768 (÷7) at k=7; at T=5000 the gap is 4 % *smaller* at k=7. Bounds stay valid, but `duality_gap` at fixed T is not a stable stopping criterion (piecewise-linear `max(0,·)` in `policy` + float divergence). Suggest normalising the matrix by `max|a_ij|` before iterating, or documenting tolerance-based stopping.

Two bugs in my own harness were found and fixed during the run (queue scale direction; push_sum permutation/inverse mix), so the numbers above come from the corrected rerun. No security/infrastructure testing was done.
