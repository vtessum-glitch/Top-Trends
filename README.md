# Top-Trends

Fodbold-betting-tips på https://vtessum-glitch.github.io/Top-Trends/

- `index.html` – siden (visning, Mine spil, kombier).
- `engine.js` – analysen og udvælgelsen af spil. Bruges både af siden og af scripts i GitHub Actions, så de altid vælger de samme spil.
- `motivation.js` – kampmotivation (motivation 1–10, kampens betydning, scenarier). Se `docs/kampmotivation.md`.
- `scripts/` – hentning af data og den timelige kørsel (`.github/workflows/update-data.yml`). `cands.mjs` og `log_picks.mjs` kører `engine.js` direkte med Node, uden browser.
- `tests/` – tests af udvælgelsen: `node --test tests/*.test.mjs` (kræver kun Node 20+). Facit i `tests/fixtures/expected.json` er lavet med den gamle side på et fast udsnit af rigtige data.
