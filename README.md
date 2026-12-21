# UPI Spend Copilot (prototype)

A personal finance copilot for UPI statements. Built for Genisys '27.

## What works
- True spend: removes self-transfers, card bills and wallet top-ups, nets refunds and friends' share
- Duplicate payment detection with a complaint draft
- Balance forecast, what-if switches and an affordability check
- Questions answered by Gemini from Python-calculated facts, with an amount check
- Human approval step for payment requests (no payments are ever made)
- Saved category corrections and late-night order ratings (SQLite)

## Limits
- Tested only on the included made-up data
- One Python six-step loop, not separate agents
- The amount check does not prove the AI picked the right figure
- Masking covers only the formats in the sample data

## Run
    python -m pip install -r requirements.txt
    python -m streamlit run app.py
