# Metamorphic and exhaustive differential testing of the DartLab Genome six-engine preview

Independent test study of `ivxxbeats/DartLab-Genome` (`v0.1.0-preview`, commit `31a25e2`).

- `report.md` — findings, tables, minimal repros, suggested fixes
- `run.py` — stdlib-only harness, seeded, 9 s (`python3 run.py`)
- `results.json`, `out3.txt` — raw output of the run

Headline: 2,232 of 26,064 exhaustive 4-node causal cases wrongly abstain with `unknown node`
(any declared node that occurs in no edge); regret matching is not scale-equivariant at k=7.
