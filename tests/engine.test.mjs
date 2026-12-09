// Tests for udvælgelsen af spil (engine.js). Kør: node --test tests/
// Facit i fixtures/expected.json er lavet med den gamle side (logikken inde i index.html, kørt i jsdom)
// på et fast udsnit af rigtige data, så testene viser at engine.js vælger præcis de samme spil.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { E, load } from '../scripts/selection.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const FX = path.join(here, 'fixtures');
const ROOT = path.join(here, '..');
const exp = JSON.parse(fs.readFileSync(path.join(FX, 'expected.json'), 'utf8'));
const CMODES = ['strict', 'std', 'loose', 'wide'];
const PMODES = ['value', 'hp', 'best', 'loose', 'std', 'strict', 'wide'];

for (const src of ['af', 'fd']) {
  test(`samme spil som den gamle side (${src === 'af' ? 'API-Football' : 'football-data.org som reserve'})`, () => {
    const now = Date.parse(exp[src].now);
    // Reserven (football-data.org) bruges kun, når API-Football-data mangler eller er for gamle. Facit blev lavet med
    // API-Football-data, der var 7 timer gamle (dengang grænsen); nu er grænsen 36 timer, så her udelades de i stedet.
    const rd = (f) => JSON.parse(fs.readFileSync(path.join(FX, f), 'utf8'));
    const ld = (good) => src === 'af' ? load(FX, { now, good }) : E.run(null, rd('data.json'), { now, good: good ? rd('good.json') : null });
    const noGood = ld(false), withGood = ld(true);
    assert.equal(noGood.af, src === 'af');
    for (const m of CMODES) assert.deepEqual(E.cands(noGood, m), exp[src].cands[m], `cands ${m}`);
    for (const m of PMODES) assert.deepEqual(E.picks(withGood, m), exp[src].picks[m], `picks ${m}`);
  });
}

test('facit indeholder rigtige anbefalinger (ellers tester golden-testen ingenting)', () => {
  assert.ok(exp.af.picks.value.length > 0 && exp.af.picks.hp.length > 0);
  assert.ok(exp.af.cands.wide.length > 100 && exp.fd.cands.loose.length > 0);
});

test('value/hp kommer kun fra good.json', () => {
  const ctx = load(FX, { now: Date.parse(exp.af.now) });
  assert.deepEqual(E.picks(ctx, 'value'), []);
  assert.deepEqual(E.picks(ctx, 'hp'), []);
  const good = JSON.parse(fs.readFileSync(path.join(FX, 'good.json'), 'utf8'));
  const withGood = load(FX, { now: Date.parse(exp.af.now), good: true });
  for (const cat of ['value', 'hp'])
    for (const p of E.picks(withGood, cat)) assert.ok(good.bets[`${p.fid}|${p.mk}`].cats.includes(cat));
});

test('value-bets fra Pinnacle-scannet i good.json vises, også når streak-kravene ikke er opfyldt', () => {
  const now = Date.parse(exp.af.now), plain = load(FX, { now });
  const a = plain.ALL.find((a) => a.res.some((r) => !r.elig && E.oddFor(a.it.fx, r)));
  const r = a.res.find((r) => !r.elig && E.oddFor(a.it.fx, r)), key = `${a.it.fx.id}|${r.id}`;
  const good = JSON.parse(fs.readFileSync(path.join(FX, 'good.json'), 'utf8'));
  assert.ok(!E.picks(load(FX, { now, good: true }), 'value').some((p) => `${p.fid}|${p.mk}` === key));
  good.bets[key] = { est: 0.5, ev: 0.05, str: 'Pinnacle', n: null, cats: ['value'] };
  const ctx = E.run(JSON.parse(fs.readFileSync(path.join(FX, 'data_af.json'), 'utf8')), null, { now, good });
  assert.ok(E.picks(ctx, 'value').some((p) => `${p.fid}|${p.mk}` === key));
});

test('valg af datakilde: API-Football op til 36 timer med kommende kampe, ellers football-data.org, ellers gammel API-Football', () => {
  const t = Date.parse('2026-01-01T12:00:00Z');
  const af = { generated: '2026-01-01T07:00:00Z', fixtures: [{ d: '2026-01-03T18:00:00Z' }] }, fd = { source: 'fd' };
  assert.equal(E.pickSource(af, fd, t), af);                    // 5 timer gammel
  assert.equal(E.pickSource(af, fd, t + 2 * 36e5), af);         // 7 timer gammel: før skiftede siden her til football-data.org
  assert.equal(E.pickSource(af, fd, t + 30 * 36e5), af);        // 35 timer gammel, kampen er ikke startet
  assert.equal(E.pickSource(af, fd, t + 32 * 36e5), fd);        // 37 timer gammel
  assert.equal(E.pickSource(af, null, t + 32 * 36e5), af);      // intet alternativ: brug det gamle
  assert.equal(E.pickSource({ ...af, fixtures: [{ d: '2026-01-01T11:00:00Z' }] }, fd, t), fd); // alle kampe er startet
  assert.equal(E.pickSource({ ...af, fixtures: [] }, fd, t), fd);
  assert.equal(E.pickSource(null, null, t), null);
});

test('scripts/cands.mjs og scripts/log_picks.mjs skriver de samme spil', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tt-'));
  for (const f of ['data_af.json', 'data.json', 'good.json']) fs.copyFileSync(path.join(FX, f), path.join(dir, f));
  const env = { ...process.env, TT_NOW: exp.af.now };
  execFileSync('node', [path.join(ROOT, 'scripts/cands.mjs'), dir, path.join(dir, 'cands.json')], { env });
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, 'cands.json'), 'utf8')), exp.af.cands);
  execFileSync('node', [path.join(ROOT, 'scripts/log_picks.mjs')], { env, cwd: dir });
  const p = JSON.parse(fs.readFileSync(path.join(dir, 'picks_now.json'), 'utf8')).picks;
  assert.deepEqual(p, { value: exp.af.picks.value, hp: exp.af.picks.hp });
  fs.rmSync(dir, { recursive: true });
});

test('siden bruger engine.js og har ikke sin egen kopi af logikken', () => {
  const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
  assert.match(html, /<script src="engine\.js[^"]*"><\/script>/);
  for (const name of ['function analyzeMatch', 'function computeBase', 'function prepare', 'PLAY.push(']) assert.ok(!html.includes(name), name);
});

test('konklusion: høj sandsynlighed med negativ EV er ingen dokumenteret værdi', () => {
  assert.equal(E.verdict({ cats: ['hp'], ev: -0.06, est: 0.8, str: 'God' }).k, 'none');
  assert.equal(E.verdict({ cats: ['hp'], ev: 0.02, est: 0.8, str: 'God' }).k, 'weak');
  assert.equal(E.verdict({ cats: ['value'], ev: 0.05, est: 0.6, str: 'Pinnacle' }).k, 'value');
  assert.equal(E.verdict({ cats: ['value'], ev: 0.05, est: 0.6, str: 'God' }).k, 'weak'); // value uden Pinnacle er ikke dokumenteret
  assert.equal(E.verdict(null), null);
  // kortspil: usikre, indtil bookmakernes kortregler er tjekket (Viktors valg 9. dec.)
  assert.equal(E.verdict({ cats: ['value'], ev: 0.05, est: 0.6, str: 'Pinnacle' }, 'ku4.5').k, 'weak');
  assert.equal(E.verdict({ cats: ['value'], ev: 0.05, est: 0.6, str: 'Pinnacle' }, 'P123card').k, 'weak');
  assert.equal(E.verdict({ cats: ['value'], ev: 0.05, est: 0.6, str: 'Pinnacle' }, 'cu10.5').k, 'value');
});

test('kombi: EV kun med kalibrerede estimater og ben fra hver sin kamp', () => {
  const a = { fid: 1, p: 0.8, o: 1.3, est: true }, b = { fid: 2, p: 0.75, o: 1.4, est: true };
  const s = E.comboSum([a, b]);
  assert.ok(Math.abs(s.p - 0.6) < 1e-9 && Math.abs(s.o - 1.82) < 1e-9);
  assert.ok(Math.abs(s.ev - (0.6 * 1.82 - 1)) < 1e-9);
  assert.equal(E.comboSum([a, { ...b, est: false }]).ev, null); // rå streak-sandsynlighed
  assert.equal(E.comboSum([a, { ...b, fid: 1 }]).ev, null);      // samme kamp
  assert.equal(E.comboSum([a, { ...b, o: null }]).ev, null);     // mangler odds
});
