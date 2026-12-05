"""Walk-forward kalibreringstest af sidens målmodeller – uden datalækage.

For hver afsluttet kamp i data_af.json (kronologisk) bygges forudsigelsen KUN af kampe spillet før kampstart:
  * streak: andel af holdenes seneste 10 kampe, hvor markedet ramte (snit af hjemme- og udehold)
  * dixon_coles: Dixon-Coles på mål for/imod i seneste 10 (krympet mod snittet af tidligere kampe)
  * blanding: 50/50 af de to
  * basisrate: andelen i alle tidligere kampe (den «dumme» reference)
Måles med Brier-score og log-loss, og i sandsynlighedsintervaller (lovet vs. faktisk).
Odds-historik findes ikke endnu, så denne test måler kun, om sandsynlighederne er retvisende – ikke ROI.
Skriver calibration.json.
"""
import json
import math
from collections import defaultdict

RHO = -0.08
MIN_PRIOR = 6
MARKETS = {"o15": lambda h, a: h + a >= 2, "o25": lambda h, a: h + a >= 3, "u35": lambda h, a: h + a <= 3,
           "btts": lambda h, a: h > 0 and a > 0}
NAMES = {"o15": "Over 1,5 mål", "o25": "Over 2,5 mål", "u35": "Under 3,5 mål", "btts": "Begge hold scorer"}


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


def main():
    d = json.load(open("data_af.json", encoding="utf-8"))
    res = sorted((r for r in d["results"] if r.get("hg") is not None and r.get("ag") is not None), key=lambda r: r["d"])
    hist = defaultdict(list)  # hold -> [(gf, ga, hg, ag)] i kronologisk rækkefølge
    tot = {"n": 0, "g": 0}
    base = {m: 0 for m in MARKETS}
    rows = []
    for r in res:
        H, A = hist[r["h"]][-10:], hist[r["a"]][-10:]
        if len(H) >= MIN_PRIOR and len(A) >= MIN_PRIOR and tot["n"] >= 100:
            avg = tot["g"] / tot["n"] / 2  # mål pr. hold pr. kamp i tidligere kampe
            def rate(L, i):
                return sum(x[i] for x in L) / len(L)
            def shrink(v, n):
                w = n / (n + 5)
                return w * v + (1 - w) * avg
            att_h, def_h = shrink(rate(H, 0), len(H)) / avg, shrink(rate(H, 1), len(H)) / avg
            att_a, def_a = shrink(rate(A, 0), len(A)) / avg, shrink(rate(A, 1), len(A)) / avg
            lh, la = avg * 1.12 * att_h * def_a, avg * 0.88 * att_a * def_h
            M = dc(lh, la)
            y = {m: f(r["hg"], r["ag"]) for m, f in MARKETS.items()}
            for m, f in MARKETS.items():
                p_dc = sum(M[i][j] for i in range(11) for j in range(11) if f(i, j))
                p_st = (sum(1 for x in H if f(x[2], x[3])) / len(H) + sum(1 for x in A if f(x[2], x[3])) / len(A)) / 2
                p_st = min(0.97, max(0.03, p_st))
                rows.append({"m": m, "y": y[m], "dixon_coles": p_dc, "streak": p_st, "blanding": (p_dc + p_st) / 2,
                             "basisrate": base[m] / tot["n"]})
        # opdater historik efter kampen (så kampen aldrig bruges til sin egen forudsigelse)
        hist[r["h"]].append((r["hg"], r["ag"], r["hg"], r["ag"]))
        hist[r["a"]].append((r["ag"], r["hg"], r["hg"], r["ag"]))
        tot["n"] += 1
        tot["g"] += r["hg"] + r["ag"]
        for m, f in MARKETS.items():
            base[m] += f(r["hg"], r["ag"])

    out = {"kampe": len({id(x) for x in rows}) // len(MARKETS) if rows else 0, "metode": __doc__.strip().split("\n")[0], "markeder": {}}
    models = ["streak", "dixon_coles", "blanding", "basisrate"]
    for m in MARKETS:
        R = [x for x in rows if x["m"] == m]
        if not R:
            continue
        res_m = {"navn": NAMES[m], "n": len(R), "faktisk": round(sum(x["y"] for x in R) / len(R), 3), "modeller": {}}
        for k in models:
            br = sum((x[k] - x["y"]) ** 2 for x in R) / len(R)
            ll = -sum(math.log(max(1e-6, x[k] if x["y"] else 1 - x[k])) for x in R) / len(R)
            buckets = []
            for lo in (0.0, 0.5, 0.6, 0.7, 0.8):
                hi = {0.0: 0.5, 0.5: 0.6, 0.6: 0.7, 0.7: 0.8, 0.8: 1.01}[lo]
                B = [x for x in R if lo <= x[k] < hi]
                if len(B) >= 15:
                    buckets.append({"fra": lo, "til": min(hi, 1.0), "n": len(B), "lovet": round(sum(x[k] for x in B) / len(B), 3),
                                    "faktisk": round(sum(x["y"] for x in B) / len(B), 3)})
            res_m["modeller"][k] = {"brier": round(br, 4), "logloss": round(ll, 4), "intervaller": buckets}
        best = min(res_m["modeller"], key=lambda k: res_m["modeller"][k]["brier"])
        res_m["bedst"] = best
        out["markeder"][m] = res_m
    out["kampe"] = len(rows) // len(MARKETS)
    # Samlet lineær kalibrering (faktisk ≈ a + b × lovet) pr. model, vægtet efter antal – bruges af deep.py
    out["fit"] = {}
    for k in ("streak", "dixon_coles"):
        pts = [(b["lovet"], b["faktisk"], b["n"]) for v in out["markeder"].values() for b in v["modeller"][k]["intervaller"]]
        W = sum(n for _, _, n in pts)
        mx, my = sum(x * n for x, _, n in pts) / W, sum(y * n for _, y, n in pts) / W
        sxx = sum(n * (x - mx) ** 2 for x, _, n in pts)
        b = sum(n * (x - mx) * (y - my) for x, y, n in pts) / sxx if sxx else 1.0
        b = max(0.0, min(1.0, b))
        out["fit"][k] = {"a": round(my - b * mx, 4), "b": round(b, 4)}
    json.dump(out, open("calibration.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for m, v in out["markeder"].items():
        print(v["navn"], v["n"], "faktisk", v["faktisk"], {k: (x["brier"], x["logloss"]) for k, x in v["modeller"].items()}, "bedst:", v["bedst"])


if __name__ == "__main__":
    main()
