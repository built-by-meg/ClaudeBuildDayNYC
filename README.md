# NYC Business Launchpad 🗽

**Track: Main Street** · Claude Build Day NYC

## The problem
Opening a small business in NYC means navigating a dozen agencies (DOHMH, DCWP, DOB, FDNY, NYS Tax, SLA...), each with its own permits, fees, inspections and websites. First-time founders, many of them immigrants and non-native English speakers, lose weeks and thousands of dollars figuring out *what applies to them* and *in what order*.

## What it does
Type one sentence, like **"open a bakery in Astoria, Queens"**. In about a minute you get:
- a **step-by-step launch checklist** in the order to do it, with the responsible agency, fees and timelines,
- **inspections and first-year compliance** obligations,
- a **local market snapshot** of the neighborhood and nearby competitors,
- **free help** from NYC Small Business Services,
- every claim **linked to a live source**, so the founder can verify it.

## How it works
1. **Tavily Search** (`search_depth="advanced"`) runs 5 parallel queries: 4 restricted with `include_domains` to official sources (nyc.gov, NYC Business portal, ny.gov, tax.ny.gov, SLA, SBA, IRS) plus 1 open-web query for the local market and competitors.
2. **Tavily Extract** pulls the full text of the top official pages so the answer reflects current rules, not stale training data.
3. **Claude (claude-opus-5-5)** turns the numbered sources into a cited, ordered plan, streamed live to the page. It is told to cite only facts from the sources and to say "verify with agency" instead of guessing fees.

Stack: Python FastAPI backend (`app.py`), single-page HTML frontend (`static/index.html`), NDJSON streaming.

## Run it
```bash
git clone <this repo> && cd nyc-business-launchpad
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then paste your ANTHROPIC_API_KEY and TAVILY_API_KEY
uvicorn app:app --reload
```
Open http://localhost:8000.

## Tavily skills used
Search (advanced depth, domain filtering) and Extract.

## Disclaimer
Guidance, not legal advice. Always confirm requirements, fees and timelines with the agency.
