# City Contracts Finder: Plan

**Idea:** A daily email that tells a NYC small business which city contracts are open right now and fit what they do, in plain English, with the deadline and how to apply.

It fits the Launchpad's **"finding customers"** path: the city itself can be a small business's customer.

---

## The problem, in plain language

New York City spends billions buying everyday goods and services: catering, moving, landscaping, IT, office supplies, cleaning. It even has a fast lane for small minority- and women-owned businesses (M/WBEs): agencies can hire them for jobs **up to $1.5 million without a formal bidding process**.

But most small businesses never get any of that work. About **11,382** businesses were City-certified M/WBEs in FY25, and only **2,478 (about 22%)** won a new contract or purchase order that year. M/WBEs received only about **5% ($2.4B of $46B)** of city contract value.

Usually that isn't because they're unqualified. The open contracts are **hard to find**. They're scattered across dozens of agency websites and official notices, written in procurement jargon, and often out of date. A caterer or landscaper doesn't have time to check 40 government websites every day.

**In one sentence:** small businesses the city wants to hire can't find the work, because the information is scattered, buried, or written for insiders.

## Who it's for

NYC small businesses that sell the kinds of things the city buys every day. In FY25, agencies made **1,118 M/WBE small purchases worth about $364M**:

| What the city buys | Share of contracts | Examples |
|---|---|---|
| Goods | 44% | Computers, scanners, software licenses, office supplies, equipment |
| Professional services | 35% | IT consulting, inspection and testing, translation |
| Standard services | 11% | Catering for agency events, moving, shredding, cleaning, HVAC repair |
| Construction | 3% | Smaller installation and repair jobs |

Top buyers in FY25: Office of Technology and Innovation (156 contracts), Transportation (93), Health (75), Environmental Protection (73), Citywide Administrative Services (68).

Not a fit: human services (excluded from this method) and large construction.

## How it works (3 steps)

1. **Tell us what you do.** "I'm a landscaper in Queens," or paste your website and we figure it out.
2. **We check every day.** Tavily reads the city's public list of open contracts and the agency pages where small-business jobs get posted.
3. **You get a short list in plain English.** Only the jobs that match, with the deadline and how to apply.

## Sample email (built from real listings open the week of Dec 12, 2026)

> **3 open city contracts for you**
>
> 🌳 **Landscaping for green infrastructure in Queens and the Bronx**: Dept. of Environmental Protection. Due **Dec 21**.
>
> 🔍 **Inspection and testing for an NYPD service shop on Staten Island**: Dept. of Design and Construction. Due **Dec 18**. *This is an "RFI" (Request for Information): they're only gathering information, so it's an easy first step.*
>
> 🚜 **Stump grinder for Parks**: Dept. of Citywide Administrative Services. Due **Dec 17**.
>
> **To apply:** you'll need a free city vendor account (PASSPort). [How to set it up →]

## Why it's useful

- **Plain English.** City listings read like "82627B0013-BEPA: GI-CONS-9". We say "landscaping job in Queens."
- **Only what fits.** No scrolling through 150+ listings.
- **Deadlines up front.** No missed windows.
- **Help with the first step.** Most small businesses have never applied, so every email links to account setup.

## Data sources (tested with Tavily, Dec 12, 2026)

| Source | What's there | Tavily result |
|---|---|---|
| **Procurement Navigator** (PASSPort "Browse Public RFx"): `passport.cityofnewyork.us/page.aspx/en/rfp/request_browse_public` | Every public open solicitation: ID, title, agency, industry, status, method, release and due dates, category. No login needed. | ✅ Works with `extract_depth="advanced"` (JavaScript table). One call returned page 1 of about 7 ("more than 150 results"), so paging needs handling. |
| **Agency M/WBE pages** on nyc.gov (e.g. Buildings, Finance, Probation) | Tables of M/WBE small-purchase opportunities | ✅ Readable with basic extract, but often stale or empty (Finance: "None at this time"; Buildings still lists the old $500K limit). Records page failed. |
| **The City Record Online (CROL)**: `a856-cityrecord.nyc.gov` | Official notices: solicitations ≥ $100K, plus **award notices** (winner, address, amount) | ✅ Notice pages extract cleanly. Also published as a structured dataset on NYC Open Data, so pull that directly. |

**Rule of thumb:** use structured feeds (NYC Open Data) where they exist. Use Tavily for the messy rest: the JavaScript-heavy contract list, dozens of inconsistent agency pages, and PDFs.

## Version 1 (hackathon scope)

- **One city, one source:** NYC, Procurement Navigator.
- **2–3 business types:** e.g. landscapers, caterers, IT shops.
- **Output:** a page (and later an email) listing matching open contracts in plain English, each with a link to the source.

### Build sketch (reuses this repo's pattern)

1. **Tavily Extract** (`extract_depth="advanced"`) on the Procurement Navigator page to get the open contracts table.
2. **Tavily Search** (`include_domains=["nyc.gov"]`) for agency M/WBE small-purchase pages, then **Extract** on those.
3. **Claude** takes the business description plus the raw listings and returns only the matches, rewritten in plain English with agency, deadline and a "first step" note, each item cited `[n]` to its source (same streaming and citation pattern as `/api/plan`).
4. Frontend: a fourth homepage path, **"Find city contracts"**, with one input: *"What does your business do, and where?"*

**Cost:** small. Daily checks of the contract list plus about 50 agency pages comes to roughly 1,000–2,000 Tavily credits a month (estimate).

## Later

- **Daily email alerts** with only new matches.
- **Hidden opportunities:** many M/WBE small purchases are never widely posted, because agencies just need three quotes from certified vendors. Use **past award notices** to show which agencies buy what you sell and at what price, so you know whom to introduce yourself to.
- **"Should I get certified?":** show uncertified businesses the contracts they would have qualified for.
- **Prime contractor matching:** large contractors need M/WBE subcontractors to meet their goals.

## Risks and caveats

- **Bidding still happens in PASSPort.** We help businesses find and prepare; we don't submit bids.
- **Agency pages go stale.** Always link to the source, and say "verify with the agency."
- **Competition exists** (e.g. WedgeBid, FedBiz Access, national bid-tracking tools). Our angle: free, plain English, built for first-time small businesses, and part of the Launchpad.
- **Outreach should be "introduce yourself as a credible supplier,"** never "ask for work outside the rules."

## Sources

- NYC Comptroller, [Annual Report on M/WBE Procurement, FY25](https://comptroller.nyc.gov/wp-content/uploads/documents/Annual-Report-on-MWBE-Procurement-FY25-Findings-and-Recommendations.pdf) (small purchases by industry and agency)
- NYC Comptroller, [City Contracting Practices Leave M/WBEs Behind](https://comptroller.nyc.gov/newsroom/city-contracting-practices-leave-minority-and-women-owned-businesses-m-wbes-behind) (11,382 certified, 22% won, 5% of value)
- NYC Comptroller, [M/WBE Opportunities](https://comptroller.nyc.gov/services/for-businesses/doing-business-with-the-comptroller/mwbe-opportunities) ($1.5M limit since Dec 19, 2023)
- MOCS, [Find Contract Opportunities](https://www.nyc.gov/site/mocs/passport/articles/find-opportunities.page) and [Public Procurement Sites](https://www.nyc.gov/site/mocs/resources/public-procurement-sites.page)
- [Procurement Navigator: Browse Public RFx](https://passport.cityofnewyork.us/page.aspx/en/rfp/request_browse_public)
- [The City Record Online](https://a856-cityrecord.nyc.gov/)
- Agency pages: [Buildings](https://www.nyc.gov/site/buildings/property-or-business-owner/procurement-opportunities.page), [Finance](https://www.nyc.gov/site/finance/about/procurements.page), [Probation](https://nyc.gov/site/probation/about/mwbe-resources.page)
- FedBiz Access, [NYC M/WBE Small Purchase Contracts](https://fedbizaccess.com/nyc-mwbe-small-purchase-contracts) (three-quote rule, human services excluded)
