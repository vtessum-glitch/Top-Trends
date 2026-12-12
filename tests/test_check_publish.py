import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from scripts.check_publish import FILES, REQUIRED, validate


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.start = dt.datetime(2026, 12, 12, 7, tzinfo=dt.timezone.utc)
        self.now = self.start + dt.timedelta(minutes=10)
        self.outcomes = dict.fromkeys(REQUIRED, "success")
        for name, key in FILES.items():
            self.write(name, key, self.now.isoformat())

    def write(self, name, key, value):
        (self.root / name).write_text(json.dumps({key: value}), encoding="utf-8")

    def check(self):
        return validate(self.root, self.start, self.now, self.outcomes)

    def test_valid(self):
        self.assertEqual(self.check(), [])

    def test_failed_analysis(self):
        self.outcomes['DEEP'] = 'failure'
        self.assertTrue(self.check())

    def test_missing_outcome(self):
        del self.outcomes['AF']
        self.assertTrue(self.check())

    def test_stale_analysis(self):
        self.write('good.json', 'generated', (self.start - dt.timedelta(seconds=1)).isoformat())
        self.assertTrue(self.check())

    def test_missing_file(self):
        (self.root / 'good.json').unlink()
        self.assertTrue(self.check())

    def test_naive_timestamp(self):
        self.write('good.json', 'generated', '2026-12-12T07:01:00')
        self.assertTrue(self.check())

    def test_future_timestamp(self):
        self.write('good.json', 'generated', (self.now + dt.timedelta(seconds=1)).isoformat())
        self.assertTrue(self.check())

    def test_invalid_json(self):
        (self.root / 'good.json').write_text('{', encoding='utf-8')
        self.assertTrue(self.check())

    def test_stale_lite_file(self):
        self.write('data_af.web.json', 'generated', self.start.isoformat())
        self.assertTrue(self.check())

    def test_matching_lite_file(self):
        self.write('data_af.web.json', 'generated', self.now.isoformat())
        self.assertEqual(self.check(), [])
