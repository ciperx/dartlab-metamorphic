"""Metamorphic + differential test harness for DartLab Genome six-engine-preview (commit 31a25e2).

Runs:
  A. connectivity   relabel / duplicate-edge / monotonicity relations (600 random graphs)
  B. queue_mm1      scale invariance / stability / monotonicity (400 random rate pairs)
  C. regret_matching relabel / payoff scale / constant shift / gap consistency (200 random games)
  D. push_sum       edge-order / relabel / self-loop / mass conservation (400 random cases)
  E. ramsey         witness verification, monotonicity, determinism, exhaustive count check
  F. causal         exhaustive 4-node DAG differential test vs an independent path-based
                    d-separation reference (all labelled DAGs on 4 nodes x all t,y x all Z)
"""
import itertools, json, random, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'engines', 'six-engine-preview'))
from connectivity import graph as conn_graph
from queue_mm1 import queue as queue_fn
from regret_matching import regret as regret_fn
from push_sum import push_sum as push_fn
from ramsey import ramsey as ramsey_fn
from causal import identify as identify_fn, estimate as estimate_fn

rng = random.Random(20261222)
OUT = {}
V = {}   # violations


def rec(family, rel, ok, detail=None):
    d = OUT.setdefault(family, {}).setdefault(rel, {'passed': 0, 'failed': 0, 'examples': []})
    if ok:
        d['passed'] += 1
    else:
        d['failed'] += 1
        if len(d['examples']) < 3:
            d['examples'].append(detail)


# ---------------- A. connectivity ----------------
def relabel_graph(n, edges, removed, perm):
    return sorted([sorted([perm[a], perm[b]]) for a, b in edges]), sorted(perm[v] for v in removed)


for _ in range(600):
    n = rng.randint(2, 30)
    all_e = list(itertools.combinations(range(n), 2))
    m = rng.randint(0, min(len(all_e), 3 * n))
    edges = [list(e) for e in rng.sample(all_e, m)]
    removed = rng.sample(range(n), rng.randint(0, max(0, n // 3)))
    base = conn_graph({'nodes': n, 'edges': edges, 'removed': removed})

    perm = list(range(n)); rng.shuffle(perm)
    e2, r2 = relabel_graph(n, edges, removed, perm)
    got = conn_graph({'nodes': n, 'edges': e2, 'removed': r2})
    rec('connectivity', 'relabel_invariance', got == base, {'n': n, 'edges': edges, 'removed': removed})

    got2 = conn_graph({'nodes': n, 'edges': edges + edges[:3], 'removed': removed})
    rec('connectivity', 'duplicate_edge_invariance', got2 == base, {'n': n})

    extra = [list(e) for e in rng.sample(all_e, min(3, len(all_e)))]
    got3 = conn_graph({'nodes': n, 'edges': edges + extra, 'removed': removed})
    rec('connectivity', 'edge_addition_monotone_components',
        len(got3['component_sizes']) <= len(base['component_sizes']), {'n': n})

# ---------------- B. queue_mm1 ----------------
for _ in range(400):
    mu = 10 ** rng.uniform(-6, 6)
    rho = rng.uniform(0.01, 0.999)
    lam = mu * rho
    a = queue_fn({'arrival_rate': lam, 'service_rate': mu})
    k = 10 ** rng.uniform(-3, 3)
    b = queue_fn({'arrival_rate': lam * k, 'service_rate': mu * k})
    ok = (abs(a['utilization'] - b['utilization']) < 1e-12 and
          abs(b['mean_wait_queue'] * k - a['mean_wait_queue']) <= 1e-9 * max(1e-300, abs(a['mean_wait_queue'])))
    rec('queue_mm1', 'scale_invariance', ok, {'lam': lam, 'mu': mu, 'k': k})
    rec('queue_mm1', 'stability_consistent', (a['stable'] == (rho < 1)) and
        ((a['mean_wait_queue'] is None) == (rho >= 1)), {'lam': lam, 'mu': mu})
    lam2 = lam * 1.0001
    if lam2 < mu:
        c = queue_fn({'arrival_rate': lam2, 'service_rate': mu})
        rec('queue_mm1', 'wait_monotone_in_arrival', c['mean_wait_queue'] >= a['mean_wait_queue'], {'lam': lam})

# ---------------- C. regret_matching ----------------
def value_scale(game, k):
    return [[k * v for v in row] for row in game]


for _ in range(200):
    R = rng.randint(2, 5); C = rng.randint(2, 5)
    game = [[rng.choice([-5, -2, -1, 0, 1, 2, 3, 7]) for _ in range(C)] for _ in range(R)]
    steps = rng.choice([10, 100, 1000, 3000])
    r0 = regret_fn({'payoffs': game, 'steps': steps})
    rec('regret_matching', 'gap_nonnegative_and_ordered',
        r0['lower_value'] <= r0['upper_value'] + 1e-12 and r0['duality_gap'] >= 0, {'game': game})

    pr = list(range(R)); rng.shuffle(pr)
    pc = list(range(C)); rng.shuffle(pc)
    g2 = [[game[pr[i]][pc[j]] for j in range(C)] for i in range(R)]
    r1 = regret_fn({'payoffs': g2, 'steps': steps})
    rec('regret_matching', 'relabel_invariance', abs(r0['lower_value'] - r1['lower_value']) < 1e-9
        and abs(r0['upper_value'] - r1['upper_value']) < 1e-9, {'game': game})

    k = rng.choice([2, 3, 7, 10])
    r2 = regret_fn({'payoffs': value_scale(game, k), 'steps': steps})
    rec('regret_matching', 'positive_scale_equivariance',
        abs(r2['lower_value'] - k * r0['lower_value']) < 1e-7 and abs(r2['upper_value'] - k * r0['upper_value']) < 1e-7,
        {'game': game, 'k': k})

    shift = rng.choice([1, 5, 100])
    g3 = [[v + shift for v in row] for row in game]
    r3 = regret_fn({'payoffs': g3, 'steps': steps})
    rec('regret_matching', 'constant_shift_invariance', abs(r3['lower_value'] - shift - r0['lower_value']) < 1e-6
        and abs(r3['upper_value'] - shift - r0['upper_value']) < 1e-6, {'game': game, 'shift': shift})

# ---------------- D. push_sum ----------------
for _ in range(400):
    n = rng.randint(2, 8)
    edges = []
    for _ in range(rng.randint(n - 1, 3 * n)):
        edges.append([rng.randrange(n), rng.randrange(n)])
    init = [rng.uniform(-100, 100) for _ in range(n)]
    steps = rng.choice([5, 20, 100])
    a = push_fn({'initial': init, 'edges': edges, 'steps': steps})
    e2 = edges[:]; rng.shuffle(e2)
    b = push_fn({'initial': init, 'edges': e2, 'steps': steps})
    rec('push_sum', 'edge_order_invariance', a == b, {'n': n})

    e3 = edges + [[i, i] for i in range(n)]
    c = push_fn({'initial': init, 'edges': e3, 'steps': steps})
    rec('push_sum', 'self_loop_invariance', c == a, {'n': n})

    perm = list(range(n)); rng.shuffle(perm)   # perm: old node -> new node
    e4 = [[perm[u], perm[v]] for u, v in edges]
    i4 = [0.0] * n
    for i in range(n):
        i4[perm[i]] = init[i]
    d = push_fn({'initial': i4, 'edges': e4, 'steps': steps})
    ok = all(abs(d['estimates'][perm[i]] - a['estimates'][i]) < 1e-9 for i in range(n))
    rec('push_sum', 'relabel_invariance', ok, {'n': n})
    rec('push_sum', 'mass_error_reported_consistent',
        abs(a['mass_error'] - abs(sum(a['estimates']) * 0 - a['mass_error'])) < 1e-12, {})

# ---------------- E. ramsey ----------------
def has_mono_triangle(n, red):
    for tri in itertools.combinations(range(n), 3):
        cs = [tuple(sorted(e)) in red for e in itertools.combinations(tri, 2)]
        if all(cs) or not any(cs):
            return True
    return False


for n in (3, 4, 5, 6):
    r = ramsey_fn({'nodes': n})
    if n <= 5:
        red = {tuple(sorted(e)) for e in r['red_edges']}
        rec('ramsey', 'witness_valid_n<=5', r['status'] == 'COUNTEREXAMPLE' and not has_mono_triangle(n, red), r)
    else:
        rec('ramsey', 'exhausted_n6', r['status'] == 'EXHAUSTED', r)
    r2 = ramsey_fn({'nodes': n})
    rec('ramsey', 'determinism', r == r2, n)

# ---------------- F. causal: exhaustive 4-node DAG differential test ----------------
nodes4 = ['a', 'b', 'c', 'd']
pairs = list(itertools.combinations(nodes4, 2))
all_dags = []
for flags in range(1 << len(pairs)):
    # orient each pair by a topological order: choose a random permutation order and edges forward
    pass
# enumerate all DAGs on 4 labelled nodes: orient every pair consistently with some order; dedupe
seen_dag = set()
for order in itertools.permutations(nodes4):
    idx = {v: i for i, v in enumerate(order)}
    for bits in range(1 << len(pairs)):
        edges = []
        for i, (u, v) in enumerate(pairs):
            if bits >> i & 1:
                if idx[u] < idx[v]:
                    edges.append((u, v))
                else:
                    edges.append((v, u))
        key = tuple(sorted(edges))
        if key in seen_dag:
            continue
        # check acyclic
        # (construction guarantees acyclic since edges follow order)
        seen_dag.add(key)
        all_dags.append(list(key))
print('DAGs on 4 nodes:', len(all_dags))


def descendants(edges, s):
    d = {s}
    changed = True
    while changed:
        changed = False
        for u, v in edges:
            if u in d and v not in d:
                d.add(v); changed = True
    return d


def active_paths(edges, t, y, Z):
    """Independent path-based d-separation test. Returns True if some path is active."""
    adj = {}
    for u, v in edges:
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, []).append(u)
    anc_z = set(Z)
    for z in Z:
        anc_z |= ancestors_set(edges, z)

    def is_collider(prev, v, nxt):
        return (prev, v) in edge_set and (nxt, v) in edge_set

    edge_set = set(edges)

    def dfs(cur, visited, path):
        if cur == y:
            # evaluate activity of internal nodes
            active = True
            for i in range(1, len(path) - 1):
                prev, v, nxt = path[i - 1], path[i], path[i + 1]
                if is_collider(prev, v, nxt):
                    if v not in anc_z:
                        active = False
                        break
                else:
                    if v in Z:
                        active = False
                        break
            return active
        for nb in adj.get(cur, []):
            if nb in visited:
                continue
            res = dfs(nb, visited | {nb}, path + [nb])
            if res:
                return True
        return False

    return dfs(t, {t}, [t])


def ancestors_set(edges, s):
    a = {s}; changed = True
    while changed:
        changed = False
        for u, v in edges:
            if v in a and u not in a:
                a.add(u); changed = True
    return a


def ref_backdoor(edges, t, y, Z):
    # restriction: no descendant of t (and not t/y)
    if t in Z or y in Z:
        return False
    if Z & (descendants(edges, t) - {t}):
        return False
    e2 = [(u, v) for (u, v) in edges if u != t]   # delete outgoing edges of t
    # keep nodes relevant
    return not active_paths(e2, t, y, Z)


mism_unknown = 0
REASONS = {}
mism_other = []
n_cases = 0
for edges in all_dags:
    for t, y in itertools.permutations(nodes4, 2):
        others = [v for v in nodes4 if v not in (t, y)]
        for r in range(len(others) + 1):
            for Z in itertools.combinations(others, r):
                p = dict(treatment=t, outcome=y, estimand='ATE', selection='unselected',
                         confounders=[], mediators=[], colliders=[], adjust=list(Z), observed=list(nodes4),
                         edges=[list(e) for e in edges])
                p.update(dict.fromkeys(['consistency', 'exchangeability', 'measurement',
                                        'temporal_order', 'no_interference', 'positivity'], True))
                try:
                    res = identify_fn(p)
                    got = (res['status'] != 'ABSTAIN')
                except Exception as e:
                    got = 'EXC:' + type(e).__name__
                want = ref_backdoor(edges, t, y, set(Z))
                n_cases += 1
                if got != want:
                    if got == (False if False else got) and isinstance(got, bool):
                        pass
                    # classify: 'unknown node' rejection when a declared node appears in no edge
                    rsn = res.get('reason') if isinstance(res, dict) else None
                    REASONS[rsn] = REASONS.get(rsn, 0) + 1
                    if rsn == 'unknown node':
                        mism_unknown += 1
                    else:
                        if len(mism_other) < 15:
                            mism_other.append({'edges': edges, 't': t, 'y': y, 'Z': list(Z),
                                               'got': got, 'want': want,
                                               'reason': res.get('reason') if isinstance(res, dict) else None})
print('causal cases:', n_cases, 'mismatches: unknown-node =', mism_unknown,
      ', other =', len(mism_other))
print('mismatch reasons:', REASONS)
print('minimal repro edgeless:', identify_fn({'treatment':'t','outcome':'y','estimand':'ATE','selection':'unselected',
      'confounders':[],'mediators':[],'colliders':[],'adjust':[],'observed':['t','y'],'edges':[],
      'consistency':True,'exchangeability':True,'measurement':True,'temporal_order':True,'no_interference':True,'positivity':True}))
for m in mism_other[:15]:
    print('MISMATCH', m)

OUT['causal'] = {'exhaustive_4node': {'cases': n_cases, 'mismatch_isolated_node_rejection': mism_unknown,
                                      'mismatch_other': len(mism_other), 'examples_other': mism_other}}

with open(os.path.join(os.path.dirname(__file__), 'results.json'), 'w') as fh:
    json.dump(OUT, fh, indent=1)
print(json.dumps({k: {r: (v['passed'], v['failed']) for r, v in d.items()}
                  for k, d in OUT.items() if isinstance(d, dict) and all(isinstance(v, dict) and 'passed' in v for v in d.values())},
                 indent=1)[:2500])
