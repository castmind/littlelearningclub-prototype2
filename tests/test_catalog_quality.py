import json
import tempfile
import unittest
from pathlib import Path

from app import ROOT
from playroom import load_content


class CatalogQualityTests(unittest.TestCase):
    def reject_music(self, index, changes, message):
        raw = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
        music = next(game for game in raw["activities"] if game["kind"] == "music")
        music["rounds"][index].update(changes)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "content.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, message):
                load_content(path)

    def test_equal_pitches_are_rejected(self):
        self.reject_music(1, {"notes": [440, 440]}, "pitches must be distinct")

    def test_unbounded_beat_count_is_rejected(self):
        self.reject_music(0, {"beats": 1000000}, "invalid beat count")

    def test_boolean_frequency_is_rejected(self):
        self.reject_music(1, {"notes": [True, 440]}, "playable notes")
