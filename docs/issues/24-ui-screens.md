---
title: "web: new game screen, results screen and replay"
labels: area:ui, prio:P1
milestone: v2.0
assignee: JAGATH
---

Depends on #21, #22.

### New game screen
Every option from the RULES.md table, with the defaults preselected and a
live-updating preview of the board size. Opponent choice: human, or any agent
from the ladder with its depth. Show each agent's Elo from Table A next to it
once #15 lands — a difficulty picker backed by measured ratings is a nice touch
and costs nothing.

Presets so a demo does not need fiddling: **Standard** (8x8, K=5, the shipped
default), **Quick** (6x6, K=4, S=1, for showing the whole game in 2 minutes),
**Large** (10x10, K=6).

Build the Quick preset first. It is what gets used in the presentation, because
nobody will sit through a full 8x8 game in front of the room.

### Pie rule prompt
If the pie opening is selected, P2 needs a clear "keep this side or swap?" modal
after P1's first placement. Depends on #7.

### Results screen
Winner, final scores, game length, the full move list, and the score events on a
timeline. A "download game record" button for the JSON, and a replay control
that steps through the record using the same rendering as the live board.

Replay is worth the effort beyond the UI: it is how everyone debugs a game where
a bot did something strange, and the presentation can replay a good game rather
than risking a live one.

### Done when
- [ ] Every option in RULES.md settable, and an invalid combination explains itself
- [ ] All three presets start a valid game
- [ ] A downloaded record replays correctly, step forward and back
- [ ] Pie rule prompt works
