"""NYC Business Launchpad.

Type a business idea + NYC neighborhood -> Tavily pulls current rules from official
NYC/NYS sources and the local market -> Claude writes a cited, step-by-step launch plan.
"""

import asyncio
import json
import time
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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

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
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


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
    async def timed_search(q, official):
        t0 = time.perf_counter()
        res = await asyncio.to_thread(_search, q, official)
        return res, int((time.perf_counter() - t0) * 1000)

    timed = await asyncio.gather(*[timed_search(q, official) for q, official in queries])
    results_lists = [r for r, _ in timed]
    for (q, official), (res, ms) in zip(queries, timed):
        yield _event("trace", tool="Tavily Search", detail=q,
                     filter="official domains" if official else "open web", count=len(res), ms=ms)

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
    t0 = time.perf_counter()
    extracted = await asyncio.to_thread(_extract, official)
    yield _event("trace", tool="Tavily Extract", detail=f"{len(official)} official pages",
                 filter="full page text", count=sum(1 for v in extracted.values() if v),
                 ms=int((time.perf_counter() - t0) * 1000))
    for s in sources:
        if s["url"] in extracted and extracted[s["url"]]:
            s["content"] = extracted[s["url"]][:6000]

    yield _event(
        "sources",
        sources=[{"n": i + 1, "title": s["title"], "url": s["url"]} for i, s in enumerate(sources)],
    )
    yield _event("status", message="Claude is writing your launch plan...")
    yield _event("trace", tool="Claude", detail=f"{MODEL} writing cited plan", filter="streaming", count=None, ms=None)

    research = "\n\n".join(
        f"[{i + 1}] {s['title']}\nURL: {s['url']}\n{s['content']}" for i, s in enumerate(sources)
    )
    user_msg = f"Founder's idea: {idea}\n\n<research>\n{research}\n</research>"

    async for ev in _claude_stream(SYSTEM_PROMPT, [{"role": "user", "content": user_msg}]):
        yield ev
    yield _event("done")


@app.post("/api/plan")
async def plan(req: PlanRequest):
    return StreamingResponse(plan_stream(req.idea.strip()[:300]), media_type="application/x-ndjson")


async def _claude_stream(system: str, messages: list[dict]) -> AsyncIterator[str]:
    """Stream Claude's answer token by token as NDJSON `text` events.

    The SDK stream is synchronous, so it runs in a worker thread and hands chunks back through a queue.
    """
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def run_claude():
        try:
            with claude.messages.stream(
                model=MODEL,
                max_tokens=16000,
                output_config={"effort": "low"},  # fast enough for a live demo
                system=system,
                messages=messages,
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


CHAT_PROMPT = """You are NYC Business Launchpad's advisor. The founder already has a launch plan (below) built from
numbered sources. Answer their follow-up question clearly and briefly (short paragraphs or bullets, under ~200 words
unless they ask for detail). Ground every factual claim in the numbered sources and cite like [3]. New sources found
just now for this question are included too. If the sources don't cover it, say so and point to the right agency
or NYC Business Solutions (call 311). Don't invent fees or timelines."""


class ChatTurn(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    idea: str
    plan: str
    sources: list[dict]  # [{n, title, url}]
    history: list[ChatTurn] = []
    question: str


async def chat_stream(req: ChatRequest) -> AsyncIterator[str]:
    question = req.question.strip()[:500]
    yield _event("status", message="Checking fresh official sources with Tavily...")
    t0 = time.perf_counter()
    results = await asyncio.to_thread(_search, f"{question} {req.idea} New York City", True, 4)
    yield _event("trace", tool="Tavily Search", detail=question, filter="official domains",
                 count=len(results), ms=int((time.perf_counter() - t0) * 1000))
    yield _event("trace", tool="Claude", detail=f"{MODEL} answering with citations", filter="streaming", count=None, ms=None)

    known = {s.get("url") for s in req.sources}
    new_sources = []
    for r in results:
        if r["url"] in known:
            continue
        known.add(r["url"])
        new_sources.append({"n": len(req.sources) + len(new_sources) + 1, "title": r.get("title", r["url"]),
                            "url": r["url"], "content": r.get("content", "")})
    if new_sources:
        yield _event("sources", sources=[{k: s[k] for k in ("n", "title", "url")} for s in new_sources])

    src_list = "\n".join(f"[{s['n']}] {s['title']} - {s['url']}" for s in req.sources)
    fresh = "\n\n".join(f"[{s['n']}] {s['title']}\nURL: {s['url']}\n{s['content']}" for s in new_sources) or "(none)"
    plan_text = req.plan[:20000] or "(no plan generated yet; answer generally for NYC)"
    context = (f"Founder's idea: {req.idea}\n\n<plan>\n{plan_text}\n</plan>\n\n"
               f"<plan_sources>\n{src_list}\n</plan_sources>\n\n<fresh_sources>\n{fresh}\n</fresh_sources>")
    messages = [{"role": "user", "content": context}, {"role": "assistant", "content": "Got it. What's your question?"}]
    for t in req.history[-8:]:
        if t.role in ("user", "assistant") and t.content.strip():
            messages.append({"role": t.role, "content": t.content[:4000]})
    messages.append({"role": "user", "content": question})

    yield _event("status", message="")
    async for ev in _claude_stream(CHAT_PROMPT, messages):
        yield ev
    yield _event("done")


@app.post("/api/chat")
async def chat(req: ChatRequest):
    return StreamingResponse(chat_stream(req), media_type="application/x-ndjson")


@app.get("/")
async def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))
