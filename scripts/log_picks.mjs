// Kører Top Trends-siden i jsdom på de hentede data og gemmer de spil, siden anbefaler lige nu.
// Bruges af GitHub Actions til historikken. Skriver picks_now.json.
import { JSDOM } from 'jsdom';
import fs from 'node:fs';

const html = fs.readFileSync('index.html', 'utf8');
const files = { 'data_af.json': 'data_af.json', 'data.json': 'data.json', 'history.json': 'history.json', 'good.json': 'good.json' };
const dom = new JSDOM(html, {
  url: 'https://vtessum-glitch.github.io/Top-Trends/',
  runScripts: 'dangerously',
  pretendToBeVisual: true,
  beforeParse(w) {
    w.fetch = async (u) => {
      const name = Object.keys(files).find((k) => String(u).includes(k));
      if (!name || !fs.existsSync(files[name])) return { ok: false, json: async () => null };
      const body = fs.readFileSync(files[name], 'utf8');
      return { ok: true, json: async () => JSON.parse(body) };
    };
    w.scrollTo = () => {};
    w.HTMLElement.prototype.scrollIntoView = () => {};
  },
});
const w = dom.window;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
for (let i = 0; i < 100 && !w.__TT; i++) await sleep(100);
if (!w.__TT) { console.error('Siden startede ikke'); process.exit(1); }
await w.__TT.scanAll();
const err = w.document.querySelector('#err')?.textContent;
if (err) { console.error('Fejl fra siden:', err); process.exit(1); }
const out = { t: new Date().toISOString(), picks: {} };
// Historikken logger de to strategier hver for sig (value og high probability), med de tal siden viser
out.picks.value = w.__TT.picks('value');
out.picks.hp = w.__TT.picks('hp');
fs.writeFileSync('picks_now.json', JSON.stringify(out));
console.log('Anbefalinger:', Object.entries(out.picks).map(([k, v]) => `${k}=${v.length}`).join(' '));
w.close();
process.exit(0);
