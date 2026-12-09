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
            env = dict(os.environ, TT_NOW="2026-12-05T22:31:57Z")
            subprocess.run(["node", os.path.join(ROOT, "scripts", "cands.mjs"), ".", "cands.json"], cwd=tmp, env=env, check=True,
                           capture_output=True)
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "deep.py"), "all", "cands.json", "deep_all.json"],
                               cwd=tmp, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            good = json.load(open(os.path.join(tmp, "good.json"), encoding="utf-8"))
            self.assertTrue(good["bets"], "good.json er tom")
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


if __name__ == "__main__":
    unittest.main()
