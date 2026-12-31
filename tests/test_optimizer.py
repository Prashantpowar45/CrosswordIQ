import unittest
from learning.adaptive_optimizer import Strategy, update_strategy

class OptimizerTests(unittest.TestCase):
    def test_hard_persona_gets_more_support(self):
        s = Strategy()
        before = s.clue_directness
        s, changes = update_strategy(s, {"sports_fan": 3, "entertainment_fan": 5, "current_affairs_fan": 6})
        self.assertGreater(s.clue_directness, before)
        self.assertEqual(s.revision, 1)
        self.assertEqual(len(changes), 3)
        self.assertGreater(s.persona_topic_share, .55)

    def test_easy_persona_gets_slightly_harder(self):
        s = Strategy()
        before = s.answer_familiarity
        s, _ = update_strategy(s, {"sports_fan": 7, "entertainment_fan": 5, "current_affairs_fan": 6})
        self.assertLess(s.answer_familiarity, before)

if __name__ == "__main__": unittest.main()
