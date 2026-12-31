"""Extract crossword answer candidates from article text.

This is intentionally conservative: proper-name candidates are preferred only
when the text supports them. LLM suggestions are optional and must be verified
against the source text before they are accepted.
"""
from __future__ import annotations
import re
from collections import Counter
from dataclasses import dataclass
from .news import Article

STOP = set("THE AND FOR WITH FROM THAT THIS AFTER BEFORE INTO OVER UNDER NEW NEWS SAYS SAID HAS HAVE WILL WERE THEIR THEY ABOUT MORE FIRST LAST TODAY INDIA WORLD".split())
TOKEN = re.compile(r"[A-Za-z][A-Za-z'-]{2,}")

@dataclass
class Candidate:
    answer: str
    article: Article
    clue: str
    topic: str
    evidence: str
    familiarity: float

def _clean_word(word: str) -> str:
    return re.sub(r"[^A-Z]", "", word.upper())

def extract_candidates(articles: list[Article], strategy=None) -> list[Candidate]:
    found = {}
    for article in articles:
        text = " ".join(x for x in (article.title, article.description, article.content) if x)
        tokens = TOKEN.findall(text)
        counts = Counter(_clean_word(x) for x in tokens)
        for raw in tokens:
            answer = _clean_word(raw)
            if not 3 <= len(answer) <= 9 or answer in STOP or not answer.isalpha():
                continue
            # Prefer repeated terms and terms appearing in the headline.
            in_title = raw.lower() in article.title.lower()
            # Familiarity is a creator-side knob: lower values favour less repeated
            # terms; higher values favour headline-visible, repeated terms.
            base = .48 + (.22 if in_title else 0) + min(.18, counts[answer] * .045)
            familiarity_bias = getattr(strategy, "answer_familiarity", .62) - .62
            topic_share = getattr(strategy, "persona_topic_share", .55)
            topic_bias = (topic_share - .55) * (.30 if article.topic in {"sports", "entertainment", "current_affairs"} else -.30)
            score = max(.05, min(.99, base + familiarity_bias * (.65 if in_title else -.25) + topic_bias))
            clue = article.description.strip() or article.title.strip()
            clue = re.sub(r"\s+", " ", clue)
            # The clue must not reveal the answer verbatim.
            if answer.lower() in re.sub(r"[^a-z]", "", clue.lower()):
                clue = article.title.strip()
            if answer.lower() in re.sub(r"[^a-z]", "", clue.lower()):
                continue
            candidate = Candidate(answer, article, clue[:220], article.topic,
                                  text[:1200], min(.95, score))
            prior = found.get(answer)
            if prior is None or candidate.familiarity > prior.familiarity:
                found[answer] = candidate
    return sorted(found.values(), key=lambda c: (-c.familiarity, -len(c.answer), c.answer))

def choose_eight(candidates: list[Candidate], strategy, min_per_topic: int = 1) -> list[Candidate]:
    """Select eight entries while applying the learned persona-topic balance."""
    if len(candidates) < 8:
        raise ValueError(f"Only {len(candidates)} usable unique answer candidates found; need 8.")
    share = max(.25, min(.90, getattr(strategy, "persona_topic_share", .55)))
    # Reserve at least one entry per core persona topic. Remaining slots are
    # allocated using the learned share and evidence/familiarity ranking.
    selected, used = [], set()
    for topic in ("sports", "entertainment", "current_affairs"):
        pool = [c for c in candidates if c.topic == topic and c.answer not in used and 3 <= len(c.answer) <= 8]
        if pool:
            selected.append(pool[0]); used.add(pool[0].answer)
    if len(selected) < 3:
        raise ValueError("Need source-backed candidates from sports, entertainment and current_affairs.")
    remaining = [c for c in candidates if c.answer not in used and 3 <= len(c.answer) <= 8]
    # The share parameter controls the number of additional persona-relevant
    # entries; other slots remain open to any source-backed topic.
    relevant = [c for c in remaining if c.topic in {"sports", "entertainment", "current_affairs"}]
    neutral = [c for c in remaining if c.topic == "other"]
    extra_relevant = max(0, min(5, round(5 * share) - 1))
    ordered = relevant[:extra_relevant] + neutral + relevant[extra_relevant:]
    ordered.sort(key=lambda c: (abs(len(c.answer)-5), -c.familiarity, c.answer))
    for candidate in ordered:
        if len(selected) == 8: break
        if candidate.answer not in used:
            selected.append(candidate); used.add(candidate.answer)
    if len(selected) != 8:
        raise ValueError("Could not select eight unique crossing-friendly answers; add more dated articles.")
    return selected
