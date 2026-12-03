---
title: "web: analysis overlay"
labels: area:ui, prio:P2
milestone: v2.0
assignee: JAGATH
---

Depends on #21, #23. Last thing to build, first thing to cut if time runs short.

A toggle that shows what the AI is thinking. Worth building because it makes the
search visible in the demo, and "show us it is actually searching" is a question
a grader may well ask.

### Scope
- **Eval heatmap**: tint each empty cell by the eval of moving there, from the
  `/hint` endpoint. Use a diverging colour scale, blue to amber through neutral
- **Top 3 candidate moves** drawn as arrows with their scores
- **A search panel**: depth reached, nodes searched, nodes/sec, TT hit rate,
  time used, current eval as a bar leaning toward whoever is ahead
- **Threat markers**: ring any window at K-1, in the threatened player's colour.
  This also doubles as a hint feature for human players

### Done when
- [ ] Toggles cleanly on and off, no effect on play when off
- [ ] Heatmap and the panel update after every AI move
- [ ] Does not slow the board down — compute it only when the overlay is open
