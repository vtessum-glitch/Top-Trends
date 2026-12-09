"""Tests af Python-scripts i GitHub Actions. Kør: python3 -m unittest discover -s tests -p 'test_*.py'"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import gate  # noqa: E402

UTC = dt.timezone.utc


def t(s):
    return dt.datetime.fromisoformat(s)


class Gate(unittest.TestCase):
    def test_runder(self):
        # Vintertid: dansk tid = UTC+1. Formiddagsrunden starter 7:00 UTC, eftermiddagsrunden 13:00 UTC.
        cases = [
            ("2026-12-08T19:33:04+00:00", "2026-12-09T06:30:00+00:00", False),  # før formiddagsrunden
            ("2026-12-08T19:33:04+00:00", "2026-12-09T07:07:00+00:00", True),   # formiddagsrunden er begyndt
            ("2026-12-09T07:10:00+00:00", "2026-12-09T08:37:00+00:00", False),  # allerede hentet i runden
            ("2026-12-09T07:10:00+00:00", "2026-12-09T13:07:00+00:00", True),   # eftermiddagsrunden
            ("2026-12-08T19:33:04+00:00", "2026-12-09T15:47:00+00:00", True),   # formiddagen blev sprunget over: indhent nu
            ("2026-12-09T13:20:00+00:00", "2026-12-09T22:47:00+00:00", False),  # om aftenen: intet nyt
            ("2026-06-10T05:50:00+00:00", "2026-06-10T06:07:00+00:00", True),   # sommertid: 8:00 dansk = 6:00 UTC
        ]
        for last, now, want in cases:
            self.assertEqual(gate.should_run(t(last), t(now)), want, (last, now))
        self.assertTrue(gate.should_run(None, t("2026-12-09T03:00:00+00:00")))


class Deep(unittest.TestCase):
    def test_deep_korer_uden_fejl_og_skriver_good_json(self):
        tmp = tempfile.mkdtemp()
        try:
            for f in ("data_af.json", "data.json"):
                shutil.copy(os.path.join(HERE, "fixtures", f), tmp)
            with open(os.path.join(tmp, "calibration.json"), "w") as fh:
                json.dump({"fit": {"streak": {"a": 0.2775, "b": 0.5761}, "dixon_coles": {"a": 0.2621, "b": 0.596}}}, fh)
            env = dict(os.environ, TT_NOW="2026-12-05T22:31:57Z")
            subprocess.run(["node", os.path.join(ROOT, "scripts", "cands.mjs"), ".", "cands.json"], cwd=tmp, env=env, check=True,
                           capture_output=True)
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "deep.py"), "all", "cands.json", "deep_all.json"],
                               cwd=tmp, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(tmp, "good.json"), encoding="utf-8") as fh:
                good = json.load(fh)
            self.assertTrue(good["bets"], "good.json er tom")
            # Hjørne-/kortspil: streaken krympes mod markedets basisrate, ikke mod målmarkedernes ~64 %
            with open(os.path.join(tmp, "cands.json"), encoding="utf-8") as fh:
                base = {(c["fid"], c["mk"]): c["base"] for c in json.load(fh)["wide"] if "base" in c}
            with open(os.path.join(tmp, "deep_all.json"), encoding="utf-8") as fh:
                rows = json.load(fh)
            rows = rows if isinstance(rows, list) else rows.get("all") or []
            hk = [z for z in rows if z["mk"][:2] in ("co", "cu", "ko", "ku", "hc", "ac") and z.get("p_site") is not None]
            self.assertTrue(hk)
            for z in hk:
                b = base[(z["fid"], z["mk"])]
                self.assertAlmostEqual(z["p_site_cal"], b + 0.5761 * (z["p_site"] - b), delta=0.002)
            for k, v in good["bets"].items():
                self.assertTrue(set(v["cats"]) <= {"value", "hp"}, k)
                if "value" in v["cats"]:
                    self.assertGreaterEqual(v["ev"], 0.03, k)
        finally:
            shutil.rmtree(tmp)




class Pokaler(unittest.TestCase):
    def test_smaa_pokaler_udelukkes(self):
        import fetch_af
        ja = ["Coppa Italia", "FA Cup", "DFB Pokal", "Copa del Rey", "KNVB Beker", "League Cup", "Coupe de France"]
        nej = ["Coppa Italia Serie D", "EFL Trophy", "FA Trophy", "Landespokal Bayern", "Coppa Italia Primavera"]
        for n in ja:
            self.assertTrue(fetch_af.wanted({"id": 0, "country": "Italy", "name": n}), n)
        for n in nej:
            self.assertFalse(fetch_af.wanted({"id": 0, "country": "Italy", "name": n}), n)




def kamp(hg, ag, stats=None, events=None):
    return {"score": {"fulltime": {"home": hg, "away": ag}}, "teams": {"home": {"id": 1}, "away": {"id": 2}},
            "statistics": stats or [], "events": events or []}


def hold_stats(tid, corners, gule, roede):
    return {"team": {"id": tid}, "statistics": [{"type": "Corner Kicks", "value": corners},
                                                 {"type": "Yellow Cards", "value": gule}, {"type": "Red Cards", "value": roede}]}


class Afgoerelse(unittest.TestCase):
    def test_maallinjer_og_resultat(self):
        import history
        k = kamp(2, 2)
        forvent = {"o35": True, "u35": False, "o45": False, "u45": True, "o05": True, "u15": False, "o15": True,
                   "btts": True, "bttsn": False, "wx": True, "w1": False, "1x": True, "x2": True, "u4.0": None, "o3.0": True}
        for mk, v in forvent.items():
            self.assertEqual(history.settle(mk, k, {}), v, mk)

    def test_hjoerne_og_kort(self):
        import history
        k = kamp(1, 0, [hold_stats(2, 4, 2, 0), hold_stats(1, 6, 1, 1)])  # udeholdet står først i API-svaret
        self.assertTrue(history.settle("co9.5", k, {}))       # 10 hjørnespark
        self.assertIsNone(history.settle("cu10", k, {}))      # hel linje ramt = push
        self.assertTrue(history.settle("hco5.5", k, {}))      # hjemme 6
        self.assertFalse(history.settle("aco4.5", k, {}))     # ude 4
        self.assertTrue(history.settle("ko3.5", k, {}))       # 2+1+1 = 4 kort
        self.assertIsNone(history.settle("ko4.5", kamp(None, None), {}))

    def test_foerste_maalscorer(self):
        import history
        ev = [{"type": "Goal", "detail": "Normal Goal", "time": {"elapsed": 70}, "team": {"id": 2}},
              {"type": "Goal", "detail": "Missed Penalty", "time": {"elapsed": 10}, "team": {"id": 1}},
              {"type": "Goal", "detail": "Normal Goal", "time": {"elapsed": 45, "extra": 2}, "team": {"id": 1}}]
        k = kamp(1, 1, events=ev)
        self.assertTrue(history.settle("hf", k, {}))
        self.assertFalse(history.settle("af", k, {}))


class Odds(unittest.TestCase):
    def test_parse_odds(self):
        import fetch_af
        bets = [{"name": "Goals Over/Under", "values": [{"value": "Over 3.5", "odd": "2.20"}, {"value": "Under 3.5", "odd": "1.67"},
                                                         {"value": "Over 1.5", "odd": "1.14"}]},
                {"name": "Both Teams Score", "values": [{"value": "Yes", "odd": "1.44"}, {"value": "No", "odd": "2.62"}]},
                {"name": "Double Chance", "values": [{"value": "Home/Draw", "odd": "1.7"}, {"value": "Home/Away", "odd": "1.3"}]},
                {"name": "Corners Over Under", "values": [{"value": "Over 10.5", "odd": "1.95"}]},
                {"name": "Home Corners Over/Under", "values": [{"value": "Under 4.5", "odd": "2.1"}]},
                {"name": "Cards Over/Under", "values": [{"value": "Under 4.5", "odd": "1.62"}]},
                {"name": "Total - Away", "values": [{"value": "Over 1.5", "odd": "1.67"}, {"value": "Over 2.5", "odd": "4"}]},
                {"name": "Match Winner", "values": [{"value": "Draw", "odd": "3.7"}, {"value": "Home", "odd": "x"}]},
                {"name": "Goals Over/Under", "values": [{"value": "Over 3.5", "odd": "9.9"}]}]  # dublet: første vinder
        m = fetch_af.parse_odds(bets)
        self.assertEqual(m, {"o35": 2.2, "u35": 1.67, "o15": 1.14, "btts": 1.44, "bttsn": 2.62, "1x": 1.7, "co10.5": 1.95,
                             "hcu4.5": 2.1, "ku4.5": 1.62, "a15": 1.67, "wx": 3.7})




class Weblite(unittest.TestCase):
    def test_fjerner_kun_ubrugte_dele(self):
        import weblite
        d = {"generated": "x", "fixtures": [1], "odds": {"1": {}}, "cache": {"a": 1}, "bet_names": ["b"]}
        self.assertEqual(weblite.lite(d), {"generated": "x", "fixtures": [1], "odds": {"1": {}}})




class Margin(unittest.TestCase):
    def test_shin_som_engine(self):
        # deep.py kører ved import, så funktionen hentes ud af kildekoden
        src = open(os.path.join(ROOT, "scripts", "deep.py"), encoding="utf-8").read()
        start = src.index("def shin(")
        ns = {"math": __import__("math")}
        exec(src[start:src.index("\ndef novig(")], ns)
        p = ns["shin"]([1.25, 4.2])
        m = 1 / 1.25 + 1 / 4.2 - 1
        self.assertAlmostEqual(sum(p), 1, places=9)
        self.assertAlmostEqual(p[0], 1 / 1.25 - m / 2, places=6)
        q = ns["shin"]([2.1, 3.4, 3.6])
        self.assertAlmostEqual(sum(q), 1, places=9)
        out = subprocess.run(["node", "-e", "console.log(JSON.stringify(require('./engine.js').shin([2.1,3.4,3.6])))"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
        for a, b in zip(q, json.loads(out)):
            self.assertAlmostEqual(a, b, places=9)


if __name__ == "__main__":
    unittest.main()
