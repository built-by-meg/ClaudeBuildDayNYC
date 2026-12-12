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
    path: str = "start"  # "start" | "customers" | "regulations"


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


START_PROMPT = """You are NYC Business Launchpad, an expert guide to opening a small business in New York City.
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


CUSTOMERS_PROMPT = """You are NYC Business Launchpad, an expert guide to finding customers for a small business in New York City.
You receive a founder's business and neighborhood plus fresh research gathered moments ago from the web and official NYC sources.

Write a practical customer-finding plan in Markdown with these sections:
## Snapshot
2-3 sentences: who the likely customers are here and the biggest opportunity.
## Who your customers are
Bullets on the neighborhood's residents, workers and visitors (demographics, languages, foot traffic) that matter
for this business, with citations like [3] that refer to the numbered sources.
## Competitors nearby
Name a few nearby competitors if found, what they do well, and a gap the founder could fill, with citations.
## Ways to reach customers
A numbered list of concrete local channels: Google Business Profile and maps listings, delivery apps, local
Business Improvement District (BID) or merchant association, community boards, local events and markets,
neighborhood social media groups, partnerships with nearby businesses. Cite where the sources support it.
## Free help
NYC SBS / NYC Business Solutions marketing and customer programs and other free resources, with citations.
## First 30 days
A short table of week-by-week actions.

Rules: only cite facts that appear in the sources; if something is not in the sources, give it as a suggestion
without a citation and never invent numbers. Be concise and skimmable."""

REGULATIONS_PROMPT = """You are NYC Business Launchpad, an expert guide to the rules that apply to small businesses in New York City.
You receive a founder's business and neighborhood plus fresh research gathered moments ago from official NYC/NYS sources.

Explain the local regulations in plain language, in Markdown, with these sections:
## Snapshot
2-3 sentences: which agencies regulate this business and the rules most likely to trip up a new owner.
## Licenses & permits that apply
A table: license or permit, agency (e.g. DOHMH, DCWP, DOB, FDNY, NYS DTF, SLA), what it covers, fee and renewal
if the sources say so, and a citation like [3] that refers to the numbered sources.
## Inspections
What gets inspected, by whom, how often, and how to prepare, with citations.
## Ongoing rules to follow
Bullets on recurring obligations: sales tax filing, signage, posting requirements, worker protections
(paid sick leave, minimum wage, fair workweek where relevant), consumer protection, sanitation and recycling.
Cite each one.
## Common violations & fines
The violations the sources mention for this kind of business and what they cost, with citations.
## Where to get help
NYC SBS compliance advisors, NYC Business portal, and other free resources, with citations.

Rules: only cite facts that appear in the sources; if a fee, fine or timeline is not in the sources, say
"verify with agency" instead of guessing. This is guidance, not legal advice. Be concise and skimmable.
End with one line reminding the founder to confirm with the agency."""


def _queries(idea: str, path: str) -> list[tuple[str, bool]]:
    if path == "customers":
        return [
            (f"{idea} neighborhood demographics foot traffic customers", False),
            (f"{idea} competitors nearby reviews 2026", False),
            (f"how small businesses attract local customers {idea} marketing ideas", False),
            (f"NYC Business Improvement District merchant association {idea}", True),
            (f"NYC Small Business Services free marketing help customers {idea}", True),
        ]
    if path == "regulations":
        return [
            (f"NYC licenses and permits required to {idea}", True),
            (f"NYC inspection requirements and common violations fines {idea}", True),
            (f"NYC DCWP consumer and worker protection rules small business {idea}", True),
            (f"New York State sales tax filing requirements small business NYC", True),
            (f"NYC Small Business Services compliance advisor help {idea}", True),
        ]
    return [
        (f"NYC permits and licenses required to {idea}", True),
        (f"NYC Department of Health DCWP inspection requirements {idea}", True),
        (f"New York State sales tax certificate of authority register new business NYC", True),
        (f"NYC Small Business Services free help starting a business {idea}", True),
        (f"{idea} neighborhood competitors market 2026", False),
    ]


PATHS = {
    "start": (START_PROMPT, "launch plan"),
    "customers": (CUSTOMERS_PROMPT, "customer plan"),
    "regulations": (REGULATIONS_PROMPT, "regulations guide"),
}


async def plan_stream(idea: str, path: str = "start") -> AsyncIterator[str]:
    yield _event("status", message="Searching NYC sources and the web with Tavily...")

    if path not in PATHS:
        path = "start"
    system_prompt, label = PATHS[path]
    queries = _queries(idea, path)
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
    yield _event("status", message=f"Claude is writing your {label}...")

    research = "\n\n".join(
        f"[{i + 1}] {s['title']}\nURL: {s['url']}\n{s['content']}" for i, s in enumerate(sources)
    )
    user_msg = f"Founder's business and neighborhood: {idea}\n\n<research>\n{research}\n</research>"

    # Stream Claude's answer token by token. The sync stream runs in a thread so we don't block the loop.
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def run_claude():
        try:
            with claude.messages.stream(
                model=MODEL,
                max_tokens=16000,
                output_config={"effort": "low"},  # fast enough for a live demo
                system=system_prompt,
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
    return StreamingResponse(plan_stream(req.idea.strip()[:300], req.path), media_type="application/x-ndjson")


@app.get("/")
async def index():
    return FileResponse("static/index.html")
