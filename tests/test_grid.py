import unittest
from engine.grid import build_grid

class GridTests(unittest.TestCase):
    def test_builds_eight_connected_entries(self):
        words = ["STONE", "ONES", "TEN", "NOTE", "TONE", "NEST", "SENT", "TOES"]
        grid = build_grid(words)
        self.assertEqual(len(grid.rows()), 9)
        self.assertEqual(len(grid.entries()), 8)
        self.assertEqual(sorted(e["answer"] for e in grid.entries()), sorted(words))

if __name__ == "__main__": unittest.main()
