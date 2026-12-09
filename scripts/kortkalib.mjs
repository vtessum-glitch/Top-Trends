// Walk-forward-kalibrering af kort- og frisparkmodellen i engine.js (dommeranalysen).
// For hver afsluttet kamp med statistik (i datoorden) forudsiges antal kort og frispark ud fra KUN tidligere kampe:
// ligasnit, holdenes seneste 10 kampe og dommerens seneste 30 kampe. Derefter vælges de parametre (kT, kR, r),
// der giver den højeste log-likelihood (negativ binomial). Resultatet skrives til kortkalib.json.
// De bedste parametre lægges også i data_af.json (kcal), som engine.js bruger (KCAL i engine.js er reserve).
// Brug: node scripts/kortkalib.mjs [mappe]   (kører i workflowet efter datahentningen)
import fs from 'node:fs';
import { createRequire } from 'node:module';
const E = createRequire(import.meta.url)('../engine.js');
const dir = process.argv[2] || '.';
const d = JSON.parse(fs.readFileSync(dir + '/data_af.json', 'utf8'));
const S = d.stats || {};
const rows = d.results.filter(m => E.kOk(S[m.id])).sort((a, b) => Date.parse(a.d) - Date.parse(b.d));

const lnNB = (x, mu, r) => { // log P(X=x) for negativ binomial
  let lg = 0; for (let i = 0; i < x; i++) lg += Math.log((i + r) / (i + 1));
  return lg + r * Math.log(r / (r + mu)) + x * Math.log(mu / (r + mu));
};
const KT = [1, 2, 4, 6, 10, 15, 25, 50, 1e9], KR = [1, 2, 4, 6, 10, 15, 25, 50, 1e9], RR = [4, 6, 8, 12, 20, 30, 50, 100, 1e4];

// Saml forudsigelsesinput for hver kamp (kun fortid)
const team = new Map(), ref = new Map(), lg = new Map();
const lgAvg = (c, all) => { const a = lg.get(c) || { nk: 0, kh: 0, ka: 0, nf: 0, fh: 0, fa: 0 };
  return { kh: (a.kh + 30 * all.kh) / (a.nk + 30), ka: (a.ka + 30 * all.ka) / (a.nk + 30), fh: (a.fh + 30 * all.fh) / (a.nf + 30), fa: (a.fa + 30 * all.fa) / (a.nf + 30) }; };
const allAvg = () => { const a = lg.get('all'); return a && a.nk >= 30 ? { kh: a.kh / a.nk, ka: a.ka / a.nk, fh: a.nf ? a.fh / a.nf : 11.5, fa: a.nf ? a.fa / a.nf : 11.8 } : null; };
const prof = (T) => { const L = (team.get(T) || []).slice(-10); const o = { nk: 0, own: 0, prov: 0, nf: 0, fo: 0, fd: 0 };
  for (const x of L) { o.nk++; o.own += x.own; o.prov += x.prov; if (x.fo != null) { o.nf++; o.fo += x.fo; o.fd += x.fd; } } return o; };
const cases = [];
for (const m of rows) {
  const s = S[m.id], all = allAvg(), hasF = !!(s.fo && s.fo[0] + s.fo[1] > 0);
  if (all) {
    const L = lgAvg(m.c, all), th = prof(m.h), ta = prof(m.a);
    const R = (m.ref && ref.get(m.ref) || []).slice(-30);
    const rk = { n: R.length, rs: R.reduce((a, x) => a + x.k, 0) }, RF = R.filter(x => x.f != null), rf = { n: RF.length, rs: RF.reduce((a, x) => a + x.f, 0) };
    if (th.nk >= 3 && th.nk >= 3 && ta.nk >= 3) cases.push({ L, th, ta, rk, rf, k: s.k, fo: hasF ? s.fo[0] + s.fo[1] : null, refN: R.length });
  }
  // opdatér tilstanden efter forudsigelsen
  for (const c of [m.c, 'all']) { const a = lg.get(c) || { nk: 0, kh: 0, ka: 0, nf: 0, fh: 0, fa: 0 }; a.nk++; a.kh += s.ks[0]; a.ka += s.ks[1]; if (hasF) { a.nf++; a.fh += s.fo[0]; a.fa += s.fo[1]; } lg.set(c, a); }
  const L = lgAvg(m.c, all || { kh: 2.1, ka: 2.3, fh: 11.5, fa: 11.8 });
  for (const [T, i] of [[m.h, 0], [m.a, 1]]) { if (!team.has(T)) team.set(T, []); team.get(T).push({ own: s.ks[i], prov: s.ks[1 - i], fo: hasF ? s.fo[i] : null, fd: hasF ? s.fo[1 - i] : null }); }
  if (m.ref) { if (!ref.has(m.ref)) ref.set(m.ref, []); ref.get(m.ref).push({ k: s.k / (L.kh + L.ka), f: hasF ? (s.fo[0] + s.fo[1]) / (L.fh + L.fa) : null }); }
}

function fit(kind) {
  const C = cases.filter(c => kind === 'k' ? true : c.fo != null && c.th.nf >= 3 && c.ta.nf >= 3);
  const y = c => kind === 'k' ? c.k : c.fo;
  const lam = (c, kT, kR) => kind === 'k'
    ? E.cardLambda({ h: c.L.kh, a: c.L.ka }, { n: c.th.nk, own: c.th.own, prov: c.th.prov }, { n: c.ta.nk, own: c.ta.own, prov: c.ta.prov }, c.rk.n ? c.rk : null, { kT, kR }, 1).mu
    : E.cardLambda({ h: c.L.fh, a: c.L.fa }, { n: c.th.nf, own: c.th.fo, prov: c.th.fd }, { n: c.ta.nf, own: c.ta.fo, prov: c.ta.fd }, c.rf.n ? c.rf : null, { kT, kR }, 1).mu;
  let best = null; const grid = [];
  for (const kT of KT) for (const kR of KR) { const mus = C.map(c => lam(c, kT, kR));
    for (const r of RR) { let ll = 0; C.forEach((c, i) => { ll += lnNB(y(c), Math.max(.05, mus[i]), r); });
      const g = { kT, kR, r, ll: ll / C.length }; grid.push(g); if (!best || g.ll > best.ll) best = g; } }
  const pick = (kT, kR) => grid.filter(g => g.kT === kT && g.kR === kR).sort((a, b) => b.ll - a.ll)[0];
  const base = pick(1e9, 1e9), noRef = pick(best.kT, 1e9);
  // kalibreringstabel for én linje med de bedste parametre
  const line = kind === 'k' ? 4.5 : 22.5, bins = [0, .2, .35, .5, .65, .8, 1.01].map((v, i, a) => i < a.length - 1 ? { lo: v, hi: a[i + 1], n: 0, p: 0, hit: 0 } : null).filter(Boolean);
  for (const c of C) { const p = E.nbOver(lam(c, best.kT, best.kR), best.r, line), b = bins.find(b => p >= b.lo && p < b.hi); b.n++; b.p += p; b.hit += y(c) > line ? 1 : 0; }
  const withRef = C.filter(c => (kind === 'k' ? c.rk.n : c.rf.n) >= 5);
  let gain = null;
  if (withRef.length >= 30) { let a = 0, b = 0; for (const c of withRef) { a += lnNB(y(c), lam(c, best.kT, best.kR), best.r); b += lnNB(y(c), lam(c, best.kT, 1e9), best.r); } gain = (a - b) / withRef.length; }
  const mean = C.reduce((a, c) => a + y(c), 0) / C.length, pred = C.reduce((a, c) => a + lam(c, best.kT, best.kR), 0) / C.length;
  return { n: C.length, nRef5: withRef.length, best: { kT: best.kT, kR: best.kR, r: best.r }, ll: +best.ll.toFixed(4), llLeagueOnly: +base.ll.toFixed(4), llNoRef: +noRef.ll.toFixed(4),
    refGainPerMatch: gain != null ? +gain.toFixed(4) : null, mean: +mean.toFixed(2), predMean: +pred.toFixed(2),
    calib: { line, bins: bins.filter(b => b.n).map(b => ({ fra: b.lo, til: b.hi, n: b.n, forventet: +(b.p / b.n).toFixed(3), faktisk: +(b.hit / b.n).toFixed(3) })) } };
}
const out = { generated: new Date().toISOString(), data: d.generated, kort: fit('k'), frispark: fit('f'),
  note: 'kT/kR: krympning mod ligasnittet (antal kunstige ligakampe). 1e9 = faktoren bruges ikke. r: spredning i negativ binomial. ll: gns. log-likelihood pr. kamp (højere er bedre).' };
fs.writeFileSync(dir + '/kortkalib.json', JSON.stringify(out, null, 1));
if (out.kort.n >= 300 && out.frispark.n >= 300) {
  d.kcal = { k: out.kort.best, fo: out.frispark.best, n: Math.min(out.kort.n, out.frispark.n), date: out.generated.slice(0, 10) };
  fs.writeFileSync(dir + '/data_af.json', JSON.stringify(d));
}
for (const k of ['kort', 'frispark']) { const o = out[k]; console.log(`${k}: ${o.n} kampe (${o.nRef5} med ≥5 dommerkampe) · bedst kT=${o.best.kT} kR=${o.best.kR} r=${o.best.r} · ll ${o.ll} (kun liga ${o.llLeagueOnly}, uden dommer ${o.llNoRef}, dommer-gevinst ${o.refGainPerMatch}) · snit ${o.mean} vs model ${o.predMean}`);
  console.log('  ' + o.calib.bins.map(b => `${Math.round(b.fra * 100)}-${Math.round(Math.min(1, b.til) * 100)}%: ${b.n} kampe, forventet ${b.forventet} faktisk ${b.faktisk}`).join(' | ')); }
