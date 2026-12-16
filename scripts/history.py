"""Fører historik over Top Trends' anbefalinger og afgør dem efter kampene.

Læser picks_now.json (fra log_picks.mjs) og history.json. Spil der stadig er anbefalet før
kampstart opdateres med seneste sandsynlighed og odds; spil der forsvinder før kampstart
markeres som trukket og tæller ikke. 2,5 time efter kampstart hentes resultatet fra
API-Football, og spillet afgøres (ordinær spilletid inkl. tillægstid).
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

KEY = os.environ.get("API_FOOTBALL_KEY", "").strip()
BASE = "https://v3.football.api-sports.io/"
FIN = {"FT", "AET", "PEN"}
VOID = {"PST", "CANC", "ABD", "AWD", "WO"}


def get(path, **params):
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"x-apisports-key": KEY})
            with urllib.request.urlopen(req, timeout=40) as r:
                j = json.load(r)
            if j.get("errors"):
                raise RuntimeError(str(j["errors"]))
            return j.get("response", [])
        except (urllib.error.URLError, RuntimeError):
            if attempt == 2:
                raise
            time.sleep(5)


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def team_stats(fx):
    """Hjørnespark og kort pr. hold [hjemme, ude] fra kampstatistikken."""
    st = fx.get("statistics") or []
    home = fx["teams"]["home"]["id"]
    away = fx["teams"]["away"]["id"]
    by_team = {t.get("team", {}).get("id"): t for t in st}
    if home == away or len(st) != 2 or set(by_team) != {home, away}:
        return None, None
    st = [by_team[home], by_team[away]]

    def val(t, name):
        for s in t.get("statistics") or []:
            if s.get("type") == name:
                # Nul er en måling. Null eller ugyldige værdier er manglende data.
                raw = s.get("value")
                if isinstance(raw, bool):
                    return None
                if isinstance(raw, int) and raw >= 0:
                    return raw
                if isinstance(raw, str) and raw.isdecimal():
                    return int(raw)
                return None
        return None

    c = [val(t, "Corner Kicks") for t in st]
    y = [val(t, "Yellow Cards") for t in st]
    r = [val(t, "Red Cards") for t in st]
    corners = None if None in c else c
    # Afregn kun når alle fire korttal er kendte. Dette ændrer ikke kortreglerne.
    cards = None if None in y or None in r else [y[i] + r[i] for i in range(2)]
    return corners, cards


def missing_team_stats(mk, fx):
    """Manglende statistik er ikke en push eller en bookmakerannullering."""
    if re.match(r"^(?:[ha]?c|k)[ou]\d", mk):
        corners, cards = team_stats(fx)
        return (cards if mk.startswith("k") else corners) is None
    return False


def first_scorer(fx):
    ev = [e for e in (fx.get("events") or []) if e.get("type") == "Goal" and e.get("detail") != "Missed Penalty"]
    ev.sort(key=lambda e: (e["time"]["elapsed"] or 0) + (e["time"].get("extra") or 0) / 100)
    if not ev:
        return 0
    if ev[0].get("detail") == "Own Goal":
        return "og"
    return ev[0]["team"]["id"]


def settle(mk, fx, pstats):
    """True = vundet, False = tabt, None = kan ikke afgøres (annulleres)."""
    ft = (fx.get("score") or {}).get("fulltime") or {}
    hg, ag = ft.get("home"), ft.get("away")
    if hg is None or ag is None:
        return None
    tot = hg + ag
    simple = {"o15": tot >= 2, "o25": tot >= 3, "u25": tot <= 2, "u35": tot <= 3, "btts": hg > 0 and ag > 0,
              "bttsn": not (hg > 0 and ag > 0), "hs": hg >= 1, "as": ag >= 1, "h15": hg >= 2, "a15": ag >= 2,
              "w1": hg > ag, "w2": ag > hg, "1x": hg >= ag, "x2": ag >= hg}
    if mk in simple:
        return simple[mk]
    if mk == "wx":
        return hg == ag
    m = re.match(r"^(o|u)(\d)5$", mk)  # alle halve mållinjer fra Pinnacle-scannet: o05, u15, o35, o45, u55 ...
    if m:
        line = int(m.group(2)) + 0.5
        return tot > line if m.group(1) == "o" else tot < line
    m = re.match(r"^(o|u)(\d+\.\d+)$", mk)  # mållinjer fx u4.0 (hel linje ramt præcist = push)
    if m:
        line = float(m.group(2))
        if tot == line:
            return None
        return tot > line if m.group(1) == "o" else tot < line
    if mk in ("hf", "af"):
        f = first_scorer(fx)
        if f == "og":
            return None
        return f == fx["teams"]["home" if mk == "hf" else "away"]["id"]
    corners, cards = team_stats(fx)
    m = re.match(r"^(c|k)(o|u)(\d+(?:\.\d+)?)$", mk)
    if m:
        arr = corners if m.group(1) == "c" else cards
        if arr is None:
            return None
        v, line = sum(arr), float(m.group(3))
        if v == line:  # hel linje (fx 12,0) ramt præcist = push, indsatsen tilbage
            return None
        return v > line if m.group(2) == "o" else v < line
    m = re.match(r"^(h|a)c(o|u)(\d+(?:\.\d+)?)$", mk)
    if m:
        if corners is None:
            return None
        v, line = corners[0 if m.group(1) == "h" else 1], float(m.group(3))
        if v == line:
            return None
        return v > line if m.group(2) == "o" else v < line
    m = re.match(r"^P(\d+)(g|sot|sh|card)$", mk)
    if m:
        p = pstats.get(int(m.group(1)))
        if not p or not p["min"]:
            return None
        return {"g": p["g"] >= 1, "sot": p["sot"] >= 1, "sh": p["sh"] >= 2, "card": p["c"] >= 1}[m.group(2)]
    return None


def main():
    try:
        with open("history.json", encoding="utf-8") as f:
            hist = json.load(f)
    except (OSError, ValueError):
        hist = {"entries": {}}
    E = hist.setdefault("entries", {})
    now = dt.datetime.now(dt.timezone.utc)

    try:
        with open("picks_now.json", encoding="utf-8") as f:
            cur = json.load(f)
    except (OSError, ValueError):
        cur = None
    # Dagens 10 (håndplukket af den daglige analyse) logges som egen tilstand; erstattes et spil før kampstart, trækkes det gamle tilbage
    try:
        with open("dagens10.json", encoding="utf-8") as f:
            d10 = json.load(f)
    except (OSError, ValueError):
        d10 = None
    if False and d10 and d10.get("picks"):  # slået fra: historikken logger kun «Bedste spil pr. dag» (mode «best»)
        cur = cur or {"t": now.isoformat(), "picks": {}}
        cur["picks"]["d10"] = d10["picks"]
        # Analyserede, men fravalgte spil logges også (som sammenligningsgrundlag for udvælgelsen)
        cur["picks"]["d10x"] = d10.get("rejected") or []
    if cur:
        seen = set()
        for mode, picks in cur["picks"].items():
            for p in picks:
                if ts(p["d"]) <= now:
                    continue
                key = f"{mode}|{p['fid']}|{p['mk']}"
                seen.add(key)
                e = E.get(key)
                if e is None:
                    e = E[key] = {"mode": mode, "first": cur["t"], "status": "open"}
                e.update({k: p.get(k) for k in ("fid", "d", "lg", "m", "mk", "lab", "p", "o", "sc", "t", "pid")})
                e.update({k: p[k] for k in ("est", "ev", "pm", "pms", "pb", "stake", "str", "n", "both", "cat", "reason", "conf") if p.get(k) is not None})
                e["last"] = cur["t"]
                e["withdrawn"] = False
        for key, e in E.items():
            if e.get("mode") == "mine":  # Viktors egne spil trækkes aldrig tilbage
                continue
            if e["status"] == "open" and ts(e["d"]) > now and key not in seen:
                e["withdrawn"] = True

    # Closing-odds: seneste kendte Bet365- og Pinnacle-odds før kampstart (opdateres hver time indtil kampstart)
    try:
        with open("data_af.json", encoding="utf-8") as f:
            odds = json.load(f).get("odds") or {}
    except (OSError, ValueError):
        odds = {}
    for e in E.values():
        if e["status"] != "open" or ts(e["d"]) <= now or e.get("t") == "player":
            continue
        od = odds.get(str(e["fid"])) or {}
        cb, cp = (od.get("m") or {}).get(e["mk"]), (od.get("pin") or {}).get(e["mk"])
        if cb or cp:
            e["cb"], e["cp"], e["ct"] = cb, cp, now.isoformat(timespec="seconds")

    # Afgør spil 2,5 time efter kampstart
    # «hold»: resultatet er under kontrol (kilderne er uenige) og må ikke afgøres automatisk
    due = [e for e in E.values() if e["status"] == "open" and not e.get("withdrawn") and not e.get("hold") and e.get("fid") and ts(e["d"]) < now - dt.timedelta(hours=2, minutes=30)]
    if due and KEY:
        fids = sorted({e["fid"] for e in due})
        fixtures = {}
        for i in range(0, len(fids), 20):
            for fx in get("fixtures", ids="-".join(map(str, fids[i:i + 20]))):
                fixtures[fx["fixture"]["id"]] = fx
        pstats = {}
        for fid in sorted({e["fid"] for e in due if e.get("t") == "player"}):
            fx = fixtures.get(fid)
            if not fx or fx["fixture"]["status"]["short"] not in FIN:
                continue
            ps = {}
            for tm in get("fixtures/players", fixture=fid):
                for pl in tm.get("players") or []:
                    s = (pl.get("statistics") or [{}])[0]
                    ps[pl["player"]["id"]] = {"min": (s.get("games") or {}).get("minutes") or 0,
                                              "g": (s.get("goals") or {}).get("total") or 0,
                                              "sh": (s.get("shots") or {}).get("total") or 0,
                                              "sot": (s.get("shots") or {}).get("on") or 0,
                                              "c": ((s.get("cards") or {}).get("yellow") or 0) + ((s.get("cards") or {}).get("red") or 0)}
            pstats[fid] = ps
        for e in due:
            fx = fixtures.get(e["fid"])
            if not fx:
                continue
            short = fx["fixture"]["status"]["short"]
            e["src"] = "API-Football (fixtures" + ("/players" if e.get("t") == "player" else "") + ")"
            e["chk"] = now.isoformat(timespec="seconds")
            if short in VOID:
                e["status"] = "void"
            elif short in FIN:
                if missing_team_stats(e["mk"], fx):
                    e["pending_reason"] = "Mangler dokumenteret kort- eller hjørnesparksstatistik"
                    continue  # behold åben til næste opdatering; gæt ikke resultatet
                e.pop("pending_reason", None)
                res = settle(e["mk"], fx, pstats.get(e["fid"], {}))
                e["status"] = "void" if res is None else ("won" if res else "lost")
                ft = (fx.get("score") or {}).get("fulltime") or {}
                e["result"] = f"{ft.get('home')}-{ft.get('away')}"
                e["settled"] = now.isoformat(timespec="seconds")

    hist["updated"] = now.isoformat(timespec="seconds")
    with open("history.json", "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, separators=(",", ":"))
    st = {}
    for e in E.values():
        st[e["status"]] = st.get(e["status"], 0) + 1
    print("Historik:", st)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print("Stoppede:", e, file=sys.stderr)
        sys.exit(1)
