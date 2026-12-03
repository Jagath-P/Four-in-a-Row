---
title: "docs: README, architecture write-up and results report"
labels: area:docs, prio:P0
milestone: v2.0
assignee: JAGATH
---

Depends on all four tables landing. Start the skeleton on day one and fill it as
results arrive — writing it at the end is how projects lose marks they already
earned.

### README.md
- What the game is, in three sentences a stranger understands
- A screenshot or GIF of the board, right at the top
- How to install and run: `pip install -r requirements.txt`, then the server, then the experiments
- The option table, and the shipped default config with a line on why it was chosen
- Links to RULES.md, ARCHITECTURE.md, and the results
- **Who did what**, by name, with the issues each person owned. TAs read this
- The v1 link and the `v1.0` tag, so the continuity from the Connect 4 version is visible

### docs/REPORT.md
The actual submission write-up:
1. **The game**, and the lineage — Teeko and Nine Men's Morris for place-then-move,
   Gomoku for lines on an open grid, Connect6 for the 1-2-2 opening, Shogi and
   Crazyhouse for the reserve, Candy Crush for clearing. Naming the influences
   makes the novelty claim credible rather than weakening it. The new part is the
   loop: clear a line, get the pieces back, redeploy
2. **State space.** 8x8 with 20 pieces is roughly 10^22 positions, against about
   4.5x10^12 for Connect 4 and 5x10^20 for checkers, which took 18 years to
   solve. That is the argument for why search plus a heuristic is the only
   option here, and it frames the whole project
3. **The engine**, and the two provable properties: clears cannot cascade, and
   piece count is conserved
4. **The agents**, and why `turns_used` has to be in the state and the hash
5. **Results**: Tables A, B, C, D with the figures
6. **What we found**, the negative results included — uniform MCTS playouts
   failing, the sign of the reserve weight, whether 1-2-2 actually helped
7. **Limitations and future work**: self-play weight tuning, AlphaZero-lite on
   6x6, square scoring patterns, threat-space search

### Done when
- [ ] README has a screenshot and a working quickstart someone outside the group followed
- [ ] REPORT.md cites every table from `results/` with real numbers, no placeholders
- [ ] Contributions section complete
