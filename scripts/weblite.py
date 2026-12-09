"""Skriver data_af.web.json: data_af.json uden de dele, siden ikke bruger (API-cache og navneliste for odds).

Siden henter den lille fil først (ca. 40 % mindre på mobilen) og falder tilbage til data_af.json, hvis den mangler.
Scripts i GitHub Actions læser stadig den fulde data_af.json.
Brug: python3 scripts/weblite.py [ind] [ud]
"""
import json
import sys

DROP = ("cache", "bet_names")


def lite(d):
    return {k: v for k, v in d.items() if k not in DROP}


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "data_af.json"
    dst = sys.argv[2] if len(sys.argv) > 2 else "data_af.web.json"
    with open(src, encoding="utf-8") as f:
        d = json.load(f)
    out = json.dumps(lite(d), ensure_ascii=False, separators=(",", ":"))
    with open(dst, "w", encoding="utf-8") as f:
        f.write(out)
    print(f"{dst}: {len(out) // 1024} KB")


if __name__ == "__main__":
    main()
