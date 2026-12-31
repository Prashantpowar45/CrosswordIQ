from __future__ import annotations
import argparse, json, os
from pathlib import Path
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from engine.pipeline import run_training, run_final
from learning.adaptive_optimizer import Strategy, strategy_from_dict
from check_puzzle import check

def main():
    parser = argparse.ArgumentParser(description="CrosswordIQ autonomous news crossword engine")
    sub = parser.add_subparsers(dest="command", required=True)
    train = sub.add_parser("train", help="Run five autonomous training rounds")
    train.add_argument("--days", nargs=5, required=True, help="Five distinct YYYY-MM-DD dates")
    train.add_argument("--input-dir", default="data/news")
    train.add_argument("--output-dir", default="data")
    final = sub.add_parser("final", help="Generate three final puzzles using learned strategy")
    final.add_argument("--days", nargs=3, required=True, help="Three unseen YYYY-MM-DD dates")
    final.add_argument("--input-dir", default="data/news")
    final.add_argument("--output-dir", default="data")
    validate = sub.add_parser("validate", help="Run official validator on puzzle JSON files")
    validate.add_argument("files", nargs="+")
    args = parser.parse_args()
    if args.command == "train":
        strategy, log = run_training(args.days, args.input_dir, args.output_dir, os.getenv("NEWSAPI_KEY", ""))
        print(json.dumps({"completed_rounds": len(log), "learned_strategy": strategy.__dict__}, indent=2))
    elif args.command == "final":
        learned_path = Path(args.output_dir) / "logs" / "final_strategy.json"
        if not learned_path.exists():
            raise SystemExit("No learned strategy found. Run the five-round training command first.")
        strategy = strategy_from_dict(json.loads(learned_path.read_text()))
        paths = run_final(args.days, strategy, args.input_dir, args.output_dir, os.getenv("NEWSAPI_KEY", ""))
        errors = []
        for p in paths:
            e = check(json.loads(p.read_text(encoding="utf-8")))
            print(("PASS " if not e else "FAIL ") + str(p))
            errors.extend(e)
            for line in e: print("  -", line)
        if errors: raise SystemExit(1)
    else:
        failed = False
        for name in args.files:
            e = check(json.loads(Path(name).read_text(encoding="utf-8")))
            print(("PASS " if not e else "FAIL ") + name)
            for line in e: print("  -", line)
            failed |= bool(e)
        raise SystemExit(1 if failed else 0)

if __name__ == "__main__":
    main()
