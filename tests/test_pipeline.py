import json, tempfile, unittest
from pathlib import Path
from engine.pipeline import run_final
from learning.adaptive_optimizer import Strategy

class PipelineTests(unittest.TestCase):
    def test_final_rejects_training_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            logs = Path(tmp) / "logs"
            logs.mkdir()
            (logs / "improvement_log.json").write_text(json.dumps([
                {"news_date": "2026-12-20"}, {"news_date": "2026-12-21"}
            ]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unseen during training"):
                run_final(["2026-12-20", "2026-12-22", "2026-12-23"], Strategy(),
                          input_dir=tmp, output_dir=tmp)

if __name__ == "__main__": unittest.main()
