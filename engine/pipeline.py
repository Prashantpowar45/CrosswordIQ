from __future__ import annotations
from pathlib import Path
from datetime import date
from concurrent.futures import ThreadPoolExecutor
import json
from engine.news import load_articles, fetch_newsapi, save_articles
from agents.creator_agent import CreatorAgent
from agents.player_agent import PlayerAgent, LIMITS
from evaluation.persona_evaluator import attach_plays
from learning.feedback_analyzer import summarize_feedback
from learning.adaptive_optimizer import Strategy, update_strategy, strategy_dict, strategy_from_dict
from check_puzzle import check as validate_puzzle

PERSONAS = tuple(LIMITS)


def _validate_before_save(puzzle: dict, label: str):
    """Reject generated puzzles that do not satisfy the assignment validator."""
    errors = validate_puzzle(puzzle)
    if errors:
        details = "; ".join(errors[:8])
        more = f" (and {len(errors) - 8} more)" if len(errors) > 8 else ""
        raise ValueError(f"{label} failed puzzle validation: {details}{more}")


def _write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _player_view(puzzle: dict) -> dict:
    """Create a player-facing puzzle with no filled letters or answer strings."""
    blank_grid = ["".join("#" if cell == "#" else "." for cell in row)
                  for row in puzzle["grid"]]
    visible_words = []
    for word in puzzle["words"]:
        visible = {k: v for k, v in word.items() if k != "answer"}
        visible["answer_length"] = len(word["answer"])
        visible_words.append(visible)
    return {"grid": blank_grid, "words": visible_words,
            "_player_context": puzzle.get("_player_context", {})}


def load_day(day: str, input_dir: str, api_key: str = ""):
    path = Path(input_dir) / f"{day}.json"
    if path.exists():
        return load_articles(path, day)
    if api_key:
        articles = fetch_newsapi(day, api_key)
        save_articles(path, articles)
        return articles
    raise FileNotFoundError(f"No {path}. Add a dated article JSON file or configure NEWSAPI_KEY.")


def _load_days(days, input_dir, api_key):
    """Load the selected dates concurrently; preserve the user's date order."""
    if len(days) == 1:
        return {days[0]: load_day(days[0], input_dir, api_key)}
    with ThreadPoolExecutor(max_workers=min(5, len(days))) as pool:
        futures = {day: pool.submit(load_day, day, input_dir, api_key) for day in days}
        return {day: futures[day].result() for day in days}


def run_training(days: list[str], input_dir="data/news", output_dir="data", api_key="", progress_callback=None):
    if len(days) != 5 or len(set(days)) != 5:
        raise ValueError("Training requires exactly five distinct news dates")
    for day in days:
        parsed = date.fromisoformat(day)
        if parsed > date.today():
            raise ValueError(f"Training date cannot be in the future: {day}")

    # Fetch/cache all five dates together rather than waiting for five
    # sequential NewsAPI requests before the first progress update.
    articles_by_day = _load_days(days, input_dir, api_key)
    strategy = Strategy()
    player = PlayerAgent()
    log = []
    for index, day in enumerate(days, 1):
        articles = articles_by_day[day]
        creator = CreatorAgent(strategy)
        puzzle = creator.create(articles, f"training-{index}", day)
        answer_key = {w["id"]: w["answer"] for w in puzzle["words"]}
        judge = lambda word_id, guess: guess.upper() == answer_key[word_id]
        player_view = _player_view(puzzle)
        raw_plays = [player.play(player_view, persona, index * 101 + i, judge) for i, persona in enumerate(PERSONAS)]
        attach_plays(puzzle, raw_plays)
        puzzle.pop("_player_context", None)
        _validate_before_save(puzzle, f"Training round {index}")
        feedback = summarize_feedback(puzzle)
        before = strategy_dict(strategy)
        strategy, changes = update_strategy(strategy, feedback["scores"])
        entry = {"round": index, "news_date": day, "scores": feedback["scores"],
                 "topic_metrics": feedback["topic_metrics"], "mean_solved": feedback["mean_solved"], "strategy_before": before,
                 "strategy_after": strategy_dict(strategy), "changes": changes}
        log.append(entry)
        _write_json(Path(output_dir) / "puzzles" / f"training-{index}.json", puzzle)
        if progress_callback:
            progress_callback("training", index, 5, day, feedback["scores"])
    _write_json(Path(output_dir) / "logs" / "improvement_log.json", log)
    _write_json(Path(output_dir) / "logs" / "final_strategy.json", strategy_dict(strategy))
    return strategy, log


def run_final(days: list[str], strategy: Strategy, input_dir="data/news", output_dir="data", api_key="", progress_callback=None):
    if len(days) != 3 or len(set(days)) != 3:
        raise ValueError("Final evaluation requires exactly three distinct unseen news dates")
    training_log_path = Path(output_dir) / "logs" / "improvement_log.json"
    if training_log_path.exists():
        trained_days = {row["news_date"] for row in json.loads(training_log_path.read_text(encoding="utf-8"))}
        overlap = trained_days.intersection(days)
        if overlap:
            raise ValueError(f"Final dates must be unseen during training; overlapping dates: {sorted(overlap)}")
    for day in days:
        parsed = date.fromisoformat(day)
        if parsed > date.today():
            raise ValueError(f"Final evaluation date cannot be in the future: {day}")

    articles_by_day = _load_days(days, input_dir, api_key)
    player = PlayerAgent()
    outputs = []
    for index, day in enumerate(days, 1):
        articles = articles_by_day[day]
        puzzle = CreatorAgent(strategy).create(articles, f"final-{index}", day)
        answer_key = {w["id"]: w["answer"] for w in puzzle["words"]}
        judge = lambda word_id, guess: guess.upper() == answer_key[word_id]
        player_view = _player_view(puzzle)
        raw = [player.play(player_view, persona, 900 + index * 17 + i, judge) for i, persona in enumerate(PERSONAS)]
        attach_plays(puzzle, raw)
        puzzle.pop("_player_context", None)
        _validate_before_save(puzzle, f"Final puzzle {index}")
        path = Path(output_dir) / "puzzles" / f"final-{index}.json"
        _write_json(path, puzzle)
        outputs.append(path)
        if progress_callback:
            scores = {play["persona"]: play["words_solved"] for play in puzzle["plays"]}
            progress_callback("final", index, 3, day, scores)
    return outputs
