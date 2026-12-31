"""Stateless persona player simulation.

The default simulator is a fast, deterministic evidence-retrieval baseline.
Optional LLM simulation can be enabled explicitly with
CROSSWORDIQ_ENABLE_LLM_SIMULATION=true; it is off by default so a training
run never blocks on dozens of sequential network calls.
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

    This deterministic retrieval baseline avoids external calls and uses only
    the evidence visible to the simulated persona.
    """
    clue_terms = set(re.findall(r"[a-z]{3,}", clue.lower()))
    tokens = re.findall(r"[A-Za-z][A-Za-z'-]{2,}", context)
    frequencies = {}
    normalized = []
    for token in tokens:
        candidate = re.sub(r"[^A-Z]", "", token.upper())
        normalized.append((token, candidate))
        if len(candidate) == length:
            frequencies[candidate] = frequencies.get(candidate, 0) + 1
    ranked = []
    for index, (token, candidate) in enumerate(normalized):
        if len(candidate) != length:
            continue
        score = (3 if token.lower() in clue_terms else 0) + min(frequencies[candidate], 3)
        if score:
            ranked.append((-score, index, candidate))
    return min(ranked)[2] if ranked else ""

def _attempt_guess(word, persona, private_context, grid):
    context = _context_for(word, persona, private_context)
    length = len(word["answer_placeholder"])

    # LLM calls are opt-in: the old behaviour made up to 120 serial API calls
    # during five training rounds and could leave the UI at 0% for minutes.
    use_llm = os.getenv("CROSSWORDIQ_ENABLE_LLM_SIMULATION", "").lower() in {"1", "true", "yes"}
    api_key = os.getenv("OPENAI_API_KEY")
    if use_llm and api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key, timeout=8.0, max_retries=0)
            res = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                temperature=.2,
                max_tokens=12,
                messages=[
                    {"role": "system", "content": "You are a crossword player. Infer a plausible answer using only the clue and supplied news context. Reply with only A-Z letters, or PASS if unsure."},
                    {"role": "user", "content": f"Persona: {persona}. Clue: {word['clue']}. Grid: {grid}. News context: {context[:1200]}"}
                ]
            )
            raw = (res.choices[0].message.content or "").strip().upper()
            if raw == "PASS": return ""
            guess = re.sub(r"[^A-Z]", "", raw)
            return guess if len(guess) == length else ""
        except Exception:
            pass
    return _baseline_guess(word["clue"], context, length)

class PlayerAgent:
    def play(self, puzzle: dict, persona: str, rng_seed: int = 0, judge=None) -> dict:
        random.Random(rng_seed)
        private_context = puzzle.get("_player_context", {})
        attempts, streak = [], 0
        words = list(puzzle["words"])
        allowed = TOPIC_ACCESS[persona]
        words.sort(key=lambda w: (w["topic"] not in allowed, w["id"]))
        for word in words:
            if streak >= LIMITS[persona]:
                break
            public = dict(word)
            public["answer_placeholder"] = "X" * public.pop("answer_length")
            guess = _attempt_guess(public, persona, private_context, puzzle["grid"])
            attempts.append({"word": word["id"], "guess": guess})
            correct = bool(guess and judge and judge(word["id"], guess))
            streak = 0 if correct else streak + 1
        return {"persona": persona, "attempts": attempts}
