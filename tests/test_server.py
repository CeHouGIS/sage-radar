import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app import server


class ObservatoryApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_db = server.DB_PATH
        server.DB_PATH = Path(self.temp.name) / "test.sqlite3"
        server.init_db()
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.http.server_port}"

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=2)
        server.DB_PATH = self.original_db
        self.temp.cleanup()

    def request(self, path, method="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(self.base + path, data=data, method=method, headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=3) as response:
            return json.loads(response.read())

    def test_empty_database_reports_zero_real_papers(self):
        result = self.request("/api/dashboard")
        self.assertEqual(result["papers_total"], 0)
        self.assertEqual(result["papers_today"], 0)
        self.assertEqual(result["top_papers"], [])

    def test_settings_and_roadmap_persist(self):
        settings = server.DEFAULT_SETTINGS | {"daily_time": "09:15"}
        self.request("/api/settings", "PUT", settings)
        self.assertEqual(self.request("/api/settings")["daily_time"], "09:15")
        roadmap = self.request("/api/roadmap")
        roadmap[0]["title"] = "测试阶段"
        self.request("/api/roadmap", "PUT", roadmap)
        self.assertEqual(self.request("/api/roadmap")[0]["title"], "测试阶段")

    def test_paper_favorite_and_read_state_are_saved(self):
        with server.connect() as db:
            db.execute("INSERT INTO papers(id,title,authors,abstract,published,updated,primary_category,categories,pdf_url,abs_url,score) VALUES(?,?,?,?,?,?,?,?,?,?,?)", ("2601.01234", "Spatial reasoning test", "[]", "A verified test abstract", "2026-12-19T00:00:00Z", "2026-12-19T00:00:00Z", "cs.AI", '["cs.AI"]', "https://arxiv.org/pdf/2601.01234", "https://arxiv.org/abs/2601.01234", 75))
        result = self.request("/api/papers/2601.01234", "PATCH", {"favorite": True, "read_status": "read", "note": "Review methods"})
        self.assertTrue(result["favorite"])
        self.assertEqual(result["read_status"], "read")
        self.assertEqual(result["note"], "Review methods")
        filtered = self.request("/api/papers?favorite=1")
        self.assertEqual([x["id"] for x in filtered["papers"]], ["2601.01234"])

    def test_score_uses_user_configured_dimension_weights(self):
        text = "an open-source dataset is available"
        balanced = {"vision": 50, "project": 0, "method": 0, "novelty": 0, "reproducibility": 50, "venue": 0}
        only_vision = balanced | {"reproducibility": 0}
        self.assertGreater(server.relevance(text, "", balanced), server.relevance(text, "", only_vision))

    def test_paper_export_is_json_download(self):
        req = Request(self.base + "/api/export")
        with urlopen(req, timeout=3) as response:
            self.assertIn("attachment", response.headers["Content-Disposition"])
            self.assertEqual(json.loads(response.read()), [])

    def test_venue_registry_covers_requested_groups(self):
        result = self.request("/api/venues")
        self.assertEqual(result["groups"], ["IEEE", "计算机 A 类会议", "Nature 及子刊", "Science", "PNAS"])
        names = {venue["name"] for venue in result["venues"]}
        self.assertTrue({"IEEE TPAMI", "CVPR", "Nature Machine Intelligence", "Science", "PNAS"}.issubset(names))

    def test_crossref_item_is_normalized_without_inventing_abstract(self):
        venue = server.venue_by_id("nature-mi")
        paper = server.crossref_paper({"DOI": "10.1000/example", "title": ["Spatial representation"], "author": [{"given": "Ada", "family": "Lovelace"}], "published": {"date-parts": [[2026, 3, 4]]}, "URL": "https://doi.org/10.1000/example"}, venue)
        self.assertEqual(paper["authors"], ["Ada Lovelace"])
        self.assertEqual(paper["abstract"], "")
        self.assertEqual(paper["venue"], "Nature Machine Intelligence")
        self.assertEqual(paper["published"], "2026-03-04")


if __name__ == "__main__":
    unittest.main()
