"""Betting-tracker for Top Trends.

Læser history.json (alle anbefalede og egne spil, afgjort af scripts/history.py) og skriver:
  * tracker.csv      – den faste tracker med ét bet pr. række (åbnes i Excel). Overskrives hver gang
                       ud fra history.json, så intet slettes og ingen odds ændres.
  * performance.json – samlet performance pr. tilstand, spiltype og marked.
Med --day YYYY-MM-DD skrives også en kort dagsrapport (dansk tid) til stdout.

Ingen bets slettes, tabte bets tæller altid med, og afventende bets tæller hverken som vundet eller tabt.
"""
import csv
import datetime as dt
import json
import re
import sys
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Copenhagen")
MODES = {"value": "Value bets", "hp": "High probability", "best": "Bedste spil pr. dag (før opdeling)", "d10": "Dagens 10", "mine": "Mine spil", "std": "Standard", "strict": "Skrappest", "d10x": "Fravalgte (benchmark)"}
CAT = {"ou": "Over/under mål", "btts": "Begge hold scorer", "dc": "Dobbeltchance/1X2", "tg": "Holdmål", "corn": "Hjørnespark",
       "card": "Kort", "psh": "Spiller: skud", "psot": "Spiller: skud på mål", "pg": "Spiller: mål", "pcard": "Spiller: kort",
       "ah": "Asian Handicap", "ht": "Første halvleg", "andet": "Andet"}


def cat(e):
    if e.get("cat"):
        return e["cat"]
    mk = e.get("mk") or ""
    if e.get("t") == "player":
        return "psot" if mk.endswith("sot") else "psh" if mk.endswith("sh") else "pg" if mk.endswith("g") else "pcard"
    if re.match(r"^[ou]\d\d$", mk):
        return "ou"
    if mk.startswith("btts"):
        return "btts"
    if mk in ("1x", "x2", "w1", "w2"):
        return "dc"
    if mk in ("hs", "as", "h15", "a15"):
        return "tg"
    if re.match(r"^[ha]?c[ou]", mk):
        return "corn"
    if re.match(r"^k[ou]", mk):
        return "card"
    return "andet"


def local_day(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ).date().isoformat()


def net(e, stake=1.0):
    if e["status"] == "won" and e.get("o"):
        return stake * (e["o"] - 1)
    if e["status"] == "lost":
        return -stake
    return 0.0


def stats(L):
    done = [e for e in L if e["status"] in ("won", "lost") and e.get("o")]
    n, w = len(done), sum(1 for e in done if e["status"] == "won")
    units = sum(net(e) for e in done)
    return {"bets": len(L), "afgjort": n, "vundet": w, "tabt": n - w,
            "annulleret": sum(1 for e in L if e["status"] == "void"), "afventer": sum(1 for e in L if e["status"] == "open"),
            "hitrate": round(w / n, 3) if n else None, "units": round(units, 2), "roi": round(units / n, 3) if n else None,
            "snitodds": round(sum(e["o"] for e in done) / n, 2) if n else None}


def main():
    H = json.load(open("history.json", encoding="utf-8"))
    E = [dict(e, key=k) for k, e in H.get("entries", {}).items() if not e.get("withdrawn")]
    E.sort(key=lambda e: (e.get("d") or "", e["key"]))

    with open("tracker.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["bet_id", "tilstand", "registreret", "kampstart", "liga", "kamp", "marked", "kategori", "spiltype",
                    "anbefalet_odds", "placeret_odds", "closing_bet365", "closing_pinnacle", "model_p", "estimeret_p", "ev",
                    "indsats_units", "status", "resultat", "netto_1unit", "kontrolleret", "kilde", "note"])
        for e in E:
            st = {"won": "Vundet", "lost": "Tabt", "void": "Annulleret", "open": "Afventer"}.get(e["status"], e["status"])
            w.writerow([e["key"], MODES.get(e.get("mode"), e.get("mode")), (e.get("first") or "")[:16], e.get("d"), e.get("lg"), e.get("m"),
                        e.get("lab"), CAT.get(cat(e), cat(e)), "spiller" if e.get("t") == "player" else "hold",
                        e.get("o") if e.get("mode") != "mine" else e.get("rec_o", ""), e.get("o") if e.get("mode") == "mine" else "",
                        e.get("cb", ""), e.get("cp", ""), e.get("p", ""), e.get("est", ""), e.get("ev", ""), e.get("stake", ""),
                        st, e.get("result", ""), round(net(e), 2) if e["status"] in ("won", "lost") else "",
                        (e.get("chk") or e.get("settled") or "")[:16], e.get("src", "Viktor (manuel)" if e.get("manual") else ""),
                        e.get("note", "")])

    perf = {"genereret": dt.datetime.now(TZ).isoformat(timespec="seconds"), "tilstande": {}}
    for m, name in MODES.items():
        L = [e for e in E if e.get("mode") == m]
        if not L:
            continue
        perf["tilstande"][m] = {"navn": name, "samlet": stats(L),
                                "spillerbets": stats([e for e in L if e.get("t") == "player"]),
                                "holdbets": stats([e for e in L if e.get("t") != "player"]),
                                "player_shots_on_target": stats([e for e in L if cat(e) == "psot"]),
                                "pr_marked": {CAT.get(c, c): stats([e for e in L if cat(e) == c]) for c in sorted({cat(e) for e in L})}}
    # Begge strategier samlet – et bet i begge kategorier tælles kun én gang
    uniq = {}
    for e in E:
        if e.get("mode") in ("value", "hp") and not e.get("withdrawn"):
            uniq.setdefault(f"{e.get('fid')}|{e.get('mk')}", e)
    if uniq:
        perf["tilstande"]["strategier_samlet"] = {"navn": "Value + high probability (unikke bets)", "samlet": stats(list(uniq.values()))}
    json.dump(perf, open("performance.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if "--day" in sys.argv:
        day = sys.argv[sys.argv.index("--day") + 1]
        now = dt.datetime.now(dt.timezone.utc)
        rec = [e for e in E if e.get("mode") in ("value", "hp", "best", "d10", "mine", "std", "strict") and e.get("d") and local_day(e["d"]) == day]
        late = [e for e in rec if e["status"] == "open" and dt.datetime.fromisoformat(e["d"].replace("Z", "+00:00")) < now - dt.timedelta(hours=2, minutes=30)]
        print(f"Dag {day}: {len(rec)} anbefalede/egne bets")
        for m in ("d10", "mine", "std", "strict"):
            L = [e for e in rec if e.get("mode") == m]
            if L:
                print(f"  {MODES[m]}: {json.dumps(stats(L), ensure_ascii=False)}")
        print("Bets der burde være afgjort, men stadig afventer:", len(late))
        for e in late:
            print(f"  {e['key']} | {e.get('m')} | {e.get('lab')} | kampstart {e.get('d')}")
        for e in rec:
            print(f"  [{e['status']}] {e.get('mode')} | {e.get('m')} | {e.get('lab')} | odds {e.get('o')} | {e.get('result', '')} | {e.get('src', '')}")
        print("Samlet:")
        for m, v in perf["tilstande"].items():
            print(f"  {v['navn']}: {json.dumps(v['samlet'], ensure_ascii=False)}")
    print(f"tracker.csv: {len(E)} bets · performance.json opdateret")


if __name__ == "__main__":
    main()
