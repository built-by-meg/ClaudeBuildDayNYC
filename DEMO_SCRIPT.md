# NYC Business Launchpad: 2-minute demo script

_Claude Build Day NYC · Dec 12, 2026_

About 300 spoken words, which is roughly 2:00 at 150 words per minute. Stage directions are in italics. Everything else is spoken.

| Beat | Time | What it does |
| --- | --- | --- |
| Problem | 0:00 to 0:40 | Record business starts, high early failure, and everything a founder has to figure out: structure, location, EIN, permits that differ by business type |
| Goal | 0:40 to 0:47 | A cited plan for your specific business, in minutes |
| How Tavily solves it | 0:47 to 1:00 | Live search and extract over scattered, changing sources |
| Walkthrough | 1:00 to 1:42 | Getting-started plan for a food truck, contrast with a boutique, then the regulations path |
| Local impact | 1:42 to 2:00 | Who it helps and why it matters for neighborhoods |

**Setup:** open `localhost:8000/?demo=1` before you start, zoom the browser to about 110%, and run the food truck query on both the getting-started and regulations paths once so you know what each shows. If your demo data uses a different business, swap it in; the food truck versus boutique contrast still works as a spoken line.

## The script

### 1. The problem (0:00 to 0:40)

*On screen: title slide or the Launchpad homepage.*

"Last year Americans filed about **5.7 million** applications to start a business, a record. Here in New York City, roughly **31,000** small businesses open every year. But about **one in five** closes within its first year, and **more than half** are gone within five.

Getting off the ground is a maze. Should you be an **LLC or a sole proprietor**? **Where** can you legally open? When do you need an **EIN**? And the answers depend on what you're building. A **food truck** needs a supervisory vending license, a unit permit from a waitlist, and a commissary. A **boutique** needs a storefront zoned for retail and a sales tax certificate. On top of that, the city has over **6,000 rules**, and they keep changing."

### 2. The goal (0:40 to 0:47)

"Our goal: give every new owner a clear, cited plan for *their* business, in minutes instead of weeks."

### 3. How Tavily solves it (0:47 to 1:00)

"**Tavily** makes that possible. It searches and extracts live sources, like NYC agency sites, NYC Rules and local news, and **Claude** turns them into a plan where every step links back to its source."

### 4. How it works (1:00 to 1:42)

*On screen: `localhost:8000/?demo=1`, the three-path homepage.*

"Here's how it works. I pick what I need help with: getting started, finding customers, or local regulations. I'll start at the beginning: a food truck in Astoria."

*Click "getting started". Type "food truck in Astoria, Queens" and submit. Results load.*

"Back comes my launch plan, in order: pick a business structure, get an EIN, register for sales tax, then the vending license, permit and commissary, with the agency, fee and source for each step."

*Scroll through the steps; click one citation so the official page opens.*

"If I asked about a boutique, I'd get a totally different plan."

*Go back and open the regulations path for the same business.*

"And because rules change, the regulations path shows what changed in the last 12 months for my business, with upcoming deadlines."

### 5. Local impact (1:42 to 2:00)

*On screen: back to the plan, or a closing slide.*

"For tens of thousands of New Yorkers starting out each year, especially first-time and immigrant owners, that's the difference between guessing and getting open. Launchpad helps more neighborhood businesses make it past year one."

## Stats and sources

| Script line | Figure | Source |
| --- | --- | --- |
| "5.7 million applications" | About 5.7 million US business applications in 2025, the highest full year since the series began in 2004 | [Census Bureau, Business Formation Statistics](https://www.census.gov/econ/bfs/index.html) (annual total summed from monthly data, as reported by [Founder Reports](https://founderreports.com?p=3534)) |
| (backup) | 976,437 new private-sector establishments opened in the year to March 2025 | [BLS Business Employment Dynamics, Table 7](https://www.bls.gov/bdm/us_age_naics_00_table7.txt) |
| "one in five closes in year one" | 78.9% of establishments opened in the year to March 2025 were still open a year later | [BLS BED, Table 7](https://www.bls.gov/bdm/us_age_naics_00_table7.txt) |
| "more than half gone within five" | 47.2% of the March 2021 cohort survived to March 2026; 34.2% of the 2016 cohort survived ten years | [BLS BED, Table 7](https://www.bls.gov/bdm/us_age_naics_00_table7.txt) |
| "roughly 31,000 open every year" | 62,000 NYC small businesses started from Q4 2021 to Q3 2023 (eight quarters), one in three of all NYC small businesses; record 183,000 total | [NYCEDC press release, May 2024](https://edc.nyc/press-release/nycedc-announces-record-breaking-number-small-businesses-new-report) |
| "6,000 rules" | Over 6,000 rules and regulations and about 250 business licenses and permits; a restaurant may deal with up to eight City agencies before opening | [NYC SBS, Small Business First report](https://www.nyc.gov/assets/sbs/downloads/pdf/about/reports/small-business-first-report.pdf) |
| "supervisory vending license, a unit permit from a waitlist, and a commissary" | A full-term mobile food vending unit permit requires a supervisory license and being called from the waiting list; trucks must be stored and cleaned daily at a permitted commissary | [NYC Business, Mobile Food Vending Unit Permit](https://nyc-business.nyc.gov/nycbusiness/description/mobile-food-vending-unit-permit-full-term); [NYC Health, Mobile Food Vendors](https://www.nyc.gov/site/doh/business/food-operators/mobile-and-temporary-food-vendors.page) |
| (backup) | 56 steps to start a barbershop in New York, 12 in person; government costs to open a restaurant start at $2,882 | [Institute for Justice, Barriers to Business](https://ij.org/press-release/new-report-shows-how-new-york%E2%80%AFburdens-small-businesses%E2%80%AFwith%E2%80%AFcostly-and-time-consuming-rules-and-regulations%E2%80%AF%E2%80%AF-%E2%80%AF) |

**Caveats if a judge asks:** Census counts applications for an employer ID, and many never become active businesses. BLS counts establishments, not firms. The NYCEDC figure is a two-year total, so 31,000 a year is an average. The Small Business First report dates from 2015, so the rule count is a floor. The 5.7 million annual total comes from two analyses of Census monthly data that agree on about 5.7 million.

## Delivery tips and backup lines

- Pause for a beat after "more than half are gone within five," then land the food truck versus boutique contrast slowly. Those two lines set up everything else.
- Say "Tavily" clearly in beat 3 and again in beat 4; it is a Tavily-sponsored day.
- While results load, keep talking. If they take more than a few seconds, use: "While that runs, Tavily is reading official NYC and State pages for this exact business type, so a food truck and a boutique get different answers."
- If the demo stalls, use: "Here's one I ran earlier," and switch to a screenshot or a second tab with results already loaded.
- If you run long, cut the boutique line in the walkthrough ("If I asked about a boutique..."), since the contrast is already set up in the problem beat.
- Read it aloud once with a timer. At 150 words per minute it lands right at 2:00; most people speed up on stage, which gives you a little slack.
