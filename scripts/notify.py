"""Sender dagens bedste bets som en besked til telefonen via ntfy (https://ntfy.sh).

Køres efter hver planlagt opdatering. Læser good.json (de udvalgte bets), cands.json (kamp og spil i klar tekst)
og data_af.json (reserve for kampnavn og tidspunkt). Medtager bets med kampstart inden for de næste 24 timer.

Kanalens navn står i miljøvariablen NTFY_TOPIC (sat i workflowet; kan flyttes til en GitHub-hemmelighed).
Uden NTFY_TOPIC gør scriptet ingenting. Brug --dry-run for kun at udskrive beskeden.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from zoneinfo import ZoneInfo

DK = ZoneInfo("Europe/Copenhagen")
SITE = "https://vtessum-glitch.github.io/Top-Trends/"
DAYS = ["man", "tir", "ons", "tor", "fre", "lør", "søn"]
HOURS_AHEAD = 24


def load(name, default):
    try:
        with open(name, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def pct(x):
    return f"{x * 100:.0f} %"


def odds(x):
    return f"{x:.2f}".replace(".", ",")


def build(good, cands, af, now):
    info = {}
    for x in (cands.get("wide") or []) if isinstance(cands, dict) else []:
        info[f"{x['fid']}|{x['mk']}"] = x
    fixtures = {f["id"]: f for f in af.get("fixtures") or []}

    rows = []
    for key, b in (good.get("bets") or {}).items():
        fid, mk = key.split("|", 1)
        c = info.get(key, {})
        fx = fixtures.get(int(fid)) if fid.isdigit() else None
        when = c.get("d") or (fx or {}).get("d")
        if not when:
            continue
        t = dt.datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone(DK)
        if not (now <= t <= now + dt.timedelta(hours=HOURS_AHEAD)):
            continue
        match = c.get("m") or (fx and f"{fx['hn']} – {fx['an']}") or f"Kamp {fid}"
        label = c.get("lab") or mk
        best = b.get("best") or [None, None]
        o, book = (best + [None, None])[:2]
        rows.append({"t": t, "match": match, "label": label, "o": o, "book": book,
                     "est": b.get("est"), "ev": b.get("ev"), "cats": b.get("cats") or [],
                     "rv": b.get("rv"), "rh": b.get("rh")})

    def line(r, cat):
        s = f"{DAYS[r['t'].weekday()]} {r['t']:%H:%M}  {r['match']}\n   {r['label']}"
        if r["o"]:
            s += f" @ {odds(r['o'])}" + (f" ({r['book']})" if r["book"] else "")
        bits = []
        if r["est"] is not None:
            bits.append(f"sandsynlighed {pct(r['est'])}")
        if cat == "value" and r["ev"] is not None:
            bits.append(f"værdi {'+' if r['ev'] >= 0 else ''}{pct(r['ev'])}")
        if bits:
            s += "\n   " + " · ".join(bits)
        return s

    parts = []
    for cat, title, rk in (("value", "💰 VALUE", "rv"), ("hp", "✅ HØJ SANDSYNLIGHED", "rh")):
        L = sorted((r for r in rows if cat in r["cats"]), key=lambda r: (r["t"], r[rk] or 99))
        if L:
            parts.append(title + "\n" + "\n".join(line(r, cat) for r in L))
    n = len(rows)
    if n:
        head = f"Top Trends: {n} {'godt bet' if n == 1 else 'gode bets'} de næste {HOURS_AHEAD} timer"
        body = "\n\n".join(parts)
    else:
        head = "Top Trends: ingen gode bets lige nu"
        body = f"Ingen kampe de næste {HOURS_AHEAD} timer lever op til reglerne. Data er opdateret {now:%d.%m kl. %H:%M}."
    if len(body.encode()) > 3800:  # ntfy-grænse er 4096 bytes
        body = body.encode()[:3700].decode(errors="ignore").rsplit("\n", 1)[0] + "\n… se resten på siden"
    return head, body, n


def main():
    now = dt.datetime.now(DK)
    head, body, n = build(load("good.json", {}), load("cands.json", {}), load("data_af.json", {}), now)
    print(head + "\n\n" + body)
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if "--dry-run" in sys.argv:
        return
    if not topic:
        print("\nNTFY_TOPIC er ikke sat – ingen besked sendt.")
        return
    msg = {"topic": topic, "title": head, "message": body, "click": SITE,
           "tags": ["soccer"], "priority": 4 if n else 2}
    req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(msg).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        print(f"\nBesked sendt ({r.status}).")


if __name__ == "__main__":
    main()
