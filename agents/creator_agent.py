
from __future__ import annotations

from itertools import combinations

from engine.candidates import extract_candidates
from engine.clues import generate_clue
from engine.grid import build_grid, GridError
from learning.adaptive_optimizer import Strategy


class CreatorAgent:
    def __init__(self, strategy: Strategy | None = None):
        self.strategy = strategy or Strategy()

    def create(self, articles, puzzle_id: str, news_date: str) -> dict:
        pool = extract_candidates(articles, self.strategy)

        # Remove duplicate and invalid answers.
        unique = {}
        for candidate in pool:
            answer = candidate.answer.upper()
            if 3 <= len(answer) <= 8 and answer.isalpha():
                unique.setdefault(answer, candidate)

        pool = list(unique.values())

        required = ["sports", "entertainment", "current_affairs"]

        groups = {
            topic: [c for c in pool if c.topic == topic][:20]
            for topic in required
        }

        if any(not groups[topic] for topic in required):
            raise ValueError(
                "Not enough candidates for all required topics."
            )

        def compatibility(word, others):
            return sum(
                len(set(word) & set(other))
                for other in others if word != other
            )

        selected = None
        grid = None
        attempts = 0

        # Search for a compatible set of eight answers.
        for sports in groups["sports"][:6]:
            for entertainment in groups["entertainment"][:6]:
                for affairs in groups["current_affairs"][:6]:

                    base = [sports, entertainment, affairs]
                    base_answers = {
                        candidate.answer.upper()
                        for candidate in base
                    }

                    remaining = [
                        candidate for candidate in pool
                        if candidate.answer.upper() not in base_answers
                    ]

                    remaining.sort(
                        key=lambda candidate: -compatibility(
                            candidate.answer.upper(),
                            [
                                item.answer.upper()
                                for item in base
                            ]
                        )
                    )

                    for extra in combinations(remaining[:7], 5):
                        attempts += 1

                        if attempts >= 24:
                            break

                        combo = base + list(extra)

                        try:
                            candidate_grid = build_grid(
                                [
                                    candidate.answer.upper()
                                    for candidate in combo
                                ]
                            )

                            selected = combo
                            grid = candidate_grid
                            break

                        except GridError:
                            continue

                    if selected is not None or attempts >= 24:
                        break

                if selected is not None or attempts > 300:
                    break

            if selected is not None or attempts > 300:
                break

        # Validate before accessing grid methods.
        if selected is None or grid is None:
            raise GridError(
                f"No compatible word combination found "
                f"after {attempts} bounded attempts.\nTry another date with more varied news articles."
            )

        by_answer = {
            candidate.answer.upper(): candidate
            for candidate in selected
        }

        words = []
        private_context = {}

        for entry in grid.entries():
            candidate = by_answer[entry["answer"].upper()]

            clue = generate_clue(
                candidate.answer,
                candidate.evidence,
                candidate.clue,
                self.strategy.clue_directness
            )

            word_id = entry["id"]

            words.append({
                **entry,
                "clue": clue,
                "topic": candidate.topic,
                "source": {
                    "title": candidate.article.title,
                    "url": candidate.article.url,
                    "published_date": candidate.article.published_date
                }
            })

            private_context[word_id] = {
                "title": candidate.article.title,
                "description": candidate.article.description,
                "content": candidate.article.content,
                "topic": candidate.topic
            }

        return {
            "puzzle_id": puzzle_id,
            "news_date": news_date,
            "grid": grid.rows(),
            "words": words,
            "plays": [],
            "_player_context": private_context
        }
