import unittest
from agents.player_agent import PlayerAgent, LIMITS
from engine.pipeline import _player_view

class PlayerTests(unittest.TestCase):
    def test_player_view_masks_filled_grid_and_answer(self):
        puzzle = {"grid": ["ABC######"] + ["#########"] * 8,
                  "words": [{"id": "1A", "answer": "ABC", "direction": "across",
                             "row": 1, "col": 1, "clue": "A clue", "topic": "other",
                             "source": {"title": "Headline", "url": "https://example.org"}}]}
        view = _player_view(puzzle)
        self.assertEqual(view["grid"][0], "...######")
        self.assertNotIn("ABC", str(view))
        self.assertEqual(view["words"][0]["direction"], "across")
        self.assertEqual(view["words"][0]["answer_length"], 3)

    def test_player_stops_at_persona_miss_limit(self):
        words = []
        for i in range(8):
            words.append({
                "id": f"{i+1}A", "answer_length": 5, "clue": "A clue without the answer",
                "topic": "other", "source": {"title": "A headline", "url": "https://example.org/a"}
            })
        puzzle = {"grid": ["#########"] * 9, "words": words, "_player_context": {}}
        for persona, limit in LIMITS.items():
            play = PlayerAgent().play(puzzle, persona, judge=lambda _id, _guess: False)
            self.assertEqual(len(play["attempts"]), limit)
            self.assertTrue(all("answer" not in a for a in play["attempts"]))

if __name__ == "__main__": unittest.main()
