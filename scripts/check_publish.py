"""Kontrollér en opdatering, inden nogen data offentliggøres."""
import datetime as dt
import json
import os
from pathlib import Path

FILES = {"data_af.json": "generated", "data.json": "generated",
         "good.json": "generated", "history.json": "updated"}
REQUIRED = ("FD", "AF", "CALIB", "KORTKALIB", "DEEP", "LOG_PICKS", "HISTORY", "TRACKER")


def timestamp(raw):
    value = dt.datetime.fromisoformat(raw)
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("tidszone mangler")
    return value


def validate(root, started, now, outcomes):
    errors = []
    for key in REQUIRED:
        if outcomes.get(key) != "success":
            errors.append(f"Trinnet {key} lykkedes ikke: {outcomes.get(key, 'mangler')}")
    for name, field in FILES.items():
        try:
            data = json.loads((root / name).read_text(encoding="utf-8"))
            t = timestamp(data[field])
            if not started <= t <= now:
                errors.append(f"{name} tilhører ikke denne kørsel: {t.isoformat()}")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            errors.append(f"{name}: {exc}")
    lite = root / "data_af.web.json"
    if lite.exists():
        try:
            full = json.loads((root / "data_af.json").read_text(encoding="utf-8"))
            small = json.loads(lite.read_text(encoding="utf-8"))
            if small["generated"] != full["generated"]:
                errors.append("Den lille datafil og den fulde datafil er ikke fra samme runde.")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            errors.append(f"Lille datafil: {exc}")
    return errors


def main():
    try:
        started = timestamp(os.environ["RUN_STARTED"])
    except (KeyError, ValueError, TypeError) as exc:
        print(f"::error::Ugyldig starttid: {exc}")
        return 1
    errors = validate(Path('.'), started, dt.datetime.now(dt.timezone.utc),
                      {key: os.environ.get(f"STEP_{key}") for key in REQUIRED})
    for error in errors:
        print(f"::error::{error}")
    if not errors:
        print("Data godkendt til offentliggørelse.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
