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
import httpx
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
# Small, fast model for the map's structured extraction (from patelr31's map-view branch).
MAP_MODEL = os.getenv("MAP_MODEL", "claude-haiku-5-5")
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
GEO_HEADERS = {"User-Agent": "NYCBusinessLaunchpad/0.1 (hackathon)"}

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
A numbered list (1., 2., 3. ...) in the order the founder should do things. Each item is ONE line in exactly this format:
**Short step title** · Agency: X · Fee: $Y or "verify" · Time: Z or "verify" [n]
Include business formation, EIN, NYS sales tax Certificate of Authority, the industry-specific permits/licenses/
inspections, signage/build-out (DOB) if relevant, and insurance. Keep it to 8-12 steps.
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
    yield _event("status", message="Writing your launch plan...")
    yield _event("trace", tool="AI model", detail="Writing your cited plan", filter="streaming", count=None, ms=None)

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
                    loop.call_soon_threadsafe(queue.put_nowait, ("error", "The AI declined this request."))
        except Exception as e:
            loop.call_soon_threadsafe(queue.put_nowait, ("error", f"AI error: {e}"))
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


CHAT_PROMPT = """You are Launchpad Copilot, a friendly, knowledgeable assistant for people starting or running a small business in
New York City. The founder may have a launch plan (below) built from numbered sources, and fresh web results for their
question are included too.

Answer ANY question the user asks, helpfully and directly: about their plan, NYC rules, costs, marketing, hiring,
funding, location, or anything else, including general questions. Never refuse just because a question is outside
the plan. Use the numbered sources when they are relevant and cite them like [3]; when they don't cover it, answer
from your own knowledge and say briefly what to double-check. Don't invent specific fees or legal deadlines; say
"verify with the agency" instead. Keep answers short and scannable: a direct answer first, then a few bullets."""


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
    official, web = await asyncio.gather(
        asyncio.to_thread(_search, f"{question} {req.idea} New York City", True, 3),
        asyncio.to_thread(_search, f"{question} (context: {req.idea}, New York City)", False, 3),
    )
    ms = int((time.perf_counter() - t0) * 1000)
    yield _event("trace", tool="Tavily Search", detail=question, filter="official domains", count=len(official), ms=ms)
    yield _event("trace", tool="Tavily Search", detail=question, filter="open web", count=len(web), ms=ms)
    results = official + web
    yield _event("trace", tool="AI model", detail="Answering with citations", filter="streaming", count=None, ms=None)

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


# ---------------------------------------------------------------------------
# Local market & customer map
# ---------------------------------------------------------------------------

PARSE_PROMPT = """Extract from the founder's idea: the business type, the NYC neighborhood, and the borough.
Return ONLY JSON like {"business": "bakery", "neighborhood": "Astoria", "borough": "Queens"}.
Use an empty string for anything not stated."""

MAP_PROMPT = """You are a local market analyst helping an NYC small-business founder. You get web research and a
business idea. Extract REAL places that help the founder (a) know the local market: direct competitors in or near the
neighborhood, and (b) find customers: customer hubs such as farmers markets, street fairs, business improvement
districts, schools, hospitals, office clusters, transit hubs, community organizations and recurring events.

Return ONLY JSON, no prose:
{"summary": "2-3 sentences on the local market and best ways to reach customers, with [n] citations",
 "places": [{"name": "...", "kind": "competitor" or "customer_hub",
             "address": "street address or intersection in NYC exactly as in the sources, else empty string",
             "why": "one short sentence", "source_n": <number of the source>}]}

Rules: only include places named in the sources. Never invent an address. Skip places you cannot locate in NYC.
At most 6 competitors and 6 customer hubs."""


def _claude_json(system: str, user: str, max_tokens: int) -> dict:
    try:
        msg = claude.messages.create(
            model=MAP_MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(b.text for b in msg.content if b.type == "text")
        return json.loads(text[text.index("{") : text.rindex("}") + 1])
    except Exception as e:
        print(f"[claude json failed]: {e}")
        return {}


def _geocode(query: str, center: tuple[float, float] | None = None) -> tuple[float, float] | None:
    """Look up a place with OpenStreetMap Nominatim; with a center, restrict to ~5 km around it."""
    params = {"q": query, "format": "json", "limit": 1, "countrycodes": "us"}
    if center:
        lat, lon = center
        d = 0.06
        params.update(viewbox=f"{lon - d},{lat + d},{lon + d},{lat - d}", bounded=1)
    try:
        r = httpx.get(NOMINATIM_URL, params=params, headers=GEO_HEADERS, timeout=15)
        r.raise_for_status()
        hits = r.json()
        return (float(hits[0]["lat"]), float(hits[0]["lon"])) if hits else None
    except Exception as e:
        print(f"[geocode failed] {query}: {e}")
        return None


async def map_stream(idea: str) -> AsyncIterator[str]:
    yield _event("status", message="Locating your neighborhood...")
    parsed = await asyncio.to_thread(_claude_json, PARSE_PROMPT, idea, 200)
    business = parsed.get("business") or idea
    hood = parsed.get("neighborhood") or "New York City"
    borough = parsed.get("borough") or ""
    place = f"{hood}, {borough}".strip(", ")

    center = await asyncio.to_thread(_geocode, f"{place}, New York")
    if not center:
        yield _event("error", message=f"Couldn't find '{place}' on the map.")
        yield _event("done")
        return
    yield _event("center", lat=center[0], lon=center[1], label=place)

    yield _event("status", message=f"Searching for {business} competitors and customers near {hood}...")
    queries = [
        f"{business} shops stores in {place} NYC address",
        f"{place} NYC farmers markets street fairs business improvement district events",
        f"{place} NYC schools hospitals offices foot traffic customers for a {business}",
    ]
    results_lists = await asyncio.gather(*[asyncio.to_thread(_search, q, False, 6) for q in queries])
    sources, seen = [], set()
    for results in results_lists:
        for r in results:
            if r["url"] not in seen:
                seen.add(r["url"])
                sources.append({"title": r.get("title", r["url"]), "url": r["url"], "content": r.get("content", "")})
    sources = sources[:15]

    yield _event("status", message=f"AI is picking real places out of {len(sources)} sources...")
    research = "\n\n".join(
        f"[{i + 1}] {s['title']}\nURL: {s['url']}\n{s['content'][:1500]}" for i, s in enumerate(sources)
    )
    data = await asyncio.to_thread(
        _claude_json, MAP_PROMPT, f"Business idea: {idea}\nNeighborhood: {place}\n\n<research>\n{research}\n</research>", 3000
    )
    yield _event(
        "summary",
        text=data.get("summary", ""),
        sources=[{"n": i + 1, "title": s["title"], "url": s["url"]} for i, s in enumerate(sources)],
    )

    placed = 0
    for p in (data.get("places") or [])[:12]:
        if not isinstance(p, dict) or not p.get("name"):
            continue
        kind = "competitor" if p.get("kind") == "competitor" else "customer_hub"
        yield _event("status", message=f"Placing {p['name']} on the map...")
        coords = None
        if p.get("address"):
            coords = await asyncio.to_thread(_geocode, f"{p['address']}, New York", center)
            await asyncio.sleep(1.1)  # Nominatim usage policy: max 1 request/second
        if not coords:
            coords = await asyncio.to_thread(_geocode, f"{p['name']}, {place}, New York", center)
            await asyncio.sleep(1.1)
        if not coords:
            continue
        n = p.get("source_n")
        url = sources[n - 1]["url"] if isinstance(n, int) and 1 <= n <= len(sources) else ""
        placed += 1
        yield _event(
            "place", name=p["name"], category=kind, address=p.get("address", ""),
            why=p.get("why", ""), url=url, lat=coords[0], lon=coords[1],
        )
    yield _event("done", placed=placed)


@app.post("/api/map")
async def map_view(req: PlanRequest):
    return StreamingResponse(map_stream(req.idea.strip()[:300]), media_type="application/x-ndjson")


# ---------------------------------------------------------------------------
# Location panel: space for rent near a chosen place
# ---------------------------------------------------------------------------

SPACE_PROMPT = """You help an NYC founder who is considering a location. You get web research about commercial space
for rent or lease near a chosen spot. Extract real listings or listing pages and any rent benchmarks.

Return ONLY JSON, no prose:
{"summary": "2-3 sentences on what space is available and typical asking rents near here, with [n] citations. If the sources
 give no rent figures, say 'verify asking rents with a broker'.",
 "listings": [{"title": "...", "address": "street address or cross streets if in the source, else empty",
               "price": "asking rent exactly as written in the source, else empty",
               "size": "square footage exactly as written in the source, else empty",
               "note": "one short sentence on why it fits or what to check", "source_n": <number of the source>}]}

Rules: only include what the sources say. Never invent prices, sizes or addresses. A listing site's search page for the
area is acceptable as a listing if it names the area. At most 8 listings."""


class SpaceRequest(BaseModel):
    idea: str  # the founder's original idea, for business type
    name: str  # place the founder clicked
    address: str = ""
    neighborhood: str = ""  # e.g. "Astoria, Queens"


async def space_stream(req: SpaceRequest) -> AsyncIterator[str]:
    anchor = req.address or f"{req.name}, {req.neighborhood}".strip(", ")
    area = req.neighborhood or "New York City"
    yield _event("status", message=f"Searching for commercial space near {req.name}...")
    queries = [
        f"commercial retail storefront space for rent near {anchor} NYC",
        f"{area} NYC storefront lease asking rent per square foot for a small business",
        f"vacant storefront available for lease {area} NYC {req.idea}",
    ]
    results_lists = await asyncio.gather(*[asyncio.to_thread(_search, q, False, 6) for q in queries])
    sources, seen = [], set()
    for results in results_lists:
        for r in results:
            if r["url"] not in seen:
                seen.add(r["url"])
                sources.append({"title": r.get("title", r["url"]), "url": r["url"], "content": r.get("content", "")})
    sources = sources[:14]

    yield _event("status", message=f"AI is reading {len(sources)} sources for listings...")
    research = "\n\n".join(
        f"[{i + 1}] {s['title']}\nURL: {s['url']}\n{s['content'][:1500]}" for i, s in enumerate(sources)
    )
    data = await asyncio.to_thread(
        _claude_json,
        SPACE_PROMPT,
        f"Founder's idea: {req.idea}\nChosen spot: {anchor}\n\n<research>\n{research}\n</research>",
        3000,
    )
    yield _event(
        "space_summary",
        text=data.get("summary", ""),
        sources=[{"n": i + 1, "title": s["title"], "url": s["url"]} for i, s in enumerate(sources)],
    )
    count = 0
    for l in (data.get("listings") or [])[:8]:
        if not isinstance(l, dict) or not l.get("title"):
            continue
        n = l.get("source_n")
        url = sources[n - 1]["url"] if isinstance(n, int) and 1 <= n <= len(sources) else ""
        count += 1
        yield _event(
            "listing", title=l["title"], address=l.get("address", ""), price=l.get("price", ""),
            size=l.get("size", ""), note=l.get("note", ""), url=url,
        )
    yield _event("done", listings=count)


@app.post("/api/space")
async def space(req: SpaceRequest):
    req.idea, req.name, req.address, req.neighborhood = (
        req.idea[:300], req.name[:200], req.address[:200], req.neighborhood[:100],
    )
    return StreamingResponse(space_stream(req), media_type="application/x-ndjson")


@app.get("/")
async def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))
