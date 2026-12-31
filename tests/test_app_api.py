import json
import tempfile
import unittest
from pathlib import Path

import app as crossword_app


class CrosswordApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_dir = crossword_app.PUZZLE_DIR
        crossword_app.PUZZLE_DIR = Path(self.temp_dir.name)
        puzzle = {
            "puzzle_id": "daily",
            "news_date": "2026-12-30",
            "grid": [
                "CAT######",
                "#########",
                "#########",
                "#########",
                "#########",
                "#########",
                "#########",
                "#########",
                "#########"
            ],
            "words": [
                {
                    "id": "1A",
                    "direction": "across",
                    "row": 1,
                    "col": 1,
                    "answer": "CAT",
                    "clue": "Common household pet"
                }
            ]
        }
        (crossword_app.PUZZLE_DIR / "daily.json").write_text(
            json.dumps(puzzle), encoding="utf-8"
        )
        self.client = crossword_app.app.test_client()

    def tearDown(self):
        crossword_app.PUZZLE_DIR = self.original_dir
        self.temp_dir.cleanup()

    def test_puzzle_list_includes_dates(self):
        response = self.client.get("/api/puzzles")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["puzzles"][0]["date"], "2026-12-30")

    def test_puzzle_detail_masks_answers(self):
        response = self.client.get("/api/puzzles/daily")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertNotIn("answer", payload["words"][0])
        self.assertEqual(payload["words"][0]["length"], 3)
        self.assertEqual(payload["grid"][0][0], ".")

    def test_answer_check_is_case_insensitive(self):
        response = self.client.post(
            "/api/check-answer",
            json={"puzzle_id": "daily", "word_id": "1A", "guess": "cat"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["correct"])

    def test_wrong_answer_is_rejected(self):
        response = self.client.post(
            "/api/check-answer",
            json={"puzzle_id": "daily", "word_id": "1A", "guess": "DOG"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()["correct"])

    def test_invalid_puzzle_path_is_rejected(self):
        response = self.client.get("/api/puzzles/../app")
        self.assertIn(response.status_code, (400, 404))


if __name__ == "__main__":
    unittest.main()
