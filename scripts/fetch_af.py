"""Henter kampdata fra API-Football (api-sports.io) og skriver data_af.json til Top Trends-siden.

Kører i GitHub Actions med nøglen i miljøvariablen API_FOOTBALL_KEY (repo-secret).
Henter: kommende kampe (top-20-ligaer, UEFA-turneringer og nationale pokaler),
holdenes seneste kampe i alle turneringer, kampstatistik (hjørnespark, kort, frispark/fouls, skud, xG,
første mål, straffespark og hvornår kortene blev givet), indbyrdes opgør, tabeller (inkl. hjemme/ude-mål),
dommernes seneste kampe (op til 30, denne og sidste sæson), skader, opstillinger og odds.
Data der allerede er hentet genbruges, så hver kørsel kun bruger få kald.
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

BASE = "https://v3.football.api-sports.io/"
KEY = os.environ.get("API_FOOTBALL_KEY", "").strip()
TZ = "Europe/Copenhagen"
DAYS = 3
TOP = [39, 135, 140, 78, 61, 94, 144, 88, 203, 345, 106, 197, 103, 119, 318, 207, 218, 271, 179, 210]
UEFA = [2, 3, 848]
COUNTRIES = {"England", "Italy", "Spain", "Germany", "France", "Portugal", "Belgium", "Netherlands", "Turkey",
             "Czech-Republic", "Poland", "Greece", "Norway", "Denmark", "Cyprus", "Switzerland", "Austria",
             "Hungary", "Scotland", "Croatia"}
CUP = re.compile(r"cup|pokal|copa|coppa|coupe|taça|taca|beker|kupa|puchar|pohár|pokalen|kypello|kupok|kup$", re.I)
YOUTH = re.compile(r"premier league cup|u1\d|u2\d|women|youth|primavera|reserve|ii$|futsal|super ?cup|supercopa|supercoppa|trophée|shield|community", re.I)
# Små/lavere-rangerede pokaler: få odds, tynde data og ingen tabelmodel -> støj i bets
SMALL = re.compile(r"serie [cd]\b|eccellenza|promozione|regional|amateur|county|non.?league|fa trophy|fa vase|efl trophy|"
                   r"national league|3\. liga|regionalliga|oberliga|landespokal|verbandspokal|tercera|segunda federaci|"
                   r"championnat national|coupe de la ligue f|liga 3|division 3|lower", re.I)
OLD_STATUSES = {"FT", "AET", "PEN"}
calls = 0
_last = 0.0


def get(path, **params):
    global calls, _last
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for attempt in range(3):
        wait = _last + 0.25 - time.time()
        if wait > 0:
            time.sleep(wait)
        _last = time.time()
        calls += 1
        req = urllib.request.Request(url, headers={"x-apisports-key": KEY})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                j = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(30)
                continue
            raise RuntimeError(f"{path}: HTTP {e.code}") from None
        errs = j.get("errors")
        if errs:
            msg = " ".join(f"{k}: {v}" for k, v in errs.items()) if isinstance(errs, dict) else " ".join(map(str, errs))
            if "rateLimit" in msg and attempt < 2:
                time.sleep(30)
                continue
            raise RuntimeError(f"{path} {params}: {msg}")
        return j
    raise RuntimeError(f"{path}: for mange forsøg")


def compact(f):
    ft = (f.get("score") or {}).get("fulltime") or {}
    ht = (f.get("score") or {}).get("halftime") or {}
    hg = ft.get("home") if ft.get("home") is not None else f["goals"]["home"]
    ag = ft.get("away") if ft.get("away") is not None else f["goals"]["away"]
    return {"id": f["fixture"]["id"], "d": f["fixture"]["date"], "lg": f["league"]["name"], "c": f["league"]["id"],
            "h": f["teams"]["home"]["id"], "a": f["teams"]["away"]["id"],
            "hn": f["teams"]["home"]["name"], "an": f["teams"]["away"]["name"], "hg": hg, "ag": ag,
            "ht": [ht.get("home"), ht.get("away")] if ht.get("home") is not None else None,
            "ref": ref_name(f)}


def ref_name(f):
    r = (f.get("fixture") or {}).get("referee") or ""
    return r.split(",")[0].strip() or None


def stat_of(f):
    o = {"c": None, "k": None, "f": None, "sh": None, "sog": None, "xg": None, "cs": None, "ks": None, "fo": None, "ref": ref_name(f),
         "yc": None, "rc": None, "pen": None, "kb": None}
    st = f.get("statistics") or []
    if len(st) == 2:
        home_id = f["teams"]["home"]["id"]
        st = sorted(st, key=lambda t: 0 if t["team"]["id"] == home_id else 1)

        def val(t, name):
            for s in t.get("statistics") or []:
                if s.get("type") == name:
                    v = s.get("value")
                    if v is None:
                        return 0.0
                    try:
                        return float(str(v).rstrip("%"))
                    except ValueError:
                        return None
            return None

        c = [val(t, "Corner Kicks") for t in st]
        if None not in c:
            o["c"] = int(sum(c))
            o["cs"] = [int(v) for v in c]
        y = [val(t, "Yellow Cards") for t in st]
        rd = [val(t, "Red Cards") for t in st]
        if not (None in y and None in rd):
            o["k"] = int(sum(v or 0 for v in y + rd))
            o["ks"] = [int((y[i] or 0) + (rd[i] or 0)) for i in range(2)]
            o["yc"] = [int(v or 0) for v in y]
            o["rc"] = [int(v or 0) for v in rd]
        sh = [val(t, "Total Shots") for t in st]
        if None not in sh:
            o["sh"] = [int(v) for v in sh]
        sog = [val(t, "Shots on Goal") for t in st]
        if None not in sog:
            o["sog"] = [int(v) for v in sog]
        fo = [val(t, "Fouls") for t in st]
        if None not in fo:
            o["fo"] = [int(v) for v in fo]
        xg = [val(t, "expected_goals") for t in st]
        if None not in xg and any(xg):
            o["xg"] = [round(v, 2) for v in xg]
    # Hændelser: dømte straffespark (scoret eller brændt) og hvornår kortene kom (0-30, 31-60, 61+ min.).
    # Kun når kampen har hændelser; ellers forbliver felterne None (ingen gæt).
    evs = f.get("events") or []
    if evs:
        o["pen"] = sum(1 for e in evs if e.get("type") == "Goal" and e.get("detail") in ("Penalty", "Missed Penalty"))
        kb = [0, 0, 0]
        for e in evs:
            if e.get("type") == "Card":
                mn = (e.get("time") or {}).get("elapsed") or 0
                kb[0 if mn <= 30 else 1 if mn <= 60 else 2] += 1
        o["kb"] = kb
    goals = f.get("goals") or {}
    ft = (f.get("score") or {}).get("fulltime") or {}
    hg = ft.get("home") if ft.get("home") is not None else goals.get("home")
    ag = ft.get("away") if ft.get("away") is not None else goals.get("away")
    if hg == 0 and ag == 0:
        o["f"] = 0
    else:
        ev = [e for e in (f.get("events") or []) if e.get("type") == "Goal" and e.get("detail") != "Missed Penalty"]
        ev.sort(key=lambda e: (e["time"]["elapsed"] or 0) + (e["time"].get("extra") or 0) / 100)
        if ev and ev[0].get("detail") != "Own Goal" and (ev[0]["time"]["elapsed"] or 0) <= 90:
            o["f"] = ev[0]["team"]["id"]
    return o


def ref_norm(name):
    """Dommernavn uden accenter og tegn, små bogstaver: 'Á. Pérez-Gil' -> 'a perez gil'."""
    import unicodedata
    s = unicodedata.normalize("NFD", name or "")
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()
    return " ".join(re.sub(r"[^a-z ]", " ", s).split())


def ref_key(name):
    """Forbogstav + efternavn, så 'M. Oliver' og 'Michael Oliver' kan kobles."""
    p = ref_norm(name).split()
    return (p[0][0] + " " + p[-1]) if len(p) >= 2 else ref_norm(name)


def referee_history(fixtures, results, stats, now, errors, max_n=30):
    """Finder de udpegede dommeres seneste kampe og sørger for at de har statistik.
    Returnerer {dommernavn: [kamp-id, nyeste først]} for dommerne i de kommende kampe."""
    want = {f["ref"] for f in fixtures if f.get("ref")}
    if not want:
        return {}
    try:
        with open("refcache.json", encoding="utf-8") as fh:
            rc = json.load(fh)
    except (OSError, ValueError):
        rc = {}
    seas = rc.get("seasons") or {}
    if not seas or now - rc.get("seasons_t", 0) > 24 * 3600:
        try:
            seas = {str(x["league"]["id"]): next((s["year"] for s in x.get("seasons") or [] if s.get("current")), None)
                    for x in get("leagues", current="true").get("response", []) if x["league"]["id"] in TOP + UEFA}
            rc["seasons"], rc["seasons_t"] = seas, now
        except RuntimeError as e:
            errors.append(str(e))
    lists = rc.get("lists") or {}
    for lid in TOP + UEFA:
        cur = seas.get(str(lid))
        if not cur:
            continue
        for season, max_age in ((cur, 12 * 3600), (cur - 1, 30 * 86400)):
            key = f"{lid}-{season}"
            if key in lists and now - lists[key]["t"] < max_age:
                continue
            try:
                rows = [[f["fixture"]["id"], f["fixture"]["date"][:10], ref_name(f)]
                        for f in get("fixtures", league=lid, season=season).get("response", [])
                        if f["fixture"]["status"]["short"] in OLD_STATUSES and ref_name(f)]
                lists[key] = {"t": now, "m": rows}
            except RuntimeError as e:
                errors.append(str(e))
    keep = {f"{lid}-{y}" for lid in TOP + UEFA for y in ((seas.get(str(lid)) or 0), (seas.get(str(lid)) or 0) - 1)}
    rc["lists"] = {k: v for k, v in lists.items() if k in keep}
    # Saml dommernes kampe: fra kampprogrammerne og fra de kampe vi allerede har (holdenes seneste kampe).
    by_name = {}
    seen = set()
    for v in rc["lists"].values():
        for fid, day, name in v["m"]:
            if fid not in seen:
                seen.add(fid)
                by_name.setdefault(name, []).append((day, fid))
    for r in results.values():
        if r.get("ref") and r["id"] not in seen:
            seen.add(r["id"])
            by_name.setdefault(r["ref"], []).append((r["d"][:10], r["id"]))
    # Kobl forkortede navne (M. Oliver) med det fulde navn (Michael Oliver) – kun når det er entydigt:
    # samme forbogstav + efternavn og højst ét fuldt fornavn i gruppen. Ellers bruges kun det præcise navn.
    groups = {}
    for name in by_name:
        groups.setdefault(ref_key(name), set()).add(name)
    out, need = {}, []
    for name in sorted(want):
        names = {name}
        grp = groups.get(ref_key(name), set())
        full = {n for n in grp if not ref_norm(n).split()[0:1] or len(ref_norm(n).split()[0]) > 1}
        if len(full) <= 1:
            names = grp | {name}
        ms = sorted({x for n in names for x in by_name.get(n, [])}, reverse=True)[:max_n]
        out[name] = [fid for _, fid in ms]
        need += [fid for fid in out[name] if str(fid) not in stats or "kb" not in stats[str(fid)] or fid not in results]
    need = list(dict.fromkeys(need))[:800]
    for i in range(0, len(need), 20):
        try:
            for f in get("fixtures", ids="-".join(map(str, need[i:i + 20]))).get("response", []):
                stats[str(f["fixture"]["id"])] = stat_of(f)
                if f["fixture"]["status"]["short"] in OLD_STATUSES:
                    results[f["fixture"]["id"]] = compact(f)
        except RuntimeError as e:
            errors.append(str(e))
    # Kun kampe vi faktisk har statistik og resultat for
    out = {n: [fid for fid in L if fid in results and str(fid) in stats] for n, L in out.items()}
    with open("refcache.json", "w", encoding="utf-8") as fh:
        json.dump(rc, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"Dommere: {len(out)} udpegede, {sum(len(v) for v in out.values())} dommerkampe, {len(need)} hentet")
    return out


def wanted(league):
    if league["id"] in TOP or league["id"] in UEFA:
        return True
    return league.get("country") in COUNTRIES and CUP.search(league["name"] or "") and not YOUTH.search(league["name"] or "") \
        and not SMALL.search(league["name"] or "")


def main():
    if not KEY:
        print("API_FOOTBALL_KEY mangler – springer API-Football over.")
        return
    try:
        with open("data_af.json", encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    cache = old.get("cache", {})
    teams_c = cache.get("teams", {})
    stats = old.get("stats", {})
    h2h_c = cache.get("h2h", {})
    tab_c = cache.get("tables", {})
    inj_c = cache.get("injuries", {})
    odds_c = cache.get("odds", {})
    pl_c = cache.get("players", {})
    pm_c = old.get("pmatch", {})
    now = time.time()
    errors = []

    st = get("status")
    sub = (st.get("response") or {}).get("subscription") or {}
    print("Plan:", sub.get("plan"), "| aktiv:", sub.get("active"))

    today = dt.datetime.now(dt.timezone.utc).date()
    fixtures, seasons = [], {}
    for i in range(DAYS):
        day = (today + dt.timedelta(days=i)).isoformat()
        for f in get("fixtures", date=day, timezone=TZ).get("response", []):
            if f["fixture"]["status"]["short"] in ("NS", "TBD") and wanted(f["league"]):
                lg = f["league"]
                fixtures.append({"id": f["fixture"]["id"], "d": f["fixture"]["date"], "code": lg["id"],
                                 "lg": (lg["country"] + ": " if lg["id"] not in UEFA else "") + lg["name"],
                                 "cup": lg["id"] not in TOP and lg["id"] not in UEFA,
                                 "h": f["teams"]["home"]["id"], "a": f["teams"]["away"]["id"],
                                 "hn": f["teams"]["home"]["name"], "an": f["teams"]["away"]["name"], "ref": ref_name(f)})
                seasons[lg["id"]] = lg["season"]
    fixtures.sort(key=lambda f: f["d"])
    print(len(fixtures), "kommende kampe")

    # Holdenes seneste kampe i alle turneringer (pokal og Europa inkl.)
    results = {r["id"]: r for r in old.get("results", [])}
    for t in sorted({x for f in fixtures for x in (f["h"], f["a"])}):
        key = str(t)
        if key in teams_c and now - teams_c[key]["t"] < 12 * 3600 and all("ref" in results.get(i, {}) for i in teams_c[key]["ids"]):
            continue
        try:
            ms = [compact(f) for f in get("fixtures", team=t, last=15).get("response", [])
                  if f["fixture"]["status"]["short"] in OLD_STATUSES]
            for m in ms:
                results[m["id"]] = m
            teams_c[key] = {"t": now, "ids": [m["id"] for m in ms]}
        except RuntimeError as e:
            errors.append(str(e))

    # Kampstatistik for holdenes seneste 10 kampe (gemmes permanent)
    need = []
    for f in fixtures:
        for t in (f["h"], f["a"]):
            for fid in (teams_c.get(str(t), {}).get("ids") or [])[:10]:
                s = stats.get(str(fid))
                if (s is None or (("cs" not in s or "fo" not in s or "kb" not in s) and len(need) < 600)) and fid not in need:
                    need.append(fid)
    for i in range(0, len(need), 20):
        chunk = need[i:i + 20]
        try:
            for f in get("fixtures", ids="-".join(map(str, chunk))).get("response", []):
                stats[str(f["fixture"]["id"])] = stat_of(f)
        except RuntimeError as e:
            errors.append(str(e))
    print(len(need), "kampe fik ny statistik")

    # Indbyrdes opgør
    h2h = {}
    for f in fixtures:
        pair = "-".join(map(str, sorted((f["h"], f["a"]))))
        if pair not in h2h_c or now - h2h_c[pair]["t"] > 24 * 3600:
            try:
                ms = [compact(x) for x in get("fixtures/headtohead", h2h=f"{f['h']}-{f['a']}", last=10).get("response", [])
                      if x["fixture"]["status"]["short"] in OLD_STATUSES]
                h2h_c[pair] = {"t": now, "m": sorted(ms, key=lambda m: m["d"], reverse=True)}
            except RuntimeError as e:
                errors.append(str(e))
                continue
        h2h[str(f["id"])] = h2h_c[pair]["m"]

    # Tabeller med hjemme/ude-mål (til målmodellen)
    table = {}
    for lid, season in seasons.items():
        key = str(lid)
        if key not in tab_c or now - tab_c[key]["t"] > 5 * 3600 or tab_c[key].get("v") != 2:
            try:
                rows = {}
                for lg in get("standings", league=lid, season=season).get("response", []):
                    for grp in lg["league"]["standings"]:
                        for row in grp:
                            al = row.get("all") or {}
                            rows[str(row["team"]["id"])] = {
                                "p": row["rank"], "pts": row["points"], "pl": al.get("played"), "c": lid, "n": len(grp),
                                "hp": row["home"]["played"], "hgf": row["home"]["goals"]["for"], "hga": row["home"]["goals"]["against"],
                                "ap": row["away"]["played"], "agf": row["away"]["goals"]["for"], "aga": row["away"]["goals"]["against"],
                                # til kampmotivation (motivation.js): gruppe, zone fra API-Football, målforskel, form
                                "tn": row["team"].get("name"), "g": row.get("group"), "desc": row.get("description"),
                                "gd": row.get("goalsDiff"), "gf": (al.get("goals") or {}).get("for"), "ga": (al.get("goals") or {}).get("against"),
                                "w": al.get("win"), "dr": al.get("draw"), "l": al.get("lose"), "form": row.get("form")}
                tab_c[key] = {"t": now, "rows": rows, "s": season, "v": 2}
            except RuntimeError as e:
                errors.append(str(e))
                continue
        for tid, row in tab_c[key]["rows"].items():
            if lid in TOP or tid not in table:
                table[tid] = row

    # Dommere: hver udpeget dommers seneste kampe (op til 30) i de ligaer og UEFA-turneringer vi følger,
    # denne og sidste sæson, med kampstatistik (kort, frispark, straffespark, korttidspunkter).
    # Kampprogrammerne (id, dato, dommer) gemmes i refcache.json, som siden ikke henter.
    refs_out = {}
    try:
        refs_out = referee_history(fixtures, results, stats, now, errors)
    except Exception as ex:  # dommerdata må aldrig stoppe resten af datahentningen
        errors.append(f"dommere: {ex}")

    # Fulde tabeller pr. turnering og resten af sæsonens kampprogram (til kampmotivation i motivation.js).
    # Programmet giver præcist antal kampe tilbage, resterende modstandere og holdenes næste kampe.
    stand = {str(lid): {"s": seasons[lid], "t": tab_c[str(lid)]["t"], "rows": [dict(r, team=int(tid)) for tid, r in tab_c[str(lid)]["rows"].items()]}
             for lid in seasons if str(lid) in tab_c and tab_c[str(lid)].get("rows")}
    sch_c = cache.get("sched", {})
    sched = {}
    for lid, season in seasons.items():
        key = str(lid)
        if key not in sch_c or now - sch_c[key]["t"] > 5 * 3600 or sch_c[key].get("s") != season:
            try:
                fl = [[x["fixture"]["id"], x["fixture"]["date"], x["teams"]["home"]["id"], x["teams"]["away"]["id"], (x.get("league") or {}).get("round")]
                      for x in get("fixtures", league=lid, season=season).get("response", [])
                      if x["fixture"]["status"]["short"] in ("NS", "TBD", "PST")]
                sch_c[key] = {"t": now, "s": season, "f": sorted(fl, key=lambda z: z[1])}
            except RuntimeError as e:
                errors.append(str(e))
                continue
        sched[key] = sch_c[key]["f"]

    # Skader (kampe de næste 48 timer, opdateres hver 4. time)
    injuries = {}
    horizon = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=48)
    for f in fixtures:
        k = str(f["id"])
        if dt.datetime.fromisoformat(f["d"]) > horizon:
            continue
        if k not in inj_c or now - inj_c[k]["t"] > 4 * 3600:
            try:
                lst = [{"t": x["team"]["id"], "n": x["player"]["name"], "r": x["player"].get("reason") or "", "y": x["player"].get("type") or ""}
                       for x in get("injuries", fixture=f["id"]).get("response", [])]
                inj_c[k] = {"t": now, "l": lst}
            except RuntimeError as e:
                errors.append(str(e))
                continue
        injuries[k] = inj_c[k]["l"]

    # Opstillinger (kun kampe der starter inden for 90 min)
    lineups = {}
    soon = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=90)
    for f in fixtures:
        if dt.datetime.fromisoformat(f["d"]) <= soon:
            try:
                r = get("fixtures/lineups", fixture=f["id"]).get("response", [])
                if len(r) == 2:
                    lineups[str(f["id"])] = {str(t["team"]["id"]): {"f": t.get("formation"), "p": [p["player"]["name"] for p in t.get("startXI", [])]} for t in r}
            except RuntimeError as e:
                errors.append(str(e))

    # Spillere: sæsonstatistik og stats fra holdenes seneste 6 kampe (kun kampe inden for 48 timer)
    players = {}
    soon_teams = {}
    for f in fixtures:
        if dt.datetime.fromisoformat(f["d"]) <= horizon:
            soon_teams[f["h"]] = seasons.get(f["code"])
            soon_teams[f["a"]] = seasons.get(f["code"])
    for t, season in soon_teams.items():
        key = str(t)
        if season and (key not in pl_c or now - pl_c[key]["t"] > 24 * 3600 or (pl_c[key]["p"] and "fc" not in pl_c[key]["p"][0])):
            try:
                agg, page, total = {}, 1, 1
                while page <= total and page <= 4:
                    j = get("players", team=t, season=season, page=page)
                    total = (j.get("paging") or {}).get("total") or 1
                    for row in j.get("response", []):
                        pl = row["player"]
                        a = agg.setdefault(pl["id"], {"id": pl["id"], "n": pl["name"], "pos": None, "app": 0, "min": 0, "g": 0, "sh": 0, "sot": 0, "yc": 0, "rc": 0, "fc": 0})
                        for s in row.get("statistics") or []:
                            if (s.get("team") or {}).get("id") != t:
                                continue
                            gm = s.get("games") or {}
                            a["pos"] = a["pos"] or gm.get("position")
                            a["app"] += gm.get("appearences") or 0
                            a["min"] += gm.get("minutes") or 0
                            a["g"] += (s.get("goals") or {}).get("total") or 0
                            a["sh"] += (s.get("shots") or {}).get("total") or 0
                            a["sot"] += (s.get("shots") or {}).get("on") or 0
                            a["yc"] += (s.get("cards") or {}).get("yellow") or 0
                            a["rc"] += (s.get("cards") or {}).get("red") or 0
                            a["fc"] += (s.get("fouls") or {}).get("committed") or 0
                    page += 1
                pl_c[key] = {"t": now, "p": [a for a in agg.values() if a["min"] > 0]}
            except RuntimeError as e:
                errors.append(str(e))
                continue
        if key in pl_c:
            players[key] = pl_c[key]["p"]
    refetch = 0
    for t in soon_teams:
        for fid in (teams_c.get(str(t), {}).get("ids") or [])[:6]:
            old_rows = pm_c.get(str(fid))
            if old_rows is not None:
                # ældre rækker mangler begåede frispark (fc): hent igen, højst 150 kampe pr. kørsel
                if all("fc" in r for L in old_rows.values() for r in L) or refetch >= 150:
                    continue
                refetch += 1
            try:
                rows = {}
                for tm in get("fixtures/players", fixture=fid).get("response", []):
                    lst = []
                    for p in tm.get("players") or []:
                        s = (p.get("statistics") or [{}])[0]
                        gm = s.get("games") or {}
                        if not gm.get("minutes"):
                            continue
                        lst.append({"id": p["player"]["id"], "min": gm.get("minutes") or 0, "sub": bool(gm.get("substitute")),
                                    "g": (s.get("goals") or {}).get("total") or 0, "sh": (s.get("shots") or {}).get("total") or 0,
                                    "sot": (s.get("shots") or {}).get("on") or 0,
                                    "c": ((s.get("cards") or {}).get("yellow") or 0) + ((s.get("cards") or {}).get("red") or 0),
                                    "fc": (s.get("fouls") or {}).get("committed") or 0})
                    rows[str(tm["team"]["id"])] = lst
                pm_c[str(fid)] = rows
            except RuntimeError as e:
                errors.append(str(e))

    # Odds fra alle bookmakere i ét kald: Bet365 (bruges til spillene), Pinnacle (skarp markedslinje uden
    # meget margin), bedste odds på tværs af bookmakere og Bet365's første kendte odds (til oddsbevægelse).
    # Opdateres hver time, så de sidste odds før kampstart kan bruges som closing-odds (CLV).
    odds = {}
    odds0 = cache.get("odds0", {})
    want_ids = {f["id"] for f in fixtures}
    bet_names = cache.get("bet_names", {})
    for i in range(DAYS):
        day = (today + dt.timedelta(days=i)).isoformat()
        if day in odds_c and now - odds_c[day]["t"] < 50 * 60 and all("p" in v and "best" in v for v in odds_c[day]["o"].values()):
            odds.update(odds_c[day]["o"])
            continue
        got, page, total = {}, 1, 1
        try:
            while page <= total and page <= 40:
                j = get("odds", date=day, page=page)
                total = (j.get("paging") or {}).get("total") or 1
                for o in j.get("response", []):
                    if o["fixture"]["id"] not in want_ids:
                        continue
                    bms = o.get("bookmakers") or []
                    bm = next((b for b in bms if b.get("id") == 8), None)
                    if not bm:
                        continue
                    fid = str(o["fixture"]["id"])
                    m = parse_odds(bm.get("bets") or [])
                    pin = next((b for b in bms if b.get("id") == 4), None)
                    best = {}
                    for b in bms:
                        for k, v in parse_odds(b.get("bets") or []).items():
                            if 1.0 < v < 100 and (k not in best or v > best[k][0]):
                                best[k] = [v, b.get("name")]
                    if fid not in odds0 and m:
                        odds0[fid] = {"t": now, "m": m}
                    got[fid] = {"b": bm["name"], "m": m, "p": player_odds(bm.get("bets") or []),
                                "pin": parse_odds(pin.get("bets") or []) if pin else {},
                                "best": best, "n": len(bms), "m0": odds0.get(fid, {}).get("m"), "t0": odds0.get(fid, {}).get("t")}
                    for b in bm.get("bets") or []:
                        bet_names[b.get("name")] = bet_names.get(b.get("name"), 0) + 1
                page += 1
            odds_c[day] = {"t": now, "o": got}
            odds.update(got)
        except RuntimeError as e:
            errors.append(str(e))

    keep_pm = {str(fid) for t in soon_teams for fid in (teams_c.get(str(t), {}).get("ids") or [])[:6]}
    keep_ids = {fid for v in teams_c.values() for fid in v.get("ids", [])} | {m["id"] for v in h2h_c.values() for m in v["m"]} \
        | {fid for L in refs_out.values() for fid in L}
    # Oddshistorik til fremtidig backtest: gem Bet365- og Pinnacle-odds for kampe inden for 48 timer,
    # kun når de har ændret sig siden sidste snapshot. Én gzip-fil pr. dag i oddshist/.
    try:
        import gzip
        import hashlib
        last = cache.get("ohlast", {})
        os.makedirs("oddshist", exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc)
        fx_by = {str(f["id"]): f for f in fixtures}
        lines = []
        for fid, v in odds.items():
            f = fx_by.get(fid)
            if not f:
                continue
            ko = dt.datetime.fromisoformat(f["d"].replace("Z", "+00:00"))
            if not (stamp < ko < stamp + dt.timedelta(hours=48)):
                continue
            rec = {"b": v.get("m") or {}, "p": v.get("pin") or {}}
            hsh = hashlib.md5(json.dumps(rec, sort_keys=True).encode()).hexdigest()[:12]
            if last.get(fid) == hsh:
                continue
            last[fid] = hsh
            lines.append(json.dumps({"t": stamp.isoformat(timespec="minutes"), "fid": int(fid), "ko": f["d"], "lg": f.get("lg"),
                                     "m": f"{f.get('hn')} – {f.get('an')}", **rec}, ensure_ascii=False, separators=(",", ":")))
        if lines:
            with gzip.open(f"oddshist/{stamp.date().isoformat()}.jsonl.gz", "at", encoding="utf-8") as g:
                g.write("\n".join(lines) + "\n")
        ohlast = {k: v for k, v in last.items() if int(k) in want_ids}
        print(f"Oddshistorik: {len(lines)} ændrede kampe gemt")
    except Exception as ex:  # må aldrig stoppe datahentningen
        ohlast = cache.get("ohlast", {})
        print("Oddshistorik fejlede:", ex, file=sys.stderr)

    out = {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": "api-football",
        "plan": sub.get("plan"),
        "fixtures": fixtures,
        "teams": {k: v["ids"] for k, v in teams_c.items()},
        "results": sorted((r for r in results.values() if r["id"] in keep_ids), key=lambda r: r["d"]),
        "stats": {k: v for k, v in stats.items() if int(k) in keep_ids},
        "players": players, "pmatch": {k: v for k, v in pm_c.items() if k in keep_pm},
        "h2h": h2h, "table": table, "refs": refs_out, "stand": stand, "sched": sched, "injuries": injuries, "lineups": lineups, "odds": odds,
        "errors": errors[:30], "calls": calls,
        "bet_names": bet_names,
        "cache": {"bet_names": bet_names, "players": pl_c, "teams": teams_c, "h2h": h2h_c, "tables": tab_c, "sched": sch_c, "injuries": inj_c, "odds": odds_c,
                  "odds0": {k: v for k, v in odds0.items() if int(k) in want_ids}, "ohlast": ohlast},
    }
    with open("data_af.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{calls} kald, {len(out['results'])} resultater, {len(out['stats'])} med statistik, {len(injuries)} skadelister, {len(odds)} kampe med odds, {len(errors)} fejl")
    for e in errors[:10]:
        print("Fejl:", e)


PLAYER_BET = re.compile(r"scorer|to score|booked|card|shots|foul", re.I)


def player_odds(bets):
    out = {}
    for b in bets:
        name = b.get("name") or ""
        if not PLAYER_BET.search(name) or re.search(r"team|home|away|total|first half|second half|corners|over/under", name, re.I) and not re.search(r"player", name, re.I):
            continue
        vals = {}
        for v in b.get("values") or []:
            try:
                vals[str(v.get("value"))] = float(v.get("odd"))
            except (TypeError, ValueError):
                pass
        if vals:
            out[name] = vals
    return out


def parse_odds(bets):
    m = {}
    for b in bets:
        name = (b.get("name") or "").lower()
        for v in b.get("values") or []:
            lab = str(v.get("value")).lower()
            try:
                odd = float(v.get("odd"))
            except (TypeError, ValueError):
                continue
            key = None
            mm = re.match(r"(over|under) (\d+\.5)$", lab)
            if name == "goals over/under" and mm:
                key = ("o" if mm.group(1) == "over" else "u") + mm.group(2).replace(".", "")
            elif name == "both teams score":
                key = {"yes": "btts", "no": "bttsn"}.get(lab)
            elif name == "double chance":
                key = {"home/draw": "1x", "draw/away": "x2"}.get(lab)
            elif name in ("corners over under", "corners over/under") and mm:
                key = ("co" if mm.group(1) == "over" else "cu") + mm.group(2)
            elif re.match(r"^(home|away) corners over ?/? ?under$", name) and mm:
                key = name[0] + ("co" if mm.group(1) == "over" else "cu") + mm.group(2)
            elif name in ("cards over/under", "cards over under") and mm:
                key = ("ko" if mm.group(1) == "over" else "ku") + mm.group(2)
            elif name in ("total - home", "total - away") and mm and mm.group(1) == "over" and mm.group(2) in ("0.5", "1.5"):
                key = ("h" if name.endswith("home") else "a") + ("s" if mm.group(2) == "0.5" else "15")
            elif name == "match winner":
                key = {"home": "w1", "draw": "wx", "away": "w2"}.get(lab)
            if key and key not in m:
                m[key] = odd
    return m


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print("Stoppede:", e, file=sys.stderr)
        sys.exit(1)
