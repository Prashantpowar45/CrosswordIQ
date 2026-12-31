"""Explainable creator-side feedback controller.

The player agents are stateless. Only these creator parameters persist between rounds.
"""
from dataclasses import dataclass, asdict
from typing import Mapping

TARGET_LOW, TARGET_HIGH = 5, 6
PERSONAS = ("sports_fan", "entertainment_fan", "current_affairs_fan")

@dataclass
class Strategy:
    clue_directness: float = 0.62
    answer_familiarity: float = 0.62
    persona_topic_share: float = 0.55
    revision: int = 0

def update_strategy(strategy: Strategy, scores: Mapping[str, int]):
    changes = []
    for persona in PERSONAS:
        solved = int(scores.get(persona, 0))
        if solved < TARGET_LOW:
            strategy.clue_directness = min(.95, strategy.clue_directness + .06)
            strategy.answer_familiarity = min(.95, strategy.answer_familiarity + .05)
            strategy.persona_topic_share = min(.90, strategy.persona_topic_share + .04)
            changes.append({
                "persona": persona, "observed": solved,
                "decision": "make future clues clearer and select more recognizable, persona-relevant answers",
                "parameter_delta": {"clue_directness": .06, "answer_familiarity": .05, "persona_topic_share": .04}
            })
        elif solved > TARGET_HIGH:
            strategy.clue_directness = max(.25, strategy.clue_directness - .025)
            strategy.answer_familiarity = max(.30, strategy.answer_familiarity - .025)
            changes.append({
                "persona": persona, "observed": solved,
                "decision": "slightly increase future challenge while retaining source-grounded clues",
                "parameter_delta": {"clue_directness": -.025, "answer_familiarity": -.025}
            })
        else:
            changes.append({
                "persona": persona, "observed": solved,
                "decision": "keep difficulty stable; performance is inside the 5–6 target",
                "parameter_delta": {}
            })
    strategy.revision += 1
    return strategy, changes

def strategy_dict(strategy: Strategy):
    return asdict(strategy)

def strategy_from_dict(data):
    allowed = {k: data[k] for k in ("clue_directness", "answer_familiarity", "persona_topic_share", "revision") if k in data}
    return Strategy(**allowed)
