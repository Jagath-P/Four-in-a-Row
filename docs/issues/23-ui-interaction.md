---
title: "web: board UI — interaction and animations"
labels: area:ui, prio:P0
milestone: v2.0
assignee: KAMALESH
---

Files: `v2/web/static/js/`. Depends on #21, #22. Pair with whoever takes #22.

Makes the board playable. The engine already sends the legal-move list and the
event list, so this is rendering and timing — do not recompute any rule here.

### Interaction
- **Phase 1**: hover previews the piece, click places. Cells where a placement
  would be illegal (because it would complete a line) are visibly disabled with
  a tooltip explaining why. That rule surprises everyone the first time — the UI
  has to teach it rather than just reject the click
- **Phase 2**: click your piece to select, legal destinations highlight, click
  to move. Click the same piece again to deselect. Drag-and-drop as a bonus
- **Reserve drops**: click a reserve piece in your tray, legal cells highlight,
  click to drop. Under the `adjacent` drop rule the highlight is the whole
  explanation of the rule
- A phase-transition moment: when the last piece is placed, pause and announce
  "placement complete, movement begins" rather than silently switching modes

### Animations
Driven by the `events` list from #21, played in sequence:
- Piece slides between cells on a transform transition, ~150ms, ease-out
- **The clear.** This is the signature moment of the game and deserves the most
  work: the completed line flashes along its axis, then the pieces travel to the
  scorer's reserve tray, then the tray count ticks up. Around 600ms total
- Score increments count up rather than snapping
- Last move marked persistently, so a spectator can see what just happened

Keep it under ~800ms total per move or it becomes tedious to watch. Add a speed
control and respect `prefers-reduced-motion`.

### Also
- Keyboard: arrows to move a cursor, enter to select, escape to deselect
- An `undo` button wired to the endpoint
- AI thinking indicator while a request is in flight — never a frozen board

### Done when
- [ ] A full human-vs-AI game playable start to finish, no console errors
- [ ] Someone outside the group plays a full game with no explanation of the
      rules beyond what the UI shows, and can say what phase they are in and why
      a click was rejected. This is the acceptance test that matters
- [ ] Clear animation correct for: one line, a run longer than K, two crossing lines
- [ ] No rule logic in any `.js` file
