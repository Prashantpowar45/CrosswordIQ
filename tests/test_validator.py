import json, unittest
from pathlib import Path
from check_puzzle import check

class ValidatorTests(unittest.TestCase):
    def test_official_sample_passes(self):
        sample = json.loads(Path("data/sample_puzzle.json").read_text(encoding="utf-8"))
        self.assertEqual(check(sample), [])

if __name__ == "__main__": unittest.main()
