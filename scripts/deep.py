"""Dyb analyse til «Dagens 10».

Læser data_af.json og cands.json (fra scripts/cands.mjs) og beriger hvert kandidat-spil til en given dag med:
  * Elo-rating (bygget kronologisk på alle kampe i datasættet)
  * xG / xGA og mål for/imod de seneste 10 kampe
  * Dixon-Coles-sandsynlighed (Poisson med rettelse for lave scoringer) ud fra mål + xG og ligaens niveau
  * Bet365's implicitte sandsynlighed, markedets sandsynlighed uden margin (Pinnacle hvis muligt), bedste odds
    og oddsbevægelse siden første opslag
  * Samlet estimeret sandsynlighed med markedet som anker: est = marked + 0,3 × (model − marked), højst ±8 point
    (model = snit af streak-model og Dixon-Coles; uden Pinnacle-linje 0,4 × afstanden til Bet365 uden margin)
  * «sharp»: Bet365-odds × Pinnacles sandsynlighed − 1 (pris mod skarp linje)
  * Indsats (1/10 Kelly, maks. 2 units), markedskategori og no-bet-grunde (EV < +3 %, odds < 1,20,
    spiller < 70 min. i snit, lille stikprøve)

Brug: python3 scripts/deep.py YYYY-MM-DD [cands.json] [deep.json]
      python3 scripts/deep.py all cands.json deep_all.json   (alle kommende kampe + skriver good.json til siden)
Alle tal kommer fra datafilerne; intet opfindes. Mangler data, står feltet som null.
"""
import json
import math
import re
import sys
from collections import defaultdict

DAY = sys.argv[1]
CANDS = sys.argv[2] if len(sys.argv) > 2 else "cands.json"
OUT = sys.argv[3] if len(sys.argv) > 3 else "deep.json"
RHO = -0.08
MAXDEV = 0.08

d = json.load(open("data_af.json", encoding="utf-8"))
try:
    FIT = json.load(open("calibration.json", encoding="utf-8")).get("fit", {})
except (OSError, ValueError):
    FIT = {}
c = json.load(open(CANDS, encoding="utf-8"))
res = sorted(d["results"], key=lambda r: r["d"])
stats = d.get("stats", {})
odds = d.get("odds", {})
fx_by = {f["id"]: f for f in d["fixtures"]}
KORT = c.get("kort") or {}  # kortmodellen fra dommeranalysen (engine.js) for alle kampe


# ---------- Elo ----------
elo = defaultdict(lambda: 1500.0)
games = defaultdict(int)
for r in res:
    if r.get("hg") is None or r.get("ag") is None:
        continue
    h, a = r["h"], r["a"]
    exp = 1 / (1 + 10 ** ((elo[a] - elo[h] - 65) / 400))
    sc = 1 if r["hg"] > r["ag"] else 0.5 if r["hg"] == r["ag"] else 0
    gd = abs(r["hg"] - r["ag"])
    g = 1 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8
    k = 24 * g
    elo[h] += k * (sc - exp)
    elo[a] -= k * (sc - exp)
    games[h] += 1
    games[a] += 1


def last(team, before, n=10):
    out = [r for r in res if (r["h"] == team or r["a"] == team) and r["d"] < before and r.get("hg") is not None]
    return out[-n:][::-1]


def form(team, before):
    L = last(team, before)
    gf = ga = xf = xa = 0.0
    nx = 0
    for r in L:
        home = r["h"] == team
        gf += r["hg"] if home else r["ag"]
        ga += r["ag"] if home else r["hg"]
        s = stats.get(str(r["id"])) or {}
        xg = s.get("xg")
        if xg and xg[0] is not None and xg[1] is not None:
            xf += xg[0] if home else xg[1]
            xa += xg[1] if home else xg[0]
            nx += 1
    n = len(L)
    return {"n": n, "gf": gf / n if n else None, "ga": ga / n if n else None,
            "xg": xf / nx if nx else None, "xga": xa / nx if nx else None, "nx": nx}


def league_avg(code):
    hg = hp = ag = ap = 0
    for t in (d.get("table") or {}).values():
        if t.get("c") == code:
            hg += t.get("hgf") or 0
            hp += t.get("hp") or 0
            ag += t.get("agf") or 0
            ap += t.get("ap") or 0
    if hp >= 20 and ap >= 20:
        return hg / hp, ag / ap
    return 1.45, 1.15


def pois(k, l):
    return math.exp(-l) * l ** k / math.factorial(k)


def dc_matrix(lh, la):
    M = [[pois(x, lh) * pois(y, la) for y in range(11)] for x in range(11)]
    M[0][0] *= 1 - lh * la * RHO
    M[0][1] *= 1 + lh * RHO
    M[1][0] *= 1 + la * RHO
    M[1][1] *= 1 - RHO
    s = sum(map(sum, M))
    return [[v / s for v in row] for row in M]


def test(mk, x, y):
    m = re.match(r"^([ou])(\d)(\d)$", mk)
    if m:
        line = int(m.group(2)) + 0.5
        return x + y > line if m.group(1) == "o" else x + y < line
    return {"btts": x > 0 and y > 0, "bttsn": not (x > 0 and y > 0), "hs": x > 0, "as": y > 0,
            "h15": x >= 2, "a15": y >= 2, "w1": x > y, "w2": y > x, "1x": x >= y, "x2": y >= x,
            "hcs": y == 0, "acs": x == 0}.get(mk)


def dc_prob(mk, M):
    if test(mk, 0, 0) is None:
        return None
    return sum(M[x][y] for x in range(11) for y in range(11) if test(mk, x, y))



def pair_key(k):
    m = re.match(r"^(h|a)?(c|k)?([ou])(.+)$", k)
    if m and (m.group(2) or re.match(r"^\d\d$", m.group(4))):
        return (m.group(1) or "") + (m.group(2) or "") + ("u" if m.group(3) == "o" else "o") + m.group(4)
    return {"btts": "bttsn", "bttsn": "btts"}.get(k)


def shin(odds):
    """Sandsynligheder uden margin efter Shins metode (Shin 1993; Štrumbelj 2014: mere præcis end proportional).

    Proportional fjernelse lægger lige meget margin på alle udfald i forhold til prisen. I virkeligheden ligger
    marginen tungest på de lange odds (favorit/longshot-bias), så Shin giver favoritten lidt mere og
    outsideren lidt mindre. z = andelen af "insider"-penge, findes så sandsynlighederne summer til 1."""
    pi = [1 / o for o in odds]
    S = sum(pi)
    if S <= 1:  # ingen margin (eller fejl i data): proportional
        return [x / S for x in pi]

    def ps(z):
        return [(math.sqrt(z * z + 4 * (1 - z) * x * x / S) - z) / (2 * (1 - z)) for x in pi]

    lo, hi = 0.0, 0.4
    for _ in range(60):
        z = (lo + hi) / 2
        if sum(ps(z)) > 1:
            lo = z
        else:
            hi = z
    p = ps((lo + hi) / 2)
    t = sum(p)
    return [x / t for x in p]


def novig(mk, book):
    """Markedets sandsynlighed uden margin ud fra én bookmakers odds (Shins metode)."""
    if not book:
        return None
    if mk in ("w1", "w2", "1x", "x2") and all(book.get(k) for k in ("w1", "wx", "w2")):
        p = dict(zip(("w1", "wx", "w2"), shin([book[k] for k in ("w1", "wx", "w2")])))
        return {"w1": p["w1"], "w2": p["w2"], "1x": p["w1"] + p["wx"], "x2": p["wx"] + p["w2"]}[mk]
    pk = pair_key(mk)
    if pk and book.get(mk) and book.get(pk):
        return shin([book[mk], book[pk]])[0]
    return None


import datetime as _dt
import os as _os
# TT_NOW (ISO-tid) kan sætte "nu" i tests, som i scripts/selection.mjs
NOW_DT = (_dt.datetime.fromisoformat(_os.environ["TT_NOW"].replace("Z", "+00:00")) if _os.environ.get("TT_NOW")
          else _dt.datetime.now(_dt.timezone.utc))
NOW = NOW_DT.astimezone(_dt.timezone(_dt.timedelta(hours=1))).isoformat()


def started(d):
    """Er kampen startet? Sammenligner tidspunkter, ikke tekst (tekst gav en times fejl i sommertid, +02:00)."""
    return _dt.datetime.fromisoformat(d.replace("Z", "+00:00")) <= NOW_DT
out = []
for x in c.get("wide") or c["loose"]:
    if DAY != "all" and x["d"][:10] != DAY:
        continue
    if DAY == "all" and started(x["d"]):
        continue
    fx = fx_by.get(x["fid"]) or {}
    od = odds.get(str(x["fid"])) or {}
    mk = x["mk"]
    player = x.get("t") == "player"
    h, a = x.get("h") or fx.get("h"), x.get("a") or fx.get("a")
    fh, fa = form(h, x["d"]), form(a, x["d"])
    lh_avg, la_avg = league_avg(fx.get("code"))
    lg = (lh_avg + la_avg) / 2

    def strength(f, key_g, key_x):
        vals = [v for v in (f[key_g], f[key_x]) if v is not None]
        if not vals:
            return 1.0
        raw = (sum(vals) / len(vals)) / lg
        w = f["n"] / (f["n"] + 5)
        return w * raw + (1 - w)

    lam_h = lh_avg * strength(fh, "gf", "xg") * strength(fa, "ga", "xga")
    lam_a = la_avg * strength(fa, "gf", "xg") * strength(fh, "ga", "xga")
    M = dc_matrix(lam_h, lam_a)
    p_dc = None if player else dc_prob(mk, M)

    o = x.get("o")
    imp = 1 / o if o else None
    pin = od.get("pin") or {}
    p_mkt, mkt_src = None, None
    if not player:
        p_mkt = novig(mk, pin)
        mkt_src = "Pinnacle" if p_mkt is not None else None
        if p_mkt is None:
            p_mkt = novig(mk, od.get("m"))
            mkt_src = "Bet365 uden margin" if p_mkt is not None else None
    if p_mkt is None and imp:
        p_mkt, mkt_src = imp / (1.08 if player else 1.05), "Bet365 minus anslået margin"

    p_site = x["p"]
    # Markedet som udgangspunkt (anker): Pinnacle uden margin er den bedste enkeltprognose i fodbold.
    # Vores modeller må kun flytte estimatet en brøkdel af vejen væk fra markedet (MOVE), og højst MAXDEV.
    # Uden skarp linje (hjørne-/spillerspil) stoler vi mindre på markedet, men stadig mest på det.
    # Kalibrering fra walk-forward-testen (calibration.json): streaks og Dixon-Coles er for selvsikre
    cs = (lambda v: min(0.97, max(0.03, FIT["streak"]["a"] + FIT["streak"]["b"] * v))) if FIT.get("streak") else (lambda v: v)
    cd = (lambda v: min(0.97, max(0.03, FIT["dixon_coles"]["a"] + FIT["dixon_coles"]["b"] * v))) if FIT.get("dixon_coles") else (lambda v: v)
    # Fittet (a + b·p) er lavet på målmarkeder (calib.py: o15, o25, u35, btts), hvor skæringen a afspejler målmarkedernes
    # basisrater (fx o15 ≈ 80 %). På hjørne- og kortmarkeder trak det alle tal mod ca. 64 %. Der bruges kun hældningen b,
    # så streaken krympes mod markedets egen basisrate i ligaen (x["base"] fra engine.js).
    if re.match(r"^(k[ou]|c[ou]|[ha]c[ou])", mk) and FIT.get("streak") and x.get("base") is not None:
        b_ = FIT["streak"]["b"]
        p_site_c = min(0.97, max(0.03, x["base"] + b_ * (p_site - x["base"])))
    else:
        p_site_c = cs(p_site)
    p_dc_c = cd(p_dc) if p_dc is not None else None
    # Kortspil: kortmodellen fra dommeranalysen (ligasnit × holdenes kortprofil × dommerens faktor, kalibreret walk-forward)
    # er den anden model i stedet for Dixon-Coles, som kun handler om mål.
    p_card = x.get("pk") if re.match(r"^k[ou]", mk) else None
    mods = [v for v in (p_site_c, p_dc_c, p_card) if v is not None]
    p_mod = sum(mods) / len(mods)
    if p_mkt is None:
        p_est = p_mod * 0.8 + 0.5 * 0.2
    else:
        move = 0.30 if mkt_src == "Pinnacle" else 0.40
        dev = max(-MAXDEV, min(MAXDEV, move * (p_mod - p_mkt)))
        p_est = p_mkt + dev
    models = mods + ([p_mkt] if p_mkt is not None else [])
    spread = max(models) - min(models)
    # Pris mod skarp linje: Bet365-odds × Pinnacles sandsynlighed − 1 (> 0 = Bet365 betaler mere end fair)
    sharp = (o * p_mkt - 1) if (o and mkt_src == "Pinnacle") else None

    best = (od.get("best") or {}).get(mk)
    m0 = (od.get("m0") or {}).get(mk)
    ev = p_est * o - 1 if o else None
    ev_best = p_est * best[0] - 1 if best else None
    n_small = sum(1 for s in x.get("comps", []) if re.search(r": (\d+)/(\d+)", s) and int(re.search(r": (\d+)/(\d+)", s).group(2)) < 6)
    q = 100 * p_est * 0.5 + max(-10, min(20, (ev or 0) * 100)) + (8 if spread <= 0.10 else 4 if spread <= 0.15 else 0) \
        - 3 * n_small - 5 * len(x.get("against") or [])
    x.setdefault("hn", fx.get("hn")); x.setdefault("an", fx.get("an"))
    rows = []
    if player and x.get("pid"):
        rows = sorted(((int(f), r) for f, tm in (d.get("pmatch") or {}).items() for L in tm.values() for r in L if r["id"] == x["pid"]),
                      key=lambda t: -t[0])[:10]
        key = re.search(r"(fo1|fo2|card|sot|sh|g)$", mk).group(1)
        need = 2 if key in ("sh", "fo2") else 1
        val = lambda r: r["c"] if key == "card" else r.get("fc") if key.startswith("fo") else r[key]
        if key.startswith("fo"):
            rows = [t for t in rows if t[1].get("fc") is not None]
        hits = [val(r) >= need for _, r in rows]
        x["comps"] = [f"Seneste {len(rows)} kampe: {sum(hits)}/{len(rows)} ramte (" + ", ".join(f"{val(r)} på {r['min']} min." for _, r in rows) + ")",
                      f"Seneste 5: {sum(hits[:5])}/{min(5, len(rows))}"] if rows else []
    # Indsats: 1/10 Kelly i units (1 unit = 1 % af bankroll), højst 2 units; ingen indsats uden mindst +3 % EV
    # (forsigtig brøk, fordi modellens sandsynligheder endnu ikke er kalibreret mod mange afgjorte spil)
    stake = 0.0
    if o and o > 1 and ev is not None and ev >= 0:
        stake = round(min(2.0, max(0.25, 100 * 0.10 * (p_est * o - 1) / (o - 1))) * 4) / 4
    avg_min = None
    if player and x.get("pid"):
        mins = [r["min"] for _, r in rows[:5]] if rows else []
        avg_min = round(sum(mins) / len(mins)) if mins else None
    cat = ("pfoul" if re.search(r"fo[12]$", mk) else "psot" if mk.endswith("sot") else "psh" if mk.endswith("sh") else "pg" if mk.endswith("g") else "pcard") if player else \
        "ou" if re.match(r"^[ou]\d\d$", mk) else "btts" if mk.startswith("btts") else "dc" if mk in ("1x", "x2", "w1", "w2") else \
        "tg" if mk in ("hs", "as", "h15", "a15") else "corn" if re.match(r"^[ha]?c[ou]", mk) else "card" if re.match(r"^k[ou]", mk) else "andet"
    if player:
        n_small = 1 if len(rows) < 5 else 0
    else:
        # lille stikprøve: under 8 af holdets seneste kampe eller under 4 hjemme-/udekampe (indbyrdes og modeller tæller ikke)
        def small(s):
            m = re.search(r": (\d+)/(\d+)", s)
            if not m or s.startswith("Indbyrdes") or "model" in s.lower() or "Dommer" in s:
                return False
            n = int(m.group(2))
            return n < 8 if "seneste" in s.split(":")[0] else n < 4
        n_small = sum(1 for s in x.get("comps", []) if small(s))
    nobet = []
    if ev is None or ev < 0.03:
        nobet.append("EV under +3 %")
    if o and o < 1.20:
        nobet.append("odds under 1,20")
    if player and (avg_min is None or avg_min < 70):
        nobet.append("spiller under 70 min. i snit")
    if n_small:
        nobet.append("lille stikprøve")
    if sharp is not None and sharp < -0.03:
        nobet.append("Bet365 betaler under Pinnacles fair pris")
    # Dommeranalyse: kort- og frisparkspil kræver en udpeget dommer med mindst 8 kampe med kortdata
    if cat in ("card", "pcard", "pfoul"):
        if not x.get("ref"):
            nobet.append("dommer ikke udpeget")
        elif (x.get("refN") or 0) < 8:
            nobet.append("for få kampe for dommeren")
    # Datagrundlag: antal unikke kampe bag tallene (seneste-10 for hvert hold + indbyrdes; hjemme/ude er delmængder og tælles ikke igen)
    if player:
        n_data = len(rows)
    else:
        n_data = 0
        for s_ in x.get("comps", []):
            m_ = re.search(r": (\d+)/(\d+)", s_)
            if m_ and ("seneste" in s_.split(":")[0] or s_.startswith("Indbyrdes")):
                n_data += int(m_.group(2))
    # Usikkerhed på estimatet (procentpoint): afhænger af hvor godt markedet er kendt + hvor uenige modellerne er
    unc = {"Pinnacle": 0.02, "Bet365 uden margin": 0.03, "Bet365 minus anslået margin": 0.06}.get(mkt_src, 0.08) + 0.25 * spread
    strength = "Stærk" if (n_data >= 18 and spread <= 0.10 and mkt_src == "Pinnacle") else "God" if (n_data >= (5 if player else 14) and spread <= 0.15) else "Svag"
    out.append({**x, "stake": stake, "cat": cat, "avg_min": avg_min, "nobet": nobet, "n_data": n_data, "unc": round(unc, 3), "strength": strength,
                "elo": {"h": round(elo[h]), "a": round(elo[a]), "diff": round(elo[h] + 65 - elo[a]), "nh": games[h], "na": games[a]},
                "xg": {"h": fh, "a": fa}, "lam": [round(lam_h, 2), round(lam_a, 2)],
                "p_site": p_site, "p_dc": p_dc and round(p_dc, 3), "p_card": p_card, "kmu": x.get("kmu"),
                "p_mkt": p_mkt and round(p_mkt, 3), "mkt_src": mkt_src, "p_book": imp and round(imp, 3),
                "p_est": round(p_est, 3), "spread": round(spread, 3), "ev": ev is not None and round(ev, 3) or ev,
                "best": best, "ev_best": ev_best and round(ev_best, 3), "sharp": sharp and round(sharp, 3), "p_mod": round(p_mod, 3), "p_site_cal": round(p_site_c, 3), "o0": m0, "nbook": od.get("n"),
                "q": round(q, 1)})

# Value-scan: alle kommende kampe med Pinnacle-linje, også spil som ikke er blandt sidens kandidater.
# Value bygger kun på Pinnacle (se qual_val), så det kræver ikke vores egne kampdata.
if DAY == "all":
    seen = {(z["fid"], z["mk"]) for z in out}
    for fid_s, od in odds.items():
        fx = fx_by.get(int(fid_s)) if fid_s.isdigit() else None
        if not fx or not fx.get("d") or started(fx["d"]):
            continue
        pin, b365 = od.get("pin") or {}, od.get("m") or {}
        for mk, o in b365.items():
            if mk == "wx" or not isinstance(o, (int, float)) or o <= 1 or (fx["id"], mk) in seen:
                continue
            p_mkt = novig(mk, pin)
            if p_mkt is None:
                continue
            sharp = o * p_mkt - 1
            if sharp < 0.03 or p_mkt < 0.50:  # kan alligevel ikke blive value
                continue
            nb = ["odds under 1,20"] if o < 1.20 else []
            kt = KORT.get(str(fx["id"])) if re.match(r"^k[ou]", mk) else None
            if re.match(r"^k[ou]", mk):
                # Dommeranalysen: kortspil kun med udpeget dommer (≥ 8 kampe), og kortmodellen må ikke være klart uenig med Pinnacle
                if not fx.get("ref"):
                    nb.append("dommer ikke udpeget")
                elif not kt or kt.get("refN", 0) < 8:
                    nb.append("for få kampe for dommeren")
                if kt and kt["p"].get(mk) is not None and kt["p"][mk] < p_mkt - 0.10:
                    nb.append("kortmodellen (dommer + hold) er uenig")
            best = (od.get("best") or {}).get(mk)
            out.append({"fid": fx["id"], "d": fx["d"], "lg": fx.get("lg"), "m": f"{fx.get('hn')} – {fx.get('an')}", "mk": mk,
                        "lab": mk, "o": o, "p": p_mkt, "h": fx.get("h"), "a": fx.get("a"), "hn": fx.get("hn"), "an": fx.get("an"),
                        "scan": True, "nobet": nb, "stake": 0.0, "cat": "card" if kt is not None or re.match(r"^k[ou]", mk) else None,
                        "p_card": kt["p"].get(mk) if kt else None, "kmu": kt["mu"] if kt else None,
                        "n_data": None, "unc": 0.02, "strength": "Pinnacle", "p_mkt": round(p_mkt, 3), "mkt_src": "Pinnacle",
                        "p_book": round(1 / o, 3), "p_est": round(p_mkt, 3), "spread": 0.0, "ev": round(sharp, 3), "best": best,
                        "sharp": round(sharp, 3), "q": 0})

out.sort(key=lambda z: -z["q"])
if DAY == "all":
    # To adskilte strategier (docs/strategier.md):
    #  VALUE: Bet365-odds mindst 3 % over Pinnacles fair pris, Pinnacles sandsynlighed ≥ 50 %, kun med Pinnacle-linje (se qual_val).
    #  HIGH PROBABILITY: estimat ≥ 75 %, odds ≥ 1,20, estimat minus usikkerhed ≥ 70 %, datagrundlag mindst «God». EV vises, også når den er negativ.
    #  Fælles hårde regler: odds ≥ 1,20, nok kampe, spillere ≥ 70 min. Pinnacle-reglen gælder kun Value.
    #  Højst 10 pr. dag pr. kategori, ét bet pr. kamp pr. kategori. Ingen opfyldning.
    MAXDAY, VAL_EV, VAL_P, HP_P, HP_LOW = 10, 0.03, 0.50, 0.75, 0.70  # HP sænket fra 80 % til 75 % efter Viktors valg 5. dec.
    def dkey(z): return _dt.datetime.fromisoformat(z["d"].replace("Z", "+00:00")).astimezone(_dt.timezone(_dt.timedelta(hours=1))).date().isoformat()
    # VALUE bygger kun på Pinnacle (backtest 5. dec. 2026, docs/strategier.md): Pinnacle uden margin ramte præcist, mens
    # streak/Dixon-Coles flyttede estimatet den forkerte vej og gav −10 % ROI. Value = Bet365 betaler mindst 3 % over Pinnacles fair pris.
    # Spil uden Pinnacle-linje (fx spillerspil) kan ikke blive value, fordi der så ikke er noget bevist grundlag for en fordel.
    VAL_UNC = 0.02  # Pinnacles usikkerhed
    def val_p(z): return z["p_mkt"] if z["mkt_src"] == "Pinnacle" else None
    def val_ev(z): return z["sharp"]
    def qual_val(z):
        hard = [n for n in z["nobet"] if n not in ("EV under +3 %", "Bet365 betaler under Pinnacles fair pris")]
        p, ev = val_p(z), val_ev(z)
        if hard or p is None or ev is None or ev < VAL_EV or p < VAL_P:
            return None
        if (p - VAL_UNC / 2) * z["o"] - 1 < 0:  # EV skal holde, også når sandsynligheden sænkes med halvdelen af usikkerheden
            return None
        return min(ev, 0.15) * 100 + p * 25
    def qual_hp(z):
        if z.get("scan"):
            return None
        hard = [n for n in z["nobet"] if n not in ("EV under +3 %", "Bet365 betaler under Pinnacles fair pris")]
        if hard or not z["o"] or z["o"] < 1.20 or z["p_est"] < HP_P or z["p_est"] - z["unc"] < HP_LOW or z["strength"] == "Svag" or z["spread"] > 0.15:
            return None
        return z["p_est"] * 100 + (3 if z["o"] >= 1.30 else 0) + {"Stærk": 6, "God": 3}.get(z["strength"], 0) + max(-5, min(5, (z["ev"] or 0) * 50)) - z["spread"] * 30
    picked = {"value": {}, "hp": {}}
    for cat_, fn in (("value", qual_val), ("hp", qual_hp)):
        scored = sorted(((fn(z), z) for z in out), key=lambda t: -(t[0] if t[0] is not None else -1e9))
        for sc_, z in scored:
            if sc_ is None:
                break
            L = picked[cat_].setdefault(dkey(z), [])
            if len(L) < MAXDAY and not any(y["fid"] == z["fid"] for _, y in L):
                L.append((sc_, z))
    good = {}
    for cat_, days in picked.items():
        for L in days.values():
            for rank, (sc_, z) in enumerate(L, 1):
                k = f"{z['fid']}|{z['mk']}"
                if cat_ == "value":  # value-bets vises med Pinnacles sandsynlighed og EV mod Pinnacle
                    o_, p_, ev_ = z["o"], val_p(z), val_ev(z)
                    z = {**z, "p_est": p_, "ev": ev_, "unc": VAL_UNC,
                         "stake": round(min(2.0, max(0.25, 100 * 0.10 * ev_ / (o_ - 1))) * 4) / 4}
                e = good.setdefault(k, {"est": z["p_est"], "ev": z["ev"], "pm": z["p_mkt"], "pms": z["mkt_src"], "pb": z["p_book"],
                                         "stake": z["stake"] if (z["ev"] or 0) >= 0 else 0, "sharp": z["sharp"], "strong": (z["ev"] or 0) >= 0.03,
                                         "spread": z["spread"], "unc": z["unc"], "n": z["n_data"], "str": z["strength"], "best": z["best"], "cats": [], "q": 0})
                e["cats"].append(cat_)
                e["q" + ("v" if cat_ == "value" else "h")] = round(sc_, 1)
                e["r" + ("v" if cat_ == "value" else "h")] = rank
                e["q"] = max(e["q"], round(sc_, 1))
    perday = {cat_: {d_: len(L) for d_, L in days.items()} for cat_, days in picked.items()}
    json.dump({"generated": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
               "rules": {"value": "Bet365 betaler mindst 3 % over Pinnacles fair pris, Pinnacles sandsynlighed ≥ 50 %, kun spil med Pinnacle-linje", "hp": "Estimat ≥ 75 %, odds ≥ 1,20 (helst 1,30+), estimat minus usikkerhed ≥ 70 %, datagrundlag mindst God, modeller højst 15 point uenige", "fælles": "odds ≥ 1,20, nok kampe, spillere ≥ 70 min, højst 10 pr. dag pr. kategori, ét pr. kamp"},
               "perday": {k: len(v) for k, v in perday.items()},
               "bets": good}, open("good.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"good.json: {len(good)} bets ud af {len(out)} kandidater · pr. dag {perday}")
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(out)} kandidater for {DAY}; Pinnacle-linjer: {sum(1 for z in out if z['mkt_src'] == 'Pinnacle')}")
# Oversigt i loggen. Spil fra Pinnacle-scannet har ingen site-/Dixon-Coles-tal (før: KeyError 'p_site', så hver kørsel blev rød).
for z in out[:30]:
    ps = z.get("p_site")
    print(f"{z['q']:5.1f} {z['d'][11:16]} {z['m'][:34]:34} {str(z['lab'])[:38]:38} o {z['o']} est {z['p_est']:.2f} "
          f"(site {'–' if ps is None else f'{ps:.2f}'} dc {z.get('p_dc')} mkt {z.get('p_mkt')} {z.get('mkt_src')}) EV {z.get('ev')} best {z.get('best')}"
          + (" [Pinnacle-scan]" if z.get("scan") else ""))
