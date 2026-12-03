---
title: "web: board UI — visual design system"
labels: area:ui, prio:P0
milestone: v2.0
assignee: SARTHAK
---

Files: `v2/web/templates/`, `v2/web/static/css/`. **Depends on nothing.**
Build it today against a hardcoded board in the HTML — a static arrangement of
pieces, scores and reserve counts typed in by hand. #20 wires it to the real
API later. This is the single most independent issue in the repo, which is why
it is a good one to do while the engine is still being written.

The brief is a frontend that looks **designed, not generated**. That is a real
requirement — the last submission lost marks partly for not standing out, and
this is the first thing the room sees. It is also the part that is easy to do
badly by reaching for defaults.

### Hard constraints
- **No CSS framework.** No Bootstrap, no Tailwind CDN, no component library.
  Default framework styling is exactly the look to avoid
- **A committed palette.** Pick 5-6 colours, write them as CSS custom properties
  in one `:root` block, and use nothing outside it. Two player colours that stay
  distinguishable for red-green colourblind viewers — blue/amber, not red/green.
  A dark board surface reads better than light for a game grid
- **A real type scale.** One font (a good Google Font is fine), 3-4 sizes from a
  ratio, consistent weights. Tabular numerals for the score and clocks so they
  do not jitter
- **Space is the design.** Generous consistent padding from a 4px or 8px scale.
  Cramped layouts are what read as unpolished
- **No emoji as UI.** Inline SVG for icons, or no icons
- **Restraint.** One accent colour, one shadow depth, borders OR fills but not
  both everywhere. No gradients on everything, no glow, no 6 competing colours

### Layout
Board centre stage and square at any window size, using `aspect-ratio` and
`clamp()` so it scales from a laptop to the projector without a media query per
size. Reserve trays flanking it, left and right, each showing its player's
score, reserve count and turns remaining. A status line that always states
whose turn it is and what phase the game is in — the two-phase structure is the
novel part of the game and a spectator has to be able to follow it.

### Board rendering
CSS grid of cells, pieces as absolutely-positioned elements with `transform`.
Position pieces by transform rather than by grid cell, because #20 needs to
animate them between cells and transforms are the only thing that animates
smoothly.

### Done when
- [ ] Renders a board for every N from 6 to 10 with no layout break
- [ ] Palette entirely in custom properties, no hardcoded colours anywhere
- [ ] Legible on a projector: check at 1024x768 and at 200% zoom
- [ ] No framework CSS in the repo
- [ ] A screenshot posted in this issue for the group to react to before #20 starts
