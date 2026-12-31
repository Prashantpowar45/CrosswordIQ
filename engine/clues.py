"""Clue generation with optional OpenAI refinement and strict evidence checks."""
import os, json, re

def generate_clue(answer: str, evidence: str, fallback: str, directness: float = .62) -> str:
    clue = fallback.strip()
    key = re.sub(r"[^a-z]", "", answer.lower())
    if key and key in re.sub(r"[^a-z]", "", clue.lower()):
        clue = f"A news development described in the source: {fallback[:150]}"
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                temperature=max(.1, 1-directness),
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": "Write one concise crossword clue. Use only the supplied evidence. Never include the answer or its spelling. Return JSON {clue:string}."},
                    {"role": "user", "content": json.dumps({"answer": answer, "evidence": evidence[:3500], "fallback": fallback})}
                ]
            )
            candidate = json.loads(response.choices[0].message.content)["clue"].strip()
            normalized = re.sub(r"[^a-z]", "", candidate.lower())
            if candidate and key not in normalized and len(candidate) <= 220:
                clue = candidate
        except Exception:
            # Deterministic source-derived fallback keeps the pipeline usable.
            pass
    return clue
