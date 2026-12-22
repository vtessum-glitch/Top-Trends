"""Uafhængig kontrol af markedssandsynligheder for 1X2 og over/under 2,5 mål.

Bruger udelukkende historiske før-kamp-odds og ordinære kampresultater fra
football-data.co.uk. Ingen modeltræning, lukkeodds, udvælgelse eller ændring af
produktionen. Alle metoder sammenlignes på præcis samme gyldige kampe.

Brug: python3 scripts/validate_markets.py <csv-mappe> [market_validation.json]
"""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

MARKETS = {
    "1x2": ("PSH", "PSD", "PSA"),
    "ou25": ("P>2.5", "P<2.5"),
}
METHODS = ("proportional", "shin", "power")


def probabilities(odds):
    """Samme input for alle metoder. Manglende/ugyldige odds afvises."""
    if len(odds) not in (2, 3) or any(not math.isfinite(o) or o <= 1 for o in odds):
        raise ValueError("Ugyldige odds")
    q = [1 / o for o in odds]
    total = sum(q)
    proportional = [x / total for x in q]
    # Shin som i deep.py, inkl. proportional fallback ved ingen positiv margin.
    if total <= 1:
        shin = proportional[:]
    else:
        def ps(z):
            return [(math.sqrt(z*z + 4*(1-z)*x*x/total)-z)/(2*(1-z)) for x in q]
        lo, hi = 0., .4
        for _ in range(60):
            mid = (lo+hi)/2
            if sum(ps(mid)) > 1:
                lo = mid
            else:
                hi = mid
        p = ps((lo+hi)/2)
        shin = [x/sum(p) for x in p]
    # Power: find eksponenten så summen er 1. Ingen fit på kampresultater.
    lo, hi = 0., 1.
    while sum(x**hi for x in q) > 1:
        hi *= 2
    for _ in range(60):
        mid = (lo+hi)/2
        if sum(x**mid for x in q) > 1:
            lo = mid
        else:
            hi = mid
    p = [x**((lo+hi)/2) for x in q]
    power = [x/sum(p) for x in p]
    return {"proportional": proportional, "shin": shin, "power": power}


def match_result(row):
    h, a = int(row["FTHG"]), int(row["FTAG"])
    if min(h, a) < 0:
        raise ValueError("Ugyldigt resultat")
    return {"1x2": 0 if h > a else 1 if h == a else 2,
            "ou25": 0 if h+a >= 3 else 1}


def scores(p, outcome):
    # Brier = sum af kvadrerede fejl pr. udfald. Samme konvention i begge markeder.
    return sum((v - (i == outcome))**2 for i, v in enumerate(p)), -math.log(max(p[outcome], 1e-15))


def metrics(rows):
    if not rows:
        return {"n": 0}
    out = {"n": len(rows), "modeller": {}}
    for method in METHODS:
        points = [scores(p[method], y) for p, y in rows]
        bins = defaultdict(lambda: [0, 0., 0])
        for p, y in rows:
            for i, v in enumerate(p[method]):
                b = min(9, int(v*10))
                bins[b][0] += 1
                bins[b][1] += v
                bins[b][2] += int(i == y)
        out["modeller"][method] = {
            "brier": round(sum(x[0] for x in points)/len(rows), 6),
            "logloss": round(sum(x[1] for x in points)/len(rows), 6),
            "intervaller": [
                {"fra": b/10, "til": (b+1)/10, "n_udfald": n,
                 "estimat": round(p/n, 6), "faktisk": round(y/n, 6)}
                for b, (n, p, y) in sorted(bins.items())
            ],
        }
    return out


def audit(folder):
    groups = defaultdict(list)
    excluded = Counter()
    seen = set()
    files = sorted(Path(folder).glob("*.csv"))
    for path in files:
        if "_" not in path.stem:
            excluded["ukendt_filnavn"] += 1
            continue
        season, league = path.stem.split("_", 1)
        with path.open(encoding="utf-8-sig", errors="replace", newline="") as fh:
            for row in csv.DictReader(fh):
                try:
                    raw = row["Date"]
                    date = datetime.strptime(raw, "%d/%m/%Y" if len(raw.split("/")[-1]) == 4 else "%d/%m/%y").date()
                    home, away = row["HomeTeam"].strip(), row["AwayTeam"].strip()
                    if not home or not away or home == away:
                        raise ValueError("Ugyldige hold")
                    y = match_result(row)
                except (KeyError, ValueError, TypeError, AttributeError):
                    excluded["ugyldig_kamp"] += 1
                    continue
                key = (league, date, home, away)
                if key in seen:
                    excluded["dublet"] += 1
                    continue
                seen.add(key)
                for market, fields in MARKETS.items():
                    try:
                        p = probabilities([float(row[k]) for k in fields])
                    except (KeyError, ValueError, TypeError):
                        excluded[market + "_mangler_gyldige_odds"] += 1
                        continue
                    groups[market, "samlet"].append((p, y[market]))
                    groups[market, season].append((p, y[market]))
    return {"kilde": "football-data.co.uk, Pinnacle før-kamp-odds",
            "metode": "Faste marginmetoder uden træning; ingen lukkeodds eller udvælgelse. Lavere score er bedre. Brier kan ikke sammenlignes direkte på tværs af markeder med forskelligt antal udfald.",
            "csv_filer": len(files), "unikke_gyldige_kampe": len(seen),
            "udeladt": dict(excluded),
            "markeder": {m: {"samlet": metrics(groups[m, "samlet"]),
                              "pr_saeson": {s: metrics(rows) for (mk, s), rows in sorted(groups.items()) if mk == m and s != "samlet"}}
                         for m in MARKETS}}


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    out = audit(sys.argv[1])
    if not all(out["markeder"][m]["samlet"]["n"] for m in MARKETS):
        raise SystemExit("Ikke tilstrækkelige gyldige data til begge kernemarkeder.")
    Path(sys.argv[2] if len(sys.argv) == 3 else "market_validation.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({m: v["samlet"]["n"] for m, v in out["markeder"].items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
