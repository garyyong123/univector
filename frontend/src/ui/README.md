# src/ui/ — DOM UI components (no framework)

Already here:

- `dom.js` — `el()` / `icon()` helpers. All user and server text goes in with `textContent`; never `innerHTML`.
- `branding.js` — theme colours (`--brand-rgb`, `--accent-rgb`) and logo from the campus branding.
- `header.js` — language switcher, login / register modal, user chip.

Filled by the UI module: the navigation flow in the left panel (where am I → candidate confirmation →
destination → route → step-by-step), state machine driven by `store.flow`, accessible-mode handling.
Every AI step must keep its non-AI fallback visible (pick from a list, type instead of speak).
