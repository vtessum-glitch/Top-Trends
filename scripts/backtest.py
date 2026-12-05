"""Backtest af de to strategier (Value bets og High probability) på historiske odds og resultater.

Datakilde: football-data.co.uk-CSV'er (én fil pr. liga og sæson, navngivet <sæson>_<liga>.csv, fx 2425_E0.csv).
De har Bet365- og Pinnacle-odds før kampen (B365H/PSH, B365>2.5/P>2.5) og ved lukning (B365CH/PSCH ...).

Reglerne er de samme som i scripts/deep.py (docs/strategier.md), så langt data rækker:
  * markeder: hjemmesejr (w1), udesejr (w2), over 2,5 (o25), under 2,5 (u25) – de eneste med både Bet365 og Pinnacle
  * markedets sandsynlighed = Pinnacle uden margin
  * streak = andel af holdenes seneste 10 kampe, hvor markedet ramte (for w1: hjemmeholdets sejre og udeholdets nederlag)
  * Dixon-Coles på mål for/imod i seneste 10 (xG findes ikke i CSV'erne, så kun mål), krympet mod ligasnittet
  * begge kalibreres med fit fra calibration.json; est = marked + 0,3 × (model − marked), højst ±8 point
  * usikkerhed = 0,02 + 0,25 × spread; datastyrke «Svag» hvis spread > 15 point
  * Value bruger kun Pinnacle (Bet365 ≥ 3 % over fair pris); den gamle modelbaserede regel testes også til sammenligning
  * kun kampe, hvor begge hold har mindst 8 tidligere kampe i ligaen (siden kræver det samme: «lille stikprøve»)
Alle beregninger bruger KUN kampe spillet før kampen (ingen datalækage). Indsats: 1 unit pr. spil til Bet365-odds før kampen.

Brug: python3 scripts/backtest.py <mappe-med-csv> [backtest.json]
      python3 scripts/backtest.py --hent <mappe>   (henter sæson 2019/20–2025/26 fra football-data.co.uk til mappen)
"""
import csv
import glob
import json
import math
import os
import sys
from collections import defaultdict

RHO = -0.08
MAXDEV, MOVE = 0.08, 0.30
MIN_PRIOR = 8
MAXDAY = 10
FIT = json.load(open(os.path.join(os.path.dirname(__file__), "..", "calibration.json"), encoding="utf-8"))["fit"]
LEAGUES = {"E0": "England: Premier League", "E1": "England: Championship", "E2": "England: League One",
           "SP1": "Spanien: La Liga", "SP2": "Spanien: Segunda", "I1": "Italien: Serie A", "I2": "Italien: Serie B",
           "D1": "Tyskland: Bundesliga", "D2": "Tyskland: 2. Bundesliga", "F1": "Frankrig: Ligue 1", "F2": "Frankrig: Ligue 2",
           "N1": "Holland: Eredivisie", "P1": "Portugal: Primeira Liga", "B1": "Belgien: Pro League", "T1": "Tyrkiet: Süper Lig",
           "SC0": "Skotland: Premiership"}
NAMES = {"w1": "Hjemmesejr", "w2": "Udesejr", "o25": "Over 2,5 mål", "u25": "Under 2,5 mål"}
HIT = {"w1": lambda h, a: h > a, "w2": lambda h, a: a > h, "o25": lambda h, a: h + a >= 3, "u25": lambda h, a: h + a <= 2}


def num(row, *keys):
    for k in keys:
        v = row.get(k)
        try:
            v = float(v)
            if v > 1:
                return v
        except (TypeError, ValueError):
            pass
    return None


def date_of(s):
    d, m, y = s.split("/")
    y = int(y)
    y = y + 2000 if y < 100 else y
    return f"{y:04d}-{int(m):02d}-{int(d):02d}"


def pois(k, l):
    return math.exp(-l) * l ** k / math.factorial(k)


def dc(lh, la):
    M = [[pois(x, lh) * pois(y, la) for y in range(11)] for x in range(11)]
    M[0][0] *= 1 - lh * la * RHO
    M[0][1] *= 1 + lh * RHO
    M[1][0] *= 1 + la * RHO
    M[1][1] *= 1 - RHO
    s = sum(map(sum, M))
    return [[v / s for v in row] for row in M]


def cal(model, v):
    f = FIT[model]
    return min(0.97, max(0.03, f["a"] + f["b"] * v))


def load(folder):
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.csv"))):
        season, lg = os.path.basename(path)[:-4].split("_", 1)
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            for r in csv.DictReader(fh):
                try:
                    hg, ag = int(r["FTHG"]), int(r["FTAG"])
                    d = date_of(r["Date"])
                except (KeyError, ValueError, AttributeError):
                    continue
                rows.append({"lg": lg, "season": season, "d": d, "h": r["HomeTeam"], "a": r["AwayTeam"], "hg": hg, "ag": ag,
                             "b": {"w1": num(r, "B365H"), "wx": num(r, "B365D"), "w2": num(r, "B365A"),
                                   "o25": num(r, "B365>2.5"), "u25": num(r, "B365<2.5")},
                             "p": {"w1": num(r, "PSH"), "wx": num(r, "PSD"), "w2": num(r, "PSA"),
                                   "o25": num(r, "P>2.5"), "u25": num(r, "P<2.5")},
                             "bc": {"w1": num(r, "B365CH"), "w2": num(r, "B365CA"), "o25": num(r, "B365C>2.5"), "u25": num(r, "B365C<2.5")},
                             "pc": {"w1": num(r, "PSCH"), "wx": num(r, "PSCD"), "w2": num(r, "PSCA"),
                                    "o25": num(r, "PC>2.5"), "u25": num(r, "PC<2.5")}})
    return rows


def novig(book, mk):
    if mk in ("w1", "w2"):
        if not all(book.get(k) for k in ("w1", "wx", "w2")):
            return None
        s = sum(1 / book[k] for k in ("w1", "wx", "w2"))
        return (1 / book[mk]) / s
    other = "u25" if mk == "o25" else "o25"
    if not (book.get(mk) and book.get(other)):
        return None
    a, b = 1 / book[mk], 1 / book[other]
    return a / (a + b)


def candidates(rows):
    """Byg alle mulige bets kronologisk pr. liga – kun med kampe spillet før kampdagen."""
    out = []
    by_lg = defaultdict(list)
    for r in rows:
        by_lg[r["lg"]].append(r)
    for lg, L in by_lg.items():
        L.sort(key=lambda r: r["d"])
        hist = defaultdict(list)  # hold -> [(gf, ga, hg, ag, home)]
        recent = []  # (hg, ag) for ligasnit
        i = 0
        while i < len(L):
            day = L[i]["d"]
            j = i
            while j < len(L) and L[j]["d"] == day:
                j += 1
            today = L[i:j]
            for r in today:
                H, A = hist[r["h"]][-10:], hist[r["a"]][-10:]
                if len(H) < MIN_PRIOR or len(A) < MIN_PRIOR or len(recent) < 100:
                    continue
                R = recent[-380:]
                lh_avg = sum(x[0] for x in R) / len(R)
                la_avg = sum(x[1] for x in R) / len(R)
                lg_avg = (lh_avg + la_avg) / 2

                def strength(T, k):
                    raw = (sum(x[k] for x in T) / len(T)) / lg_avg
                    w = len(T) / (len(T) + 5)
                    return w * raw + (1 - w)
                lam_h = lh_avg * strength(H, 0) * strength(A, 1)
                lam_a = la_avg * strength(A, 0) * strength(H, 1)
                M = dc(lam_h, lam_a)
                p_dc = {
                    "w1": sum(M[x][y] for x in range(11) for y in range(11) if x > y),
                    "w2": sum(M[x][y] for x in range(11) for y in range(11) if y > x),
                    "o25": sum(M[x][y] for x in range(11) for y in range(11) if x + y >= 3),
                }
                p_dc["u25"] = 1 - p_dc["o25"]
                share = lambda T, f: sum(1 for x in T if f(x)) / len(T)
                p_st = {
                    "w1": (share(H, lambda x: x[0] > x[1]) + share(A, lambda x: x[0] < x[1])) / 2,
                    "w2": (share(A, lambda x: x[0] > x[1]) + share(H, lambda x: x[0] < x[1])) / 2,
                    "o25": (share(H, lambda x: x[2] + x[3] >= 3) + share(A, lambda x: x[2] + x[3] >= 3)) / 2,
                    "u25": (share(H, lambda x: x[2] + x[3] <= 2) + share(A, lambda x: x[2] + x[3] <= 2)) / 2,
                }
                for mk in ("w1", "w2", "o25", "u25"):
                    o = r["b"].get(mk)
                    p_mkt = novig(r["p"], mk)
                    if not o or p_mkt is None:
                        continue
                    ps, pd_ = cal("streak", min(0.97, max(0.03, p_st[mk]))), cal("dixon_coles", p_dc[mk])
                    p_mod = (ps + pd_) / 2
                    est = p_mkt + max(-MAXDEV, min(MAXDEV, MOVE * (p_mod - p_mkt)))
                    spread = max(ps, pd_, p_mkt) - min(ps, pd_, p_mkt)
                    pc_fair = novig(r["pc"], mk)
                    out.append({"lg": lg, "season": r["season"], "d": day, "m": f"{r['h']} – {r['a']}", "mk": mk, "o": o,
                                "oc": r["bc"].get(mk), "p_mkt": p_mkt, "p_close": pc_fair, "est": est, "spread": spread,
                                "unc": 0.02 + 0.25 * spread, "ev": est * o - 1, "sharp": o * p_mkt - 1,
                                "win": HIT[mk](r["hg"], r["ag"]), "score": f"{r['hg']}-{r['ag']}"})
            for r in today:
                hist[r["h"]].append((r["hg"], r["ag"], r["hg"], r["ag"]))
                hist[r["a"]].append((r["ag"], r["hg"], r["hg"], r["ag"]))
                recent.append((r["hg"], r["ag"]))
            i = j
    return out


def qual_val(z, ev_min=0.03):
    """Value som i deep.py fra 5. dec. 2026: kun Pinnacle – Bet365 skal betale mindst ev_min over Pinnacles fair pris."""
    p, ev = z["p_mkt"], z["sharp"]
    if z["o"] < 1.20 or ev < ev_min or p < 0.50 or (p - 0.01) * z["o"] - 1 < 0:
        return None
    return min(ev, 0.15) * 100 + p * 25


def qual_val_old(z, ev_min=0.03):
    """Den gamle value-regel (før 5. dec. 2026): modeljusteret estimat."""
    if z["o"] < 1.20 or z["ev"] < ev_min or z["est"] < 0.50 or z["spread"] > 0.15 or z["sharp"] < -0.03:
        return None
    if (z["est"] - z["unc"] / 2) * z["o"] - 1 < 0:
        return None
    strong = 8 if z["spread"] <= 0.10 else 4
    return min(z["ev"], 0.15) * 100 + z["est"] * 25 + strong - z["spread"] * 30


def qual_hp(z, p_min=0.75):
    if z["o"] < 1.20 or z["est"] < p_min or z["est"] - z["unc"] < p_min - 0.05 or z["spread"] > 0.15:
        return None
    strong = 6 if z["spread"] <= 0.10 else 3
    return z["est"] * 100 + (3 if z["o"] >= 1.30 else 0) + strong + max(-5, min(5, z["ev"] * 50)) - z["spread"] * 30


def pick(cands, fn):
    scored = sorted(((fn(z), z) for z in cands), key=lambda t: -(t[0] if t[0] is not None else -1e9))
    per_day = defaultdict(list)
    for sc, z in scored:
        if sc is None:
            break
        L = per_day[z["d"]]
        if len(L) < MAXDAY and not any(y["m"] == z["m"] for y in L):
            L.append(z)
    return [z for L in per_day.values() for z in L]


def summary(bets):
    n = len(bets)
    if not n:
        return {"bets": 0}
    profit = [(z["o"] - 1) if z["win"] else -1.0 for z in bets]
    units = sum(profit)
    mean = units / n
    sd = math.sqrt(sum((p - mean) ** 2 for p in profit) / max(1, n - 1))
    clv = [z["o"] * z["p_close"] - 1 for z in bets if z["p_close"]]
    return {"bets": n, "vundet": sum(z["win"] for z in bets), "hitrate": round(sum(z["win"] for z in bets) / n, 3),
            "forventet_hitrate": round(sum(z["est"] for z in bets) / n, 3), "snitodds": round(sum(z["o"] for z in bets) / n, 2),
            "units": round(units, 1), "roi": round(mean, 4), "roi_95": [round(mean - 1.96 * sd / math.sqrt(n), 4), round(mean + 1.96 * sd / math.sqrt(n), 4)],
            "clv": round(sum(clv) / len(clv), 4) if clv else None}


def download(folder):
    import urllib.request
    os.makedirs(folder, exist_ok=True)
    for season in ("1920", "2021", "2122", "2223", "2324", "2425", "2526"):
        for lg in LEAGUES:
            dst = os.path.join(folder, f"{season}_{lg}.csv")
            try:
                urllib.request.urlretrieve(f"https://www.football-data.co.uk/mmz4281/{season}/{lg}.csv", dst)
            except OSError as e:
                print("mangler", season, lg, e)


def main():
    if sys.argv[1] == "--hent":
        download(sys.argv[2])
        return
    folder = sys.argv[1]
    outp = sys.argv[2] if len(sys.argv) > 2 else "backtest.json"
    rows = load(folder)
    cands = candidates(rows)
    res = {"kilde": "football-data.co.uk (Bet365- og Pinnacle-odds før kampen og ved lukning)", "kampe": len(rows),
           "mulige_bets": len(cands), "periode": [min(r["d"] for r in rows), max(r["d"] for r in rows)],
           "ligaer": sorted({LEAGUES.get(r["lg"], r["lg"]) for r in rows}), "strategier": {}}
    tests = {"value": (lambda z: qual_val(z), "Value bets (Bet365 ≥ 3 % over Pinnacle)"),
             "value_gammel": (lambda z: qual_val_old(z), "Value bets, gammel regel (model-EV ≥ +3 %)"),
             "hp": (lambda z: qual_hp(z), "High probability (≥ 75 %)")}
    for key, (fn, name) in tests.items():
        bets = pick(cands, fn)
        s = {"navn": name, "samlet": summary(bets), "pr_marked": {}, "pr_saeson": {}, "pr_liga": {}}
        for mk in NAMES:
            s["pr_marked"][NAMES[mk]] = summary([z for z in bets if z["mk"] == mk])
        for se in sorted({z["season"] for z in bets}):
            s["pr_saeson"][f"20{se[:2]}/{se[2:]}"] = summary([z for z in bets if z["season"] == se])
        for lg in sorted({z["lg"] for z in bets}):
            s["pr_liga"][LEAGUES.get(lg, lg)] = summary([z for z in bets if z["lg"] == lg])
        res["strategier"][key] = s
    # Grænser: hvad sker der, hvis grænsen flyttes?
    res["value_graenser"] = {f"Bet365 ≥ {int(e * 100)} % over Pinnacle": summary(pick(cands, lambda z, e=e: qual_val(z, e))) for e in (0.0, 0.02, 0.03, 0.05)}
    res["value_gammel_graenser"] = {f"EV ≥ {int(e * 100)} %": summary(pick(cands, lambda z, e=e: qual_val_old(z, e))) for e in (0.0, 0.03, 0.05, 0.08, 0.10)}
    res["hp_graenser"] = {f"≥ {int(p * 100)} %": summary(pick(cands, lambda z, p=p: qual_hp(z, p))) for p in (0.65, 0.70, 0.75, 0.80)}
    # Reference: hvad giver modellen ekstra? Samme regel, men estimatet er bare Pinnacle uden margin (ingen model)
    base = [dict(z, est=z["p_mkt"], ev=z["p_mkt"] * z["o"] - 1, spread=0.0, unc=0.02) for z in cands]
    res["kun_marked"] = {"hp": summary(pick(base, lambda z: qual_hp(z)))}
    res["alle_mulige"] = {NAMES[mk]: summary([z for z in cands if z["mk"] == mk]) for mk in NAMES}
    json.dump(res, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(rows)} kampe, {len(cands)} mulige bets, {res['periode']}")
    for key, s in res["strategier"].items():
        print(s["navn"], s["samlet"])
        for k in ("pr_marked", "pr_saeson"):
            for n, v in s[k].items():
                print("   ", n, v)
    print("Value-grænser:")
    for n, v in res["value_graenser"].items():
        print("   ", n, v)
    print("HP-grænser:")
    for n, v in res["hp_graenser"].items():
        print("   ", n, v)
    print("Kun marked:", res["kun_marked"])
    print("Alle mulige:", res["alle_mulige"])


if __name__ == "__main__":
    main()
