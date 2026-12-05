"""Henter kampdata fra football-data.org og skriver data.json til Top Trends-siden.

Kører i GitHub Actions. Token læses fra miljøvariablen FD_TOKEN (repo-secret).
Gratisplanen tillader 10 kald pr. minut, så der ventes mellem kaldene.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://api.football-data.org/v4/"
COMPS = ["PL", "PD", "SA", "BL1", "FL1", "PPL", "DED", "ELC", "CL"]
DAYS_AHEAD = 3
MAX_H2H = 90
TOKEN = os.environ.get("FD_TOKEN", "").strip()
_last = 0.0


def get(path, params=None):
    global _last
    url = BASE + path
    if params:
        url += "?" + "&".join(f"{k}={v}" for k, v in params.items())
    for attempt in range(3):
        wait = _last + 6.5 - time.time()
        if wait > 0:
            time.sleep(wait)
        _last = time.time()
        req = urllib.request.Request(url, headers={"X-Auth-Token": TOKEN})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(65)
                continue
            raise RuntimeError(f"{path}: HTTP {e.code} {e.read()[:200]!r}") from None
    raise RuntimeError(f"{path}: for mange forsøg")


def compact(m):
    s = m.get("score") or {}
    t = s.get("regularTime") if s.get("duration") not in (None, "REGULAR") and s.get("regularTime") else s.get("fullTime") or {}
    ht = s.get("halfTime") or {}
    return {
        "id": m["id"], "d": m["utcDate"], "lg": (m.get("competition") or {}).get("name", ""),
        "c": (m.get("competition") or {}).get("code", ""),
        "ht": [ht.get("home"), ht.get("away")] if ht.get("home") is not None else None,
        "h": m["homeTeam"]["id"], "a": m["awayTeam"]["id"],
        "hn": m["homeTeam"].get("shortName") or m["homeTeam"].get("name"),
        "an": m["awayTeam"].get("shortName") or m["awayTeam"].get("name"),
        "hg": t.get("home"), "ag": t.get("away"),
    }


def main():
    if not TOKEN:
        print("FD_TOKEN mangler – tilføj den som repository secret.", file=sys.stderr)
        sys.exit(1)
    old = {}
    try:
        with open("data.json", encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        pass

    today = dt.datetime.now(dt.timezone.utc).date()
    up = get("matches", {"dateFrom": today.isoformat(), "dateTo": (today + dt.timedelta(days=DAYS_AHEAD)).isoformat()})
    fixtures = []
    for m in up.get("matches", []):
        code = (m.get("competition") or {}).get("code")
        if m.get("status") in ("SCHEDULED", "TIMED") and code in COMPS and m["homeTeam"].get("id"):
            c = compact(m)
            fixtures.append({k: c[k] for k in ("id", "d", "h", "a", "hn", "an")} | {"code": code})
    fixtures.sort(key=lambda f: f["d"])

    results, errors = {}, []
    for code in COMPS:
        try:
            for m in get(f"competitions/{code}/matches", {"status": "FINISHED"}).get("matches", []):
                c = compact(m)
                if c["hg"] is not None and c["ag"] is not None:
                    results[c["id"]] = c
        except RuntimeError as e:
            errors.append(str(e))

    table = {}
    for code in COMPS:
        try:
            st = get(f"competitions/{code}/standings").get("standings", [])
            for grp in st:
                if grp.get("type") != "TOTAL":
                    continue
                for row in grp.get("table", []):
                    tid = (row.get("team") or {}).get("id")
                    if tid and (code != "CL" or str(tid) not in table):
                        table[str(tid)] = {"p": row.get("position"), "pts": row.get("points"), "pl": row.get("playedGames"),
                                           "gd": row.get("goalDifference"), "c": code, "n": len(grp.get("table", []))}
        except RuntimeError as e:
            errors.append(str(e))

    old_h2h = old.get("h2h", {})
    h2h = {}
    for f in fixtures[:MAX_H2H]:
        key = str(f["id"])
        if key in old_h2h:
            h2h[key] = old_h2h[key]
            continue
        try:
            ms = get(f"matches/{f['id']}/head2head", {"limit": 10}).get("matches", [])
            h2h[key] = sorted(
                [c for c in (compact(m) for m in ms if m.get("status") == "FINISHED") if c["hg"] is not None and c["ag"] is not None],
                key=lambda c: c["d"], reverse=True)
        except RuntimeError as e:
            errors.append(str(e))

    out = {
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": "football-data.org",
        "fixtures": fixtures,
        "results": sorted(results.values(), key=lambda c: c["d"]),
        "h2h": h2h,
        "table": table,
        "errors": errors,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(fixtures)} kommende kampe, {len(results)} resultater, {len(h2h)} indbyrdes, {len(errors)} fejl")
    for e in errors:
        print("Fejl:", e)


if __name__ == "__main__":
    main()
