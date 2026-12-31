
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

SIZE = 9
SEARCH_BUDGET = 12000
MAX_SPOTS_PER_WORD = 30


@dataclass(frozen=True)
class Placement:
    answer: str
    row: int
    col: int
    direction: str


class GridError(ValueError):
    pass


class CrosswordGrid:
    def __init__(self, size: int = SIZE):
        self.size = size
        self.cells = [["#"] * size for _ in range(size)]
        self.placements: list[Placement] = []

    def _coords(self, p: Placement):
        dr, dc = (0, 1) if p.direction == "across" else (1, 0)
        return [
            (p.row + i * dr, p.col + i * dc)
            for i in range(len(p.answer))
        ]

    def can_place(
        self,
        answer: str,
        row: int,
        col: int,
        direction: str,
        require_crossing: bool = True,
    ) -> bool:
        answer = answer.upper()

        if direction not in {"across", "down"}:
            return False
        if not answer.isalpha() or len(answer) < 3:
            return False

        p = Placement(answer, row, col, direction)
        coords = self._coords(p)

        if any(
            not (0 <= r < self.size and 0 <= c < self.size)
            for r, c in coords
        ):
            return False

        dr, dc = (0, 1) if direction == "across" else (1, 0)

        before = (row - dr, col - dc)
        after = (
            coords[-1][0] + dr,
            coords[-1][1] + dc,
        )

        for r, c in (before, after):
            if (
                0 <= r < self.size
                and 0 <= c < self.size
                and self.cells[r][c] != "#"
            ):
                return False

        crossings = 0

        for (r, c), ch in zip(coords, answer):
            existing = self.cells[r][c]

            if existing not in {"#", ch}:
                return False

            if existing == ch:
                crossings += 1

            side_cells = (
                ((r - 1, c), (r + 1, c))
                if direction == "across"
                else ((r, c - 1), (r, c + 1))
            )

            for sr, sc in side_cells:
                if (
                    0 <= sr < self.size
                    and 0 <= sc < self.size
                    and self.cells[sr][sc] != "#"
                    and existing == "#"
                ):
                    return False

        if require_crossing and self.placements and crossings == 0:
            return False

        return True

    def place(
        self,
        answer: str,
        row: int,
        col: int,
        direction: str,
        require_crossing: bool = True,
    ):
        answer = answer.upper()

        if not self.can_place(
            answer, row, col, direction, require_crossing
        ):
            raise GridError(
                f"Cannot place {answer} at ({row},{col}) {direction}"
            )

        placement = Placement(answer, row, col, direction)

        for (r, c), ch in zip(self._coords(placement), answer):
            self.cells[r][c] = ch

        self.placements.append(placement)

    def rows(self):
        return ["".join(row) for row in self.cells]

    def entries(self):
        out = []
        number = 0

        def at(r, c):
            if 0 <= r < self.size and 0 <= c < self.size:
                return self.cells[r][c]
            return "#"

        for r in range(self.size):
            for c in range(self.size):
                if at(r, c) == "#":
                    continue

                starts = []

                for direction, dr, dc in (
                    ("across", 0, 1),
                    ("down", 1, 0),
                ):
                    if (
                        at(r - dr, c - dc) == "#"
                        and at(r + dr, c + dc) != "#"
                    ):
                        letters = []
                        y, x = r, c

                        while at(y, x) != "#":
                            letters.append(at(y, x))
                            y += dr
                            x += dc

                        starts.append(
                            (direction, "".join(letters))
                        )

                if starts:
                    number += 1

                    for direction, answer in starts:
                        out.append({
                            "id": f"{number}{direction[0].upper()}",
                            "direction": direction,
                            "row": r + 1,
                            "col": c + 1,
                            "answer": answer,
                        })

        return out


def build_grid(answers: Iterable[str]) -> CrosswordGrid:
    words = [w.strip().upper() for w in answers]

    if len(words) != 8 or len(set(words)) != 8:
        raise GridError("Exactly eight unique answers are required")

    if any(
        len(w) < 3 or len(w) > SIZE or not w.isalpha()
        for w in words
    ):
        raise GridError("Answers must contain 3 to 9 A-Z letters")

    # Put words with fewer possible intersections first.
    words.sort(key=lambda w: (-len(w), w))

    def candidates(grid, word):
        found = []

        for direction in ("down", "across"):
            for r in range(SIZE):
                for c in range(SIZE):
                    if not grid.can_place(word, r, c, direction):
                        continue

                    p = Placement(word, r, c, direction)

                    crossings = sum(
                        grid.cells[y][x] == ch
                        for (y, x), ch in zip(
                            grid._coords(p), word
                        )
                    )

                    found.append((
                        -crossings,
                        abs(r - 4) + abs(c - 4),
                        direction,
                        r,
                        c,
                    ))

        found.sort()
        return found[:MAX_SPOTS_PER_WORD]

    def valid_final(grid):
        actual = sorted(
            entry["answer"] for entry in grid.entries()
        )

        return (
            actual == sorted(words)
            and len(actual) == 8
            and len(grid.placements) == 8
        )

    def search(grid, remaining, budget):
        if budget[0] <= 0:
            return None

        budget[0] -= 1

        if not remaining:
            return grid if valid_final(grid) else None

        choices = []

        for word in remaining:
            spots = candidates(grid, word)

            # Do not immediately abandon the branch:
            # another word may be placed first and create a crossing.
            if spots:
                choices.append((
                    len(spots),
                    -len(word),
                    word,
                    spots,
                ))

        if not choices:
            return None

        _, _, chosen, spots = min(
            choices,
            key=lambda item: (item[0], item[1], item[2]),
        )

        for _, _, direction, r, c in spots:
            if budget[0] <= 0:
                break

            nxt = CrosswordGrid()
            nxt.cells = [row[:] for row in grid.cells]
            nxt.placements = grid.placements[:]

            nxt.place(chosen, r, c, direction)

            result = search(
                nxt,
                [w for w in remaining if w != chosen],
                budget,
            )

            if result is not None:
                return result

        return None

    first = words[0]
    starts = []

    for direction in ("across", "down"):
        for r in range(SIZE):
            for c in range(SIZE):
                starts.append((
                    abs(r - 4) + abs(c - 4),
                    direction,
                    r,
                    c,
                ))

    starts.sort()
    budget = [SEARCH_BUDGET]

    for _, direction, r, c in starts:
        if budget[0] <= 0:
            break

        initial = CrosswordGrid()

        if not initial.can_place(first, r, c, direction, False):
            continue

        initial.place(first, r, c, direction, False)

        result = search(initial, words[1:], budget)

        if result is not None:
            return result

    raise GridError(
        "No valid connected 9x9 layout found. "
        f"Search nodes remaining: {budget[0]}"
    )
