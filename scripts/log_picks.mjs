// Gemmer de spil, siden anbefaler lige nu, ud fra de hentede data. Bruges af GitHub Actions til historikken. Skriver picks_now.json.
// Kører udvælgelsen i engine.js direkte (samme kode som siden), med good.json som på siden.
import fs from 'node:fs';
import { E, load } from './selection.mjs';

const ctx = load('.', { good: true });
if (!ctx) { console.error('Data er ikke klar endnu. Den automatiske hentning på GitHub har ikke kørt.'); process.exit(1); }
const out = { t: new Date().toISOString(), picks: {} };
// Historikken logger de to strategier hver for sig (value og high probability), med de tal siden viser
out.picks.value = E.picks(ctx, 'value');
out.picks.hp = E.picks(ctx, 'hp');
fs.writeFileSync('picks_now.json', JSON.stringify(out));
console.log('Anbefalinger:', Object.entries(out.picks).map(([k, v]) => `${k}=${v.length}`).join(' '));
