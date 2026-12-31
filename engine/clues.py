"""Fast evidence-grounded clue generation.

Network-based clue rewriting is opt-in so a complete training run does not
make one sequential LLM request for every crossword entry.
"""
import os, json, re


def generate_clue(answer: str, evidence: str, fallback: str, directness: float = .62) -> str:
    clue = (fallback or "").strip()
    key = re.sub(r"[^a-z]", "", answer.lower())
    normalized = re.sub(r"[^a-z]", "", clue.lower())
    if key and key in normalized:
        clue = f"A news development described in the source: {fallback[:150]}"

    # Keep the default path fully local and fast. Enable only for experiments.
    enabled = os.getenv("CROSSWORDIQ_ENABLE_LLM_CLUES", "").lower() in {"1", "true", "yes"}
    api_key = os.getenv("OPENAI_API_KEY")
    if enabled and api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key, timeout=6.0, max_retries=0)
            response = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                temperature=max(.1, 1-directness),
                response_format={"type": "json_object"},
                max_tokens=90,
                messages=[
                    {"role": "system", "content": "Write one concise crossword clue using only the evidence. Never include the answer or its spelling. Return JSON {clue:string}."},
                    {"role": "user", "content": json.dumps({"answer": answer, "evidence": evidence[:1800], "fallback": clue})}
                ]
            )
            candidate = json.loads(response.choices[0].message.content)["clue"].strip()
            normalized = re.sub(r"[^a-z]", "", candidate.lower())
            if candidate and key not in normalized and len(candidate) <= 220:
                clue = candidate
        except Exception:
            pass
    return clue
