# src/ui/ — DOM UI components (no framework)

Already here:

- `dom.js` — `el()` / `icon()` helpers. All user and server text goes in with `textContent`; never `innerHTML`.
- `branding.js` — theme colours (`--brand-rgb`, `--accent-rgb`) and logo from the campus branding.
- `header.js` — language switcher, login / register modal, user chip.

Filled by the UI module (Prompt 4): explore mode (category buttons per group from `src/categories.js`,
building info panel with description / opening hours / contact when present) and navigation mode in the
left panel (starting point picked by hand → destination → route → step-by-step), state in `store.mode` /
`store.start` / `store.flow`, accessible-mode handling. The starting point comes from search, a click on a
building, a common starting point or `api.understand(text, lang, 'start')`; the UI says it was chosen by
hand and never pretends there is GPS.
Every AI step must keep its non-AI fallback visible (pick from a list, type instead of speak).
