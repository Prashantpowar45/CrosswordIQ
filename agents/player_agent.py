"""Stateless persona player simulation.

The player sees the puzzle grid and clues, plus full article text only for its
assigned topic. It never receives answer strings or answer-key comparisons.
"""
from __future__ import annotations
import os, re, random

LIMITS = {"sports_fan": 3, "entertainment_fan": 4, "current_affairs_fan": 6}
TOPIC_ACCESS = {
    "sports_fan": {"sports"},
    "entertainment_fan": {"entertainment"},
    "current_affairs_fan": {"current_affairs"}
}

def _context_for(word, persona, private_context):
    ctx = private_context.get(word["id"], {})
    headline = word["source"]["title"]
    if word["topic"] in TOPIC_ACCESS[persona]:
        return " ".join(x for x in (headline, ctx.get("description", ""), ctx.get("content", "")) if x)
    return headline

def _baseline_guess(clue, context, length):
    """Choose a length-compatible source term using clue/context lexical overlap.

    This is deliberately a small, deterministic retrieval baseline rather than
    an answer-key lookup. If the evidence does not support a candidate, pass.
    """
    clue_terms = set(re.findall(r"[a-z]{3,}", clue.lower()))
    tokens = re.findall(r"[A-Za-z][A-Za-z'-]{2,}", context)
    ranked = []
    for index, token in enumerate(tokens):
        candidate = re.sub(r"[^A-Z]", "", token.upper())
        if len(candidate) != length:
            continue
        term = token.lower()
        # Reward a term that is itself mentioned in the clue or appears more
        # than once in the allowed news context; preserve first occurrence.
        frequency = sum(1 for t in tokens if re.sub(r"[^A-Z]", "", t.upper()) == candidate)
        clue_match = 1 if term in clue_terms else 0
        score = clue_match * 3 + min(frequency, 3)
        if score:
            ranked.append((-score, index, candidate))
    return min(ranked)[2] if ranked else ""

def _attempt_guess(word, persona, private_context, grid):
    context = _context_for(word, persona, private_context)
    length = len(word["answer_placeholder"])
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            res = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                temperature=.2,
                messages=[
                    {"role": "system", "content": "You are a crossword player. You do not know the answer. Infer a plausible answer using only the clue, visible crossword grid and supplied news context. Reply with only A-Z letters, or PASS if unsure."},
                    {"role": "user", "content": f"Persona: {persona}. Clue: {word['clue']}. Grid: {grid}. News context: {context[:3500]}"}
                ]
            )
            raw = (res.choices[0].message.content or "").strip().upper()
            if raw == "PASS": return ""
            guess = re.sub(r"[^A-Z]", "", raw)
            return guess if len(guess) == length else ""
        except Exception:
            pass
    return _baseline_guess(word["clue"], context, len(word["answer_placeholder"]))

class PlayerAgent:
    def play(self, puzzle: dict, persona: str, rng_seed: int = 0, judge=None) -> dict:
        random.Random(rng_seed)  # deterministic seed reserved for future sampling
        private_context = puzzle.get("_player_context", {})
        attempts, streak = [], 0
        words = list(puzzle["words"])
        allowed = TOPIC_ACCESS[persona]
        words.sort(key=lambda w: (w["topic"] not in allowed, w["id"]))
        for word in words:
            if streak >= LIMITS[persona]:
                break
            public = dict(word)
            # The orchestrator supplies only entry length, never the answer string.
            public["answer_placeholder"] = "X" * public.pop("answer_length")
            guess = _attempt_guess(public, persona, private_context, puzzle["grid"])
            attempts.append({"word": word["id"], "guess": guess})
            # The evaluator returns only a binary correctness signal, never the answer.
            correct = bool(guess and judge and judge(word["id"], guess))
            streak = 0 if correct else streak + 1
        return {"persona": persona, "attempts": attempts}
