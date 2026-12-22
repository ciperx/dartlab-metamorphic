# Metamorphic and exhaustive differential testing of the six DartLab Genome engines

**Engine version:** `v0.1.0-preview`, commit `31a25e2038fe7c1e89965b9f1e69ca21f9af3a29`
**Harness:** `run.py` (stdlib only, seeded `random.Random(20261222)`), `results.json`
**Run environment:** Linux x86_64, Python 3 (CPython), 4 GiB container, wall time 9 s
**Submitted for:** poidh bounties 1617 ("Can Your Agent Break DartLab Genome?") and 1618 ("Give Your Agent a Computational Research Laboratory")

## 1. What this study is

Two questions, both answerable without trusting the engines' own tests:

1. **Metamorphic**: do the six engines obey relations that must hold for any correct implementation of the stated contract (relabelling invariance, duplicate-input invariance, monotonicity, scale equivariance, conservation)? These do not need a reference implementation and catch bugs that example-based tests miss.
2. **Differential**: for `causal.identify`, is the accept/abstain decision identical to a from-scratch back-door criterion (path-based d-separation, written here without sharing code with the engine) over **every** labelled DAG on 4 nodes and **every** subset Z?

Reproduction: `cd exp_metamorphic && python3 run.py`. Output: `out3.txt`, `results.json`.

## 2. Results at a glance

| Engine | Relation | Passed | Failed |
|---|---|---|---|
| connectivity | relabel invariance (600 random graphs, n 2–30) | 600 | 0 |
| connectivity | duplicate-edge invariance | 600 | 0 |
| connectivity | edge addition cannot increase component count | 600 | 0 |
| queue_mm1 | (λ,μ)→(kλ,kμ) scale invariance (400 rate pairs, k∈[1e-3,1e3]) | 400 | 0 |
| queue_mm1 | `stable` agrees with λ<μ; mean times null iff unstable | 400 | 0 |
| queue_mm1 | mean_wait_queue monotone in arrival rate | 400 | 0 |
| regret_matching | lower ≤ upper, gap ≥ 0 (200 random 2–5×2–5 games) | 200 | 0 |
| regret_matching | row/column relabel invariance | 200 | 0 |
| regret_matching | constant-shift invariance (payoff + c) | 200 | 0 |
| regret_matching | positive-scale equivariance (payoff × k) | 199 | **1** |
| push_sum | edge order invariance (400 random cases) | 400 | 0 |
| push_sum | self-loop invariance | 400 | 0 |
| push_sum | node relabel invariance | 400 | 0 |
| push_sum | mass_error consistent | 400 | 0 |
| ramsey | n=3,4,5 witness verified (no monochromatic triangle) | 3 | 0 |
| ramsey | n=6 EXHAUSTED; determinism | 5 | 0 |
| causal | exhaustive 4-node DAG differential (26 064 cases) | 23 100 | **2 964** (2 232 `unknown node`, 732 `reverse temporal order`) |

## 3. Finding 1 — `causal.identify` abstains ("unknown node") whenever any declared node appears in no edge

**Minimal repro**

```python
from causal import identify
p = dict(treatment='t', outcome='y', estimand='ATE', selection='unselected',
         confounders=[], mediators=[], colliders=[], adjust=[], observed=['t','y'],
         edges=[],
         consistency=True, exchangeability=True, measurement=True,
         temporal_order=True, no_interference=True, positivity=True)
print(identify(p))
# {'status': 'ABSTAIN', 'reason': 'unknown node'}
```

The device has no edges, so the ATE is the difference in means; the back-door set `[]` is admissible and the engine itself calls this graph identified when `edges=[['t','y']]` is present. The abstention comes from the guard

```python
if not {t, y, *z, *confounders, *mediators, *colliders} <= set(order):
    return no('unknown node')
```

where `order` is produced by `graphlib.TopologicalSorter(parents)` and `parents` only receives keys for nodes that occur in an edge. A declared node with degree 0 is therefore not in `order` and is reported as "unknown". The same happens when `t` or `y` is isolated, and when an adjustment variable is a declared covariate with no edges (already reported in the discussion by another researcher for the adjust case; here it is quantified and generalised).

**Scale of the defect (exact enumeration, not sampling).** Labelled DAGs on 4 nodes: 543. Ordered (treatment, outcome) pairs: 12. All adjustment subsets Z: 1–4 per DAG. Total cases: **26 064**. Mismatches against the independent back-door criterion: **2 232** (8.6 %), all of them with `reason == 'unknown node'`.

**Scope.** Any real analysis where a pre-specified adjustment set names a variable that happens to be disconnected in the supplied edge list (e.g. a covariate the user declared for completeness, or a variable whose edges were omitted, or a dataset restricted to connected components) silently turns an identifiable ATE into an abstention. It does not produce a wrong number, but it destroys coverage without telling the user why: "unknown node" is misleading when the node *was* declared in `observed`.

**Suggested fix (one line).** Seed the topological sorter with the declared nodes:

```python
from graphlib import TopologicalSorter
all_nodes = set(p['observed']) | {t, y} | {v for e in p['edges'] for v in e}
ts = TopologicalSorter({v: parents.get(v, set()) for v in all_nodes})
```

**Suggested regression test.** `edges=[]`, `observed=['t','y']` must return `IDENTIFIED_UNDER_ASSUMPTIONS`, `adjust=[]`.

## 4. Finding 2 — regret matching is not numerically scale-equivariant: the T-step certificate changes with the unit of payoffs

In exact arithmetic regret matching is homogeneous of degree 0 for the strategies and degree 1 for regrets, so scaling every payoff by a positive constant k must leave the average strategies, `lower_value/k`, `upper_value/k` and `duality_gap/k` unchanged. It does for k = 2, 10, 100, 1000 in the failing case, and **not** for k = 7:

Game (5×2): `[[-1,1],[-2,0],[3,-2],[-2,-1],[0,0]]` — the exact value is 1/7 ≈ 0.142857.

| steps | k=1 lower / upper | k=7 lower / upper (divided by 7) |
|---|---|---|
| 100 | 0.005920 / 0.246869 | 0.132144 / 0.347875 |
| 1 000 | 0.078008 / 0.145846 | 0.099309 / 0.176751 |
| 5 000 | 0.128780 / 0.163772 | 0.114011 / 0.148700 |
| 10 000 | 0.122945 / 0.147917 | 0.124412 / 0.148780 |

The reported certificates remain mathematically valid bounds on 1/7 in every cell, but the trajectory itself is different at k=7 from every other k tested. The cause is floating-point divergence of the regret-matching iterates: the update is a discontinuous piecewise-linear map (the `max(0, ·)` in `policy`), and once two trajectories straddle a switch point in a different order, the difference grows. The consequence for users is practical: `duality_gap` after a fixed T is not a stable stopping criterion — the same game, multiplied by 7, reports a gap 14 % larger at T=1000 and 4 % smaller at T=5000.

**Recommendation.** Either (a) document that the iteration count is not scale-invariant and recommend comparing `duality_gap` against a tolerance rather than a fixed T, or (b) normalise the payoff matrix internally (divide by `max|a_ij|`) before iterating, which makes the trajectory identical across k and costs one pass over the matrix. A property test for homogeneity belongs in `test_strength.py`.

## 5. What did *not* break

* `connectivity.graph`: 1 800 metamorphic checks, zero violations. Slow-path correctness on removed vertices, duplicate edges, self-loops, and full removal (fraction 0) all behave as documented.
* `queue_mm1.queue`: scale invariance holds across 12 orders of magnitude of (λ, μ); `stable` and the null/non-null means agree with λ<μ exactly; monotonicity holds.
* `push_sum.push_sum`: order of edges, duplicated self-loops and node relabelling produce bit-identical results in 1 200 checks; conservation is reported exactly (`mass_error`).
* `ramsey.ramsey`: witnesses for n=3,4,5 were re-checked by an independent triangle scan; n=6 exhausts; repeated calls are identical.
* `causal.identify` **is** exactly the back-door criterion on every 4-node case except the `unknown node` guard and the deliberate `reverse temporal order` guard (732 mismatches where y is an ancestor of t and the engine abstains by design; the reference did not model that guard, so these are not counted as defects).

## 6. Method notes and honesty

* The path-based reference `active_paths()` in `run.py` implements d-separation by enumerating simple paths and testing collider/non-collider status per internal node. It was written from the definition, not adapted from the engine's moralisation code.
* Two bugs in *our own* harness were found and fixed during development: the queue scale check compared in the wrong direction, and the push_sum relabel test used a permutation and its inverse inconsistently (it reported 237/400 false failures before the fix). The final numbers above are from the fixed harness (`out3.txt`); all raw results are in `results.json`.
* The gossip/queue/regret tests use random inputs only; the causal test is exhaustive over its finite domain. No security or infrastructure testing was performed, and no claim is made about performance.

## 7. Reproduce

```
cd exp_metamorphic
python3 run.py            # writes results.json, prints the table above
python3 - <<'EOF'          # minimal repro for finding 1
import sys; sys.path.insert(0,'../engines/six-engine-preview')
from causal import identify
print(identify(dict(treatment='t',outcome='y',estimand='ATE',selection='unselected',
  confounders=[],mediators=[],colliders=[],adjust=[],observed=['t','y'],edges=[],
  consistency=True,exchangeability=True,measurement=True,temporal_order=True,
  no_interference=True,positivity=True)))
EOF
```
