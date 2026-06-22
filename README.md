# World Cup 2026 Football Data App

Streamlit app for a no-invented-numbers World Cup 2026 team report.

## What is preloaded

- All 48 World Cup 2026 teams, by group and confederation.
- One individual profile per team.
- Public summary metrics collected from FootyStats team pages on 2026-06-22.
- Missing/locked fields are intentionally shown as `not enough data`.

Important: many public pages expose a public summary sample rather than a downloadable, auditable latest-20 official match log. The app therefore marks the preloaded data as `partial_public_summary` and shows coverage like `10/20`. This avoids pretending that a public 10-match summary is a verified 20-match dataset.

## Strict 20-match mode

Use the `Exact latest-20 CSV` tab to upload match-level data from FBref, SofaScore, WhoScored, FootyStats, FlashScore, or a licensed API. Required columns:

```csv
date,team,opponent,competition,official,goals_for,goals_against,corners_for,corners_against,cards_for,cards_against,possession_pct,shots_on_target,source_portal,source_url
```

The app sorts by date newest to oldest, filters `official=True`, and calculates at most 20 matches per team.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

If Windows does not recognize `pip`, use:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Methodology

- Win/draw/loss probabilities are form proxies from the sample, not official probabilities.
- Over/Under 2.5 trend is derived from average total goals when exact O/U hit rate is not present.
- BTTS, cards, possession and shots are only displayed when source data is present.
- Corners are not preloaded when public pages show premium/locked corner data.
- Every row includes portal URL and consultation date.
