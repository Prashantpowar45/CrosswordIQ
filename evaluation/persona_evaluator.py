"""Evaluate player guesses against answer key outside the player agent."""
from agents.player_agent import LIMITS

def evaluate_play(puzzle: dict, raw_play: dict) -> dict:
    answer_by_id = {w["id"]: w["answer"] for w in puzzle["words"]}
    solved, streak, attempts = set(), 0, []
    gave_up = False
    for attempt in raw_play["attempts"]:
        if streak >= LIMITS[raw_play["persona"]]:
            gave_up = True
            break
        correct = attempt["guess"].upper() == answer_by_id[attempt["word"]]
        attempts.append({"word": attempt["word"], "guess": attempt["guess"].upper()})
        if correct:
            solved.add(attempt["word"]); streak = 0
        else:
            streak += 1
    gave_up = streak >= LIMITS[raw_play["persona"]]
    return {"persona": raw_play["persona"], "attempts": attempts,
            "gave_up": gave_up, "words_solved": len(solved)}

def attach_plays(puzzle: dict, raw_plays: list[dict]) -> dict:
    puzzle["plays"] = [evaluate_play(puzzle, p) for p in raw_plays]
    return puzzle
