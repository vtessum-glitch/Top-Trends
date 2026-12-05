"""Sidste trin i den timevise kørsel: får kørslen til at fejle (rød i GitHub Actions + mail)
hvis et trin fejlede, eller hvis de vigtige datafiler ikke er blevet opdateret for nylig.

Trinnenes udfald kommer ind som miljøvariabler STEP_<navn>=success|failure|skipped.
Maks. alder kan ændres med MAX_AGE_HOURS (standard 20, da data opdateres to gange om dagen)."""
import datetime as dt
import json
import os
import sys

MAX_AGE = dt.timedelta(hours=float(os.environ.get("MAX_AGE_HOURS", "20")))
FILES = [  # (fil, felt med tidsstempel)
    ("data_af.json", "generated"),
    ("data.json", "generated"),
    ("good.json", "generated"),
    ("history.json", "updated"),
]

now = dt.datetime.now(dt.timezone.utc)
errors, warnings, rows = [], [], []

for key, val in sorted(os.environ.items()):
    if key.startswith("STEP_") and val == "failure":
        errors.append(f"Trinnet '{key[5:].lower()}' fejlede – se loggen for det trin.")

for name, field in FILES:
    try:
        with open(name, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        errors.append(f"{name} kunne ikke læses: {e}")
        rows.append((name, "–", "kan ikke læses"))
        continue
    raw = d.get(field)
    try:
        t = dt.datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        errors.append(f"{name} mangler et gyldigt '{field}'-tidsstempel.")
        rows.append((name, str(raw), "intet tidsstempel"))
        continue
    age = now - t
    hours = age.total_seconds() / 3600
    if age > MAX_AGE:
        errors.append(f"{name} er ikke opdateret i {hours:.1f} timer (sidst {raw}).")
    rows.append((name, raw, f"{hours:.1f} t" + (" ⚠️" if age > MAX_AGE else "")))
    errs = d.get("errors")
    if errs:
        warnings.append(f"{name}: {len(errs)} fejl fra API'et, fx: {str(errs[0])[:200]}")

for w in warnings:
    print(f"::warning::{w}")
for e in errors:
    print(f"::error::{e}")

summary = os.environ.get("GITHUB_STEP_SUMMARY")
if summary:
    with open(summary, "a", encoding="utf-8") as f:
        f.write("## Datatjek\n\n| Fil | Opdateret | Alder |\n|---|---|---|\n")
        for r in rows:
            f.write(f"| {r[0]} | {r[1]} | {r[2]} |\n")
        if errors or warnings:
            f.write("\n" + "\n".join(f"- ❌ {e}" for e in errors) + "\n" + "\n".join(f"- ⚠️ {w}" for w in warnings) + "\n")
        else:
            f.write("\nAlt ser fint ud.\n")

print("Alt ser fint ud." if not errors else f"{len(errors)} problem(er) fundet.")
sys.exit(1 if errors else 0)
