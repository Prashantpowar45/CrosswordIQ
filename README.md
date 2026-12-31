# CrosswordIQ — Self-Improving News Crossword Engine

An AI-engineering assignment implementation with two isolated agents:
- **Creator agent**: converts dated news articles into an exactly-eight-entry, connected 9×9 crossword.
- **Player agent**: plays as sports, entertainment and current-affairs personas without receiving the answer key.
- **Learning controller**: updates creator-side difficulty parameters after each round using only persona performance.

## Assignment requirements implemented
- 9×9 grid, exactly 8 unique connected words.
- Clues and answers are derived from article titles/descriptions/content.
- Every word has a source URL and `published_date == news_date`.
- Persona miss limits: sports 3, entertainment 4, current affairs 6.
- Five autonomous training rounds in one command.
- Three final unseen-date puzzles and official-validator checks.
- Code-generated improvement log and learned strategy snapshot.

## Architecture
`engine/news.py` ingests dated article batches (or NewsAPI); `engine/candidates.py` extracts conservative answer candidates; `engine/grid.py` uses bounded backtracking and rejects unintended entries; `agents/creator_agent.py` builds the puzzle; `agents/player_agent.py` plays with persona-specific information access; `evaluation/persona_evaluator.py` checks guesses outside the player; `learning/feedback_analyzer.py` and `learning/adaptive_optimizer.py` update creator parameters; `engine/pipeline.py` orchestrates rounds.

The player receives no answer, coordinates, direction or grid letters. The evaluator is a separate component that checks its guesses after play. The player object has no persistent state between puzzles.

## Setup
Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Optional integrations:
- Copy `.env.example` to `.env` and set `OPENAI_API_KEY` for LLM clue generation/player reasoning.
- Set `NEWSAPI_KEY` to fetch dated articles. NewsAPI historical access depends on the plan.
- Without API access, provide local article batches as described below.
- The final three news dates must be distinct from all five training dates. Include the day before the actual submission date; do not pre-generate future-dated news.

## News input format
Create one file per date: `data/news/YYYY-MM-DD.json`.

```json
{
  "articles": [
    {
      "title": "A dated news headline",
      "url": "https://publisher.example/article",
      "published_date": "YYYY-MM-DD",
      "topic": "sports",
      "description": "Article summary or standfirst",
      "content": "Article text available to the creator",
      "source_name": "Publisher"
    }
  ]
}
```

Use real articles published on that exact date. Do not use fabricated URLs or synthetic data in final submission. Provide enough article text to yield at least eight distinct, crossing-friendly answers across topics. For persona simulation, full article content is exposed only for the persona's assigned topic; all other topics are reduced to headlines.

## Run the five training rounds
One command runs all five rounds, reads the previous round's results, updates the creator strategy and writes the next puzzle. No manual prompt/code edits are needed between rounds.

```bash
python main.py train --days 2026-12-26 2026-12-27 2026-12-28 2026-12-29 2026-12-30
```

The dates above are examples; use five dates with available, genuine news data. Outputs:
- `data/puzzles/training-1.json` … `training-5.json`
- `data/logs/improvement_log.json`
- `data/logs/final_strategy.json`

## Generate three final puzzles
Use three dates not used in training, including the day before submission, as required by the brief.

```bash
python main.py final --days YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD
```

Each final puzzle is automatically checked with the unmodified official validator.

## Validate manually
```bash
python check_puzzle.py data/puzzles/final-1.json data/puzzles/final-2.json data/puzzles/final-3.json
```

## Tests
```bash
python -m unittest discover -s tests -v
```

## Important modeling limitation
The player is a simulated agent, not a human psychometric model. With an OpenAI key, it uses an LLM with restricted persona context; without one, it abstains conservatively rather than pretending to solve. The learning controller is an explainable heuristic optimizer, not gradient-based model training. Report results honestly and compare persona scores across the five rounds.

## One-page design rationale
We use deterministic constraint search for grid validity because a language model cannot guarantee crossword topology. News and clue reasoning are handled separately from layout. Player answer evaluation is outside the player boundary so the player never receives the answer key. The creator learns through an interpretable feedback controller that changes clue directness and answer familiarity based on each persona's score relative to the assignment's 5–6 target band. We reject unrestricted LLM-generated grids because they can violate numbering, intersections and connectivity. The largest realism gap is that simulated players do not reproduce human memory, cultural knowledge, ambiguity tolerance or solving behavior.
