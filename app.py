"""NYC Business Launchpad.

Type a business idea + NYC neighborhood -> Tavily pulls current rules from official
NYC/NYS sources and the local market -> Claude writes a cited, step-by-step launch plan.
"""

import asyncio
import json
import os
from typing import AsyncIterator

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from tavily import TavilyClient

load_dotenv()

MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")

# Official sources we want Tavily to prioritize for permits/licenses/rules.
OFFICIAL_DOMAINS = [
    "nyc.gov",
    "nyc-business.nyc.gov",
    "on.nyc.gov",
    "ny.gov",
    "tax.ny.gov",
    "dos.ny.gov",
    "sla.ny.gov",
    "agriculture.ny.gov",
    "irs.gov",
    "sba.gov",
]

tavily = TavilyClient(api_key=os.environ.get("TAVILY_API_KEY", ""))
claude = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY

app = FastAPI(title="NYC Business Launchpad")
app.mount("/static", StaticFiles(directory="static"), name="static")


class PlanRequest(BaseModel):
    idea: str  # e.g. "open a bakery in Astoria, Queens"


def _event(kind: str, **data) -> str:
    return json.dumps({"type": kind, **data}) + "\n"


def _search(query: str, official: bool, max_results: int = 5) -> list[dict]:
    kwargs = dict(query=query, search_depth="advanced", max_results=max_results)
    if official:
        kwargs["include_domains"] = OFFICIAL_DOMAINS
    try:
        return tavily.search(**kwargs).get("results", [])
    except Exception as e:  # keep the demo alive if one query fails
        print(f"[tavily search failed] {query}: {e}")
        return []


def _extract(urls: list[str]) -> dict[str, str]:
    if not urls:
        return {}
    try:
        res = tavily.extract(urls=urls)
        return {r["url"]: r.get("raw_content") or "" for r in res.get("results", [])}
    except Exception as e:
        print(f"[tavily extract failed]: {e}")
        return {}


SYSTEM_PROMPT = """You are NYC Business Launchpad, an expert guide to opening a small business in New York City.
You receive a founder's idea plus fresh research gathered moments ago from official NYC/NYS sources and the web.

Write a practical launch plan in Markdown with these sections:
## Snapshot
2-3 sentences: what this business needs in NYC and the biggest gotchas.
## Launch checklist
A numbered list in the order the founder should do things. For each step give: **the step**, the agency
(e.g. DOHMH, DCWP, DOB, FDNY, NYS DTF, SLA), estimated fee and time if the sources say so, and a citation
like [3] that refers to the numbered sources. Include business formation, EIN, NYS sales tax Certificate of
Authority, the industry-specific permits/licenses/inspections, signage/build-out (DOB) if relevant, and insurance.
## Inspections & first-year compliance
Bullets of recurring obligations and inspections, with citations.
## Local market snapshot
What the research says about the neighborhood and nearby competitors (name a few if found), with citations.
## Free help
NYC SBS / NYC Business Solutions / other free resources, with citations.
## Estimated timeline & startup fees
A short table.

Rules: only cite facts that appear in the sources; if a fee or timeline is not in the sources, say "verify with agency"
instead of guessing. Be concise and skimmable. End with one line reminding the founder to confirm with the agency."""


async def plan_stream(idea: str) -> AsyncIterator[str]:
    yield _event("status", message="Searching official NYC sources with Tavily...")

    queries = [
        (f"NYC permits and licenses required to {idea}", True),
        (f"NYC Department of Health DCWP inspection requirements {idea}", True),
        (f"New York State sales tax certificate of authority register new business NYC", True),
        (f"NYC Small Business Services free help starting a business {idea}", True),
        (f"{idea} neighborhood competitors market 2026", False),
    ]
    results_lists = await asyncio.gather(
        *[asyncio.to_thread(_search, q, official) for q, official in queries]
    )

    # De-duplicate sources, keep order.
    sources: list[dict] = []
    seen = set()
    for results in results_lists:
        for r in results:
            if r["url"] in seen:
                continue
            seen.add(r["url"])
            sources.append({"title": r.get("title", r["url"]), "url": r["url"], "content": r.get("content", "")})
    sources = sources[:18]

    yield _event("status", message=f"Found {len(sources)} sources. Reading the top official pages with Tavily Extract...")

    official = [s["url"] for s in sources if any(d in s["url"] for d in OFFICIAL_DOMAINS)][:4]
    extracted = await asyncio.to_thread(_extract, official)
    for s in sources:
        if s["url"] in extracted and extracted[s["url"]]:
            s["content"] = extracted[s["url"]][:6000]

    yield _event(
        "sources",
        sources=[{"n": i + 1, "title": s["title"], "url": s["url"]} for i, s in enumerate(sources)],
    )
    yield _event("status", message="Claude is writing your launch plan...")

    research = "\n\n".join(
        f"[{i + 1}] {s['title']}\nURL: {s['url']}\n{s['content']}" for i, s in enumerate(sources)
    )
    user_msg = f"Founder's idea: {idea}\n\n<research>\n{research}\n</research>"

    # Stream Claude's answer token by token. The sync stream runs in a thread so we don't block the loop.
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def run_claude():
        try:
            with claude.messages.stream(
                model=MODEL,
                max_tokens=16000,
                output_config={"effort": "low"},  # fast enough for a live demo
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
            ) as stream:
                for text in stream.text_stream:
                    loop.call_soon_threadsafe(queue.put_nowait, ("text", text))
                final = stream.get_final_message()
                if final.stop_reason == "refusal":
                    loop.call_soon_threadsafe(queue.put_nowait, ("error", "Claude declined this request."))
        except Exception as e:
            loop.call_soon_threadsafe(queue.put_nowait, ("error", f"Claude error: {e}"))
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, ("done", None))

    loop.run_in_executor(None, run_claude)
    while True:
        kind, payload = await queue.get()
        if kind == "done":
            break
        if kind == "text":
            yield _event("text", delta=payload)
        else:
            yield _event("error", message=payload)
    yield _event("done")


@app.post("/api/plan")
async def plan(req: PlanRequest):
    return StreamingResponse(plan_stream(req.idea.strip()[:300]), media_type="application/x-ndjson")


@app.get("/")
async def index():
    return FileResponse("static/index.html")
