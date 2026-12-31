# CrosswordIQ — Technical Note

## Design choices
CrosswordIQ separates language understanding from crossword topology. News ingestion and candidate extraction identify dated, source-backed answer candidates. A deterministic constraint-search engine places exactly eight unique answers on a 9×9 grid, then re-extracts all runs to reject accidental extra words. This makes structural correctness testable rather than trusting an LLM to draw a valid grid.

## Agent boundaries
The creator receives article evidence and produces clues, answers and source metadata. The player receives a masked grid (only blocked/open cells), clues, topic labels, source headlines, answer lengths, and clue coordinates/directions. Filled grid letters and answer strings are removed so the player cannot read answers from the grid. Full article text is exposed only for the persona's assigned topic; other topics are headline-only. The evaluator sits outside the player and returns only a binary correctness signal after each guess. Each persona play starts from a fresh stateless player call.

## Learning
After every round, the feedback analyzer calculates per-persona solve counts and topic-level attempt/solve metrics. The optimizer compares each persona with the required 5–6/8 target band and adjusts creator-side clue directness, answer familiarity, and the share of persona-relevant topics. Those parameters feed clue generation and candidate ranking in subsequent rounds. Strategy state is persisted between rounds; player state is not. The code writes one JSON improvement entry per round, including observed scores, strategy before/after and the reason for each adjustment.

## What we rejected
We rejected unrestricted LLM-generated grids because fluent text generation does not guarantee numbering, intersections, connectivity or the absence of unintended entries. We also rejected giving the player the answer list or answer key because that would invalidate the experiment. The LLM is optional and used for language tasks; deterministic code owns validation and grid construction.

## Whether it improved
Improvement must be established from the five actual round logs, not claimed in advance. Compare each persona's solve count in round 1 with round 5, and inspect whether the target band was reached. The optimizer is an interpretable heuristic controller, not gradient-based model training; the improvement log makes this limitation explicit.

## Player realism gap
The player is a simulation. It does not reproduce human knowledge, culture, attention, memory, ambiguity tolerance, collaborative solving or the way a person uses crossing letters. LLM responses can also be inconsistent. Results should therefore be described as agent-simulation performance, not a validated estimate of human enjoyment.
