// Eksporterer alle kandidat-spil (alle tilstande) til den daglige dybe analyse. Brug: node scripts/cands.mjs . cands.json
// Kører udvælgelsen i engine.js direkte (samme kode som siden). good.json bruges ikke her – den laves bagefter af deep.py.
import fs from 'node:fs';
import { E, load } from './selection.mjs';

const ctx = load(process.argv[2] || '.');
const out = {};
for (const m of ['strict', 'std', 'loose', 'wide']) out[m] = ctx ? E.cands(ctx, m) : [];
out.kort = ctx ? E.cardTable(ctx) : {}; // dommeranalysens kortmodel for alle kampe (bruges af deep.py til kortspil)
fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 1));
console.log(Object.entries(out).map(([k, v]) => k + '=' + (Array.isArray(v) ? v.length : Object.keys(v).length)).join(' '));
