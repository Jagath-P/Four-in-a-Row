# The pie rule, measured (#31)

`small` preset, colours balanced over every cell, 95% Wilson intervals, a draw counting half to both sides. The **placer** is the agent that made the first placement, scored wherever the swap left it sitting; the **chooser** is the one that was offered the swap. `A as placer` / `A as chooser` are the first-named agent's own win rate in each seat, which is the only way to tell the agent apart from the seat in an asymmetric pairing.

| Pairing | Rnd plies | Opening | Games | Swap elected | P(side 1 wins) | P(placer wins) | A as placer | A as chooser |
|:---|---:|:---|---:|---:|---:|---:|---:|---:|
| `alphabeta:2` mirror | 0 | `alternate` | 384 | 0.0% | 83.5% (79-87%) | 83.5% (79-87%) | - | - |
| `alphabeta:2` mirror | 0 | `1-2-2` | 384 | 0.0% | 15.8% (12-20%) | 15.8% (12-20%) | - | - |
| `alphabeta:2` mirror | 0 | `pie` | 384 | 100.0% | 84.4% (80-88%) | 15.6% (12-20%) | - | - |
| `alphabeta:2` mirror | 3 | `alternate` | 384 | 0.0% | 49.3% (44-54%) | 49.3% (44-54%) | - | - |
| `alphabeta:2` mirror | 3 | `1-2-2` | 384 | 0.0% | 34.9% (30-40%) | 34.9% (30-40%) | - | - |
| `alphabeta:2` mirror | 3 | `pie` | 384 | 44.0% | 49.5% (45-54%) | 43.2% (38-48%) | - | - |
| `alphabeta:2` vs `greedy` | 0 | `alternate` | 384 | 0.0% | 34.5% (30-39%) | 34.5% (30-39%) | 69.0% (62-75%) | 100.0% (98-100%) |
| `alphabeta:2` vs `greedy` | 0 | `1-2-2` | 384 | 0.0% | 19.0% (15-23%) | 19.0% (15-23%) | 38.0% (31-45%) | 100.0% (98-100%) |
| `alphabeta:2` vs `greedy` | 0 | `pie` | 384 | 100.0% | 29.9% (26-35%) | 70.1% (65-74%) | 100.0% (98-100%) | 59.9% (53-67%) |
| `alphabeta:2` vs `greedy` | 3 | `alternate` | 384 | 0.0% | 50.3% (45-55%) | 50.3% (45-55%) | 67.7% (61-74%) | 67.2% (60-73%) |
| `alphabeta:2` vs `greedy` | 3 | `1-2-2` | 384 | 0.0% | 46.7% (42-52%) | 46.7% (42-52%) | 63.0% (56-70%) | 69.5% (63-76%) |
| `alphabeta:2` vs `greedy` | 3 | `pie` | 384 | 47.4% | 47.9% (43-53%) | 40.9% (36-46%) | 60.4% (53-67%) | 78.6% (72-84%) |
| `greedy` mirror | 0 | `alternate` | 384 | 0.0% | 81.2% (77-85%) | 81.2% (77-85%) | - | - |
| `greedy` mirror | 0 | `1-2-2` | 384 | 0.0% | 100.0% (99-100%) | 100.0% (99-100%) | - | - |
| `greedy` mirror | 0 | `pie` | 384 | 100.0% | 81.8% (78-85%) | 18.2% (15-22%) | - | - |
| `greedy` mirror | 3 | `alternate` | 384 | 0.0% | 51.8% (47-57%) | 51.8% (47-57%) | - | - |
| `greedy` mirror | 3 | `1-2-2` | 384 | 0.0% | 51.6% (47-57%) | 51.6% (47-57%) | - | - |
| `greedy` mirror | 3 | `pie` | 384 | 46.4% | 55.7% (51-61%) | 45.8% (41-51%) | - | - |

## What it says

**`alphabeta:2` mirror, 0 random opening plies**

- The swap is elected in 100.0% of `pie` games. Before #31 it was about 3%, and each of those was the random opening rolling SWAP out of the legal list by accident rather than an agent choosing it.
- **Read the side rates in this block with care.** With no random opening these agents play nearly the same game every time - a seeded tie-break is the only thing that varies - and one opening here sits 34 pp from even. That is closer to one game repeated 384 times than to a sample of 384, which is the failure docs/CONVENTIONS.md warns about. Take fairness numbers from the 3-random-ply block; this block is here because it is the only one where the first placement is the *placer's own choice*, which is what the pie rule is a claim about.
- P(placer wins): 83.5% under `alternate`, 15.6% under `pie`, -67.8 pp. The intervals are disjoint, so the pie rule moves it.
- P(side 1 wins) barely moves (+0.9 pp), and must not: in a mirror pairing the swap exchanges two identical agents, so it cannot change the distribution over *sides*. That invariance is a check on the harness, not a finding about the pie rule - reading it as one is exactly the mistake #31 was filed about.

**`alphabeta:2` mirror, 3 random opening plies**

- The swap is elected in 44.0% of `pie` games. Before #31 it was about 3%, and each of those was the random opening rolling SWAP out of the legal list by accident rather than an agent choosing it.
- P(placer wins): 49.3% under `alternate`, 43.2% under `pie`, -6.1 pp, which the intervals cannot separate from no effect.
- P(side 1 wins) barely moves (+0.1 pp), and must not: in a mirror pairing the swap exchanges two identical agents, so it cannot change the distribution over *sides*. That invariance is a check on the harness, not a finding about the pie rule - reading it as one is exactly the mistake #31 was filed about.

**`alphabeta:2` vs `greedy`, 0 random opening plies**

- The swap is elected in 100.0% of `pie` games. Before #31 it was about 3%, and each of those was the random opening rolling SWAP out of the legal list by accident rather than an agent choosing it.
- **Read the side rates in this block with care.** With no random opening these agents play nearly the same game every time - a seeded tie-break is the only thing that varies - and one opening here sits 31 pp from even. That is closer to one game repeated 384 times than to a sample of 384, which is the failure docs/CONVENTIONS.md warns about. Take fairness numbers from the 3-random-ply block; this block is here because it is the only one where the first placement is the *placer's own choice*, which is what the pie rule is a claim about.
- P(placer wins): 34.5% under `alternate`, 70.1% under `pie`, +35.5 pp. The intervals are disjoint, so the pie rule moves it.
- Choosing the side is worth -40.1 pp to the first-named agent under `pie`, against +31.0 pp for the same seat under `alternate` where there is nothing to choose. The difference, -71.1 pp, is the pie rule's effect with agent strength held fixed - which is the asymmetric measurement #31 asked for.

**`alphabeta:2` vs `greedy`, 3 random opening plies**

- The swap is elected in 47.4% of `pie` games. Before #31 it was about 3%, and each of those was the random opening rolling SWAP out of the legal list by accident rather than an agent choosing it.
- P(placer wins): 50.3% under `alternate`, 40.9% under `pie`, -9.4 pp, which the intervals cannot separate from no effect.
- Choosing the side is worth +18.2 pp to the first-named agent under `pie`, against -0.5 pp for the same seat under `alternate` where there is nothing to choose. The difference, +18.8 pp, is the pie rule's effect with agent strength held fixed - which is the asymmetric measurement #31 asked for.

**`greedy` mirror, 0 random opening plies**

- The swap is elected in 100.0% of `pie` games. Before #31 it was about 3%, and each of those was the random opening rolling SWAP out of the legal list by accident rather than an agent choosing it.
- **Read the side rates in this block with care.** With no random opening these agents play nearly the same game every time - a seeded tie-break is the only thing that varies - and one opening here sits 50 pp from even. That is closer to one game repeated 384 times than to a sample of 384, which is the failure docs/CONVENTIONS.md warns about. Take fairness numbers from the 3-random-ply block; this block is here because it is the only one where the first placement is the *placer's own choice*, which is what the pie rule is a claim about.
- P(placer wins): 81.2% under `alternate`, 18.2% under `pie`, -63.0 pp. The intervals are disjoint, so the pie rule moves it.
- P(side 1 wins) barely moves (+0.5 pp), and must not: in a mirror pairing the swap exchanges two identical agents, so it cannot change the distribution over *sides*. That invariance is a check on the harness, not a finding about the pie rule - reading it as one is exactly the mistake #31 was filed about.

**`greedy` mirror, 3 random opening plies**

- The swap is elected in 46.4% of `pie` games. Before #31 it was about 3%, and each of those was the random opening rolling SWAP out of the legal list by accident rather than an agent choosing it.
- P(placer wins): 51.8% under `alternate`, 45.8% under `pie`, -6.0 pp, which the intervals cannot separate from no effect.
- P(side 1 wins) barely moves (+3.9 pp), and must not: in a mirror pairing the swap exchanges two identical agents, so it cannot change the distribution over *sides*. That invariance is a check on the harness, not a finding about the pie rule - reading it as one is exactly the mistake #31 was filed about.

