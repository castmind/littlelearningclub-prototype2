import json
import re
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from app import ROOT, ClubServer, build_resources
from playroom import build_views, load_content, sample_stroke


class CatalogTests(unittest.TestCase):
    def test_invalid_answer_identifies_its_round(self):
        catalog = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
        catalog["activities"][0]["rounds"][0]["answer"] = -1
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "content.json"
            path.write_text(json.dumps(catalog), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Sound Safari, round 1"):
                load_content(path)

    def test_trace_sampling_preserves_corners_and_direction(self):
        points = sample_stroke([[0, 0], [0, 8], [4, 8]])
        self.assertEqual(points, [[0, 0], [0, 4], [0, 8], [4, 8]])

    def test_stationary_tracing_stroke_is_rejected(self):
        raw = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
        trace = next(game for game in raw["activities"] if game["kind"] == "trace")
        trace["rounds"][0]["strokes"] = [[[45, 45], [45, 45]]]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "content.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "a stroke must cover a distance"):
                load_content(path)


class PlayroomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_content(ROOT / "content.json")
        cls.views = build_views(cls.catalog)

    def test_every_bundled_recording_has_a_catalog_entry(self):
        shipped = {file.relative_to(ROOT).as_posix() for file in (ROOT / "audio").glob("*.mp3")}
        self.assertEqual(shipped, set(self.catalog.narration.values()))

    def test_controls_lead_to_existing_views(self):
        for path, view in self.views.items():
            with self.subTest(path=path):
                for destination in re.findall(r'data-view="([^"]+)"', view.html):
                    self.assertIn(destination, self.views)
                if view.interaction:
                    for key in ("reset", "finish"):
                        if key in view.interaction:
                            self.assertIn(view.interaction[key], self.views)
                if view.audio and view.audio.clip:
                    self.assertTrue((ROOT / view.audio.clip).is_file())

    def test_all_choice_rounds_offer_the_expected_feedback(self):
        for game in self.catalog.activities:
            for index, entry in enumerate(game.rounds):
                for choice in range(len(entry.get("options", entry.get("notes", [])))):
                    path = f"{game.id}/{index}/choice/{choice}"
                    with self.subTest(path=path):
                        view = self.views[path]
                        if choice == entry["answer"]:
                            self.assertEqual(view.focus, ".next")
                            self.assertIn(" disabled", view.html)
                        else:
                            self.assertNotIn('class="next"', view.html)
                            self.assertEqual(view.feedback, entry.get("hint", self.catalog.lines["retry"]))

    def test_spanish_word_replay_uses_the_selected_language(self):
        for index in range(5):
            word = self.views[f"spanish/{index}"].prompt
            self.assertEqual(word.language, "es-MX")
            self.assertTrue(word.clip or word.text)

    def test_trace_and_drum_rounds_require_completion(self):
        for path in ("trace/0", "trace/1", "trace/2", "trace/3", "music/0", "music/3"):
            with self.subTest(path=path):
                self.assertNotIn('class="next"', self.views[path].html)
                complete = self.views[self.views[path].interaction["finish"]]
                self.assertIn('class="next"', complete.html)
                self.assertTrue(complete.feedback)


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resources = build_resources()
        cls.server = ClubServer(("127.0.0.1", 0), cls.resources)
        cls.addClassCleanup(cls.server.server_close)
        worker = Thread(target=cls.server.serve_forever, daemon=True)
        worker.start()
        cls.addClassCleanup(worker.join)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, method, path):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path)
            response = connection.getresponse()
            return response.status, response.headers, response.read()
        finally:
            connection.close()

    def test_offline_snapshot_matches_server_views_and_audio(self):
        status, _, body = self.request("GET", "/api/offline")
        self.assertEqual(status, 200)
        snapshot = json.loads(body)
        for path, view in snapshot["views"].items():
            self.assertEqual(json.loads(self.resources[f"/api/view/{path}"][1]), view)
        for clip in snapshot["audio"]:
            self.assertEqual(self.resources[f"/{clip}"][0], "audio/mpeg")

    def test_http_entry_points_and_unknown_paths(self):
        status, headers, body = self.request("HEAD", "/")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"")
        self.assertEqual(int(headers["Content-Length"]), len(self.resources["/"][1]))
        self.assertEqual(self.request("GET", "/api/view/music/0")[0], 200)
        self.assertEqual(self.request("GET", "/api/view/unknown")[0], 404)
