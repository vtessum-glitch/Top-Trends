// Tests af kampmotivation (motivation.js) på konstruerede tabeller, hvor svaret kan regnes efter i hånden.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const M = createRequire(import.meta.url)('../motivation.js');
const E = createRequire(import.meta.url)('../engine.js');

const NOW = Date.parse('2027-05-20T12:00:00Z');
const day = (n) => new Date(NOW + n * 864e5).toISOString();

// Liga med 20 hold. pts[i] = point for holdet med id i+1 (sorteret: id 1 er nr. 1). Zoner som API-Football beskriver dem.
function league(pts, played, opts = {}) {
  const rows = pts.map((p, i) => ({
    team: i + 1, tn: 'Hold ' + (i + 1), p: i + 1, pts: p, pl: played, c: 39, n: pts.length, g: 'Premier League',
    desc: i < 4 ? 'Promotion - Champions League (League phase)' : i === 4 ? 'Promotion - Europa League (League phase)' : i >= 17 ? 'Relegation - Championship' : null,
  }));
  return { stand: { 39: { s: 2026, rows } }, sched: { 39: opts.sched || [] }, table: {}, results: [], players: {}, fixtures: [], now: NOW };
}
const fx = (h, a, extra = {}) => ({ id: 999, d: day(1), code: 39, lg: 'England: Premier League', cup: false, h, a, hn: 'Hold ' + h, an: 'Hold ' + a, ...extra });
// Sidste runde: alle spiller én kamp (parvis 1-20, 2-19 ... men holdene i testen mødes selv)
function lastRound(pairs) { return pairs.map(([h, a], i) => [i === 0 ? 999 : 1000 + i, day(1), h, a, 'Regular Season - 38']); }

test('sidste runde: nr. 4 mod nr. 5 – uafgjort er nok for den ene, den anden skal vinde', () => {
  const pts = [80, 75, 70, 62, 60, 50, 49, 48, 47, 46, 45, 44, 43, 42, 41, 40, 39, 30, 29, 20];
  const ctx = league(pts, 37, { sched: lastRound([[4, 5], [1, 20], [2, 19], [3, 18], [6, 17], [7, 16], [8, 15], [9, 14], [10, 13], [11, 12]]) });
  const m = M.analyze(fx(4, 5), ctx);
  assert.match(m.h.need, /^Uafgjort er nok/);
  assert.match(m.a.need, /^Skal vinde/);
  assert.equal(m.imp, 'Afgørende');
  assert.ok(m.h.s >= 7 && m.a.s >= 9, `scores ${m.h.s}/${m.a.s}`);
  assert.ok(m.intF > 1 && m.intF <= 1.15);
});

test('sikret og intet at spille for giver lav motivation og fravælger vinder-spil mod et motiveret hold', () => {
  // Hold 10 midt i tabellen med 2 kampe tilbage: kan hverken nå Europa eller rykke ned. Hold 18 kæmper mod nedrykning.
  const pts = [85, 80, 76, 72, 60, 55, 52, 50, 48, 47, 46, 45, 44, 43, 42, 38, 36, 35, 25, 20];
  const sched = [[999, day(1), 10, 18, 'R37'], [1001, day(8), 10, 1, 'R38'], [1002, day(8), 18, 2, 'R38'],
    [1003, day(1), 16, 3, 'R37'], [1004, day(8), 16, 4, 'R38'], [1005, day(1), 17, 5, 'R37'], [1006, day(8), 17, 6, 'R38'],
    [1007, day(1), 19, 7, 'R37'], [1008, day(8), 19, 8, 'R38'], [1009, day(1), 20, 9, 'R37'], [1010, day(8), 20, 11, 'R38'],
    [1011, day(1), 12, 13, 'R37'], [1012, day(8), 12, 14, 'R38'], [1013, day(1), 14, 15, 'R37'], [1014, day(8), 13, 15, 'R38'],
    [1015, day(1), 1, 2, 'R37'], [1016, day(1), 3, 4, 'R37'], [1017, day(1), 6, 8, 'R37'], [1018, day(1), 5, 11, 'R37'], [1019, day(8), 3, 5, 'R38'], [1020, day(8), 7, 9, 'R38']];
  const ctx = league(pts, 36, { sched });
  const f = fx(10, 18);
  const m = M.analyze(f, ctx);
  assert.equal(m.h.s, 3, m.h.why.join(' | '));
  assert.ok(m.a.s >= 8, m.a.why.join(' | '));
  f.mot = m;
  assert.ok(E.motVeto(f, 'w1'), 'hjemmesejr skal fravælges');
  assert.equal(E.motVeto(f, 'w2'), null, 'udesejr må gerne vælges');
  assert.equal(E.motVeto(f, 'o25'), null, 'målspil påvirkes ikke');
});

test('aldrig "sikret" ved lige point eller når andre kan nå op', () => {
  // Nr. 1 har 80, nr. 2 har 74 med 2 kampe tilbage: nr. 2 kan nå 80 → titlen er IKKE sikret.
  const L = [{ id: 1, pts: 80, left: 2 }, { id: 2, pts: 74, left: 2 }, { id: 3, pts: 60, left: 2 }];
  assert.equal(M.statusFor(L, 1, 80, 2, 1), 'åben');
  // Med 7 point ned er titlen sikret.
  L[1].pts = 73;
  assert.equal(M.statusFor(L, 1, 80, 2, 1), 'sikret');
  // Et hold der højst kan nå 66 er ude af kampen om nr. 1, når to hold har mere end 66.
  assert.equal(M.statusFor(L, 3, 60, 2, 1), 'umulig');
});

test('ligafase i UEFA uden zonebeskrivelser bruger de kontrollerede regler (top 8, top 24)', () => {
  const pts = Array.from({ length: 36 }, (_, i) => 18 - Math.floor(i / 2));
  const rows = pts.map((p, i) => ({ team: i + 1, tn: 'K' + (i + 1), p: i + 1, pts: p, pl: 6, c: 2, n: 36 }));
  const ctx = { stand: { 2: { rows } }, sched: { 2: [[999, day(30), 8, 9, 'League Stage - 7']] }, table: {}, results: [], players: {}, fixtures: [], now: NOW };
  const m = M.analyze({ id: 999, d: day(30), code: 2, lg: 'UEFA Champions League', cup: false, h: 8, a: 9, hn: 'K8', an: 'K9' }, ctx);
  const labs = m.h.sit.targets.map((t) => t.b);
  assert.deepEqual(labs, [1, 8, 16, 24]);
  assert.match(m.notes.join(' '), /UEFA-reglement/);
});

test('returkamp: stort forspring sænker motivationen, uafgjort samlet giver 10/10', () => {
  const base = { stand: {}, sched: {}, table: {}, players: {}, fixtures: [], now: NOW };
  const leg1 = (hg, ag) => [{ id: 1, d: day(-7), c: 500, h: 1, a: 2, hn: 'A', an: 'B', hg, ag }];
  const f = { id: 2, d: day(1), code: 500, lg: 'Pokal', cup: true, h: 2, a: 1, hn: 'B', an: 'A' };
  let m = M.analyze(f, { ...base, results: leg1(4, 0) });
  assert.equal(m.a.s, 4); assert.equal(m.h.s, 6);
  m = M.analyze(f, { ...base, results: leg1(1, 1) });
  assert.equal(m.h.s, 10); assert.equal(m.a.s, 10); assert.equal(m.imp, 'Afgørende');
});

test('mangler data: ingen score frem for et gæt', () => {
  const m = M.analyze(fx(1, 2), { stand: null, sched: null, table: {}, results: [], players: {}, fixtures: [], now: NOW });
  assert.equal(m.h.s, null);
  assert.equal(m.imp, null);
  assert.equal(m.intF, 1);
});
