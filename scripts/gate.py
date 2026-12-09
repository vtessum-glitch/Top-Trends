"""Skal den planlagte opdatering køre nu? Bruges af jobbet «gate» i .github/workflows/update-data.yml.

Der opdateres to gange om dagen (Viktors valg 5. dec. 2026): en formiddagsrunde fra kl. 8 og en eftermiddagsrunde fra kl. 14
dansk tid. GitHub starter planlagte kørsler sent eller slet ikke, så workflowet forsøger hver halve time, og her afgøres det,
om den seneste runde allerede er kørt. Er en runde blevet sprunget over, indhentes den ved næste forsøg.

Brug: python3 scripts/gate.py [data_af.json]  → skriver run=true|false til $GITHUB_OUTPUT (og til skærmen).
Kørsler, der ikke er planlagte (push, manuel start), kører altid.
"""
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

DK = ZoneInfo("Europe/Copenhagen")
ROUNDS = (8, 14)  # klokkeslæt (dansk tid), hvor en ny runde begynder


def round_start(now):
    """Starttidspunktet for den seneste runde, der er begyndt (dansk tid)."""
    local = now.astimezone(DK)
    for h in sorted(ROUNDS, reverse=True):
        start = local.replace(hour=h, minute=0, second=0, microsecond=0)
        if local >= start:
            return start
    prev = local - dt.timedelta(days=1)
    return prev.replace(hour=max(ROUNDS), minute=0, second=0, microsecond=0)


def should_run(last, now):
    """last: hvornår data sidst blev hentet (eller None). Kør, hvis det var før den seneste rundes start."""
    if last is None:
        return True
    return last < round_start(now)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "data_af.json"
    now = dt.datetime.now(dt.timezone.utc)
    run = True
    if os.environ.get("EVENT", "schedule") == "schedule":
        try:
            last = dt.datetime.fromisoformat(json.load(open(path, encoding="utf-8"))["generated"])
        except Exception as e:  # mangler filen, så hent
            print("Kunne ikke læse", path, e)
            last = None
        run = should_run(last, now)
        print(f"Seneste runde startede {round_start(now).isoformat()}, data hentet {last.isoformat() if last else '–'}: "
              + ("kører opdateringen." if run else "allerede hentet i denne runde – springer over."))
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"run={'true' if run else 'false'}\n")
    else:
        print(f"run={'true' if run else 'false'}")


if __name__ == "__main__":
    main()
