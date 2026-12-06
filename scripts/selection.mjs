// Fælles indlæsning for scripts der skal bruge sidens udvælgelse af spil (engine.js) – uden browser.
// Læser data_af.json / data.json / good.json fra en mappe og kører samme analyse som siden (alle ligaer, 3 dage frem).
import fs from 'node:fs';
import { createRequire } from 'node:module';

export const E = createRequire(import.meta.url)('../engine.js');

const readJSON = (f) => { try { return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : null; } catch (e) { return null; } };

// opts.good: brug good.json (som siden gør) · opts.now: tidspunkt i ms (standard: nu, eller TT_NOW hvis sat)
export function load(dir = '.', opts = {}) {
  const now = opts.now ?? (process.env.TT_NOW ? Date.parse(process.env.TT_NOW) : Date.now());
  const good = opts.good ? readJSON(dir + '/good.json') : null;
  return E.run(readJSON(dir + '/data_af.json'), readJSON(dir + '/data.json'), { now, good });
}
