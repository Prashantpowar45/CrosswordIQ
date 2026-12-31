from collections import defaultdict

def summarize_feedback(puzzle: dict) -> dict:
    scores = {p["persona"]: p["words_solved"] for p in puzzle["plays"]}
    by_topic = defaultdict(lambda: {"attempted": 0, "solved": 0})
    answers = {w["id"]: w for w in puzzle["words"]}
    for play in puzzle["plays"]:
        for a in play["attempts"]:
            item = by_topic[answers[a["word"]]["topic"]]
            item["attempted"] += 1
            if a["guess"] == answers[a["word"]]["answer"]:
                item["solved"] += 1
    return {"scores": scores, "topic_metrics": dict(by_topic),
            "target_band": [5, 6], "mean_solved": sum(scores.values()) / max(1, len(scores))}
