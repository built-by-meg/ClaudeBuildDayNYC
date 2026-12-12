# What I'm working towards

_Meg's fork of NYC Business Launchpad · last updated Dec 12, 2026_

## The goal
Turn the Launchpad from a single "build my launch plan" box into a home base that meets small business owners where they are. Instead of one big answer, the homepage asks **what do you need help with?** and offers three paths:

1. **I need help getting started.** A step-by-step launch checklist with permits, licenses, fees and timelines, in order. This is the original Launchpad experience.
2. **I need help finding customers.** Who lives and works nearby, the competitors close by, local ways to get noticed (Google Business Profile, BIDs, community boards, events) and a 30-day action plan.
3. **Help me understand local business regulations.** The owner enters their business and sees the NYC and New York State rules **released or changed in the last 12 months** that apply to them, with dates, what to do and a source for each.

Every path still uses live Tavily research and Claude, and every claim links to its source.

## Done
- **Three-path homepage** (on `main` in this fork). Each path has its own button, example prompts, Tavily searches and Claude output format.

## In progress (working locally, not pushed yet)
- **Recent regulations feature** for path 3. Tavily searches only pages published in the last 12 months, across official NYC/NYS sites (including the NYC Rules site) and local news. Claude returns:
  - a table of recent changes, newest first: date, what changed, who it applies to, what to do, agency, source
  - rules with deadlines still coming up
  - proposed rules and public comment periods to watch
  - the publish date of each source in the sources list
- **Clearer errors.** The page says which API key is missing instead of quietly saying "Done".

I'm testing these locally and will push them once results look right.

## Next steps
- Test all three paths end to end with real API keys, using a few business types (restaurant, salon, food truck).
- Check that the regulations results really are recent and relevant, and tune the searches if not.
- Push the regulations feature to this fork.
- Decide whether to offer these changes back to the original repo as a pull request.

## Want to help?
Try a path and tell me where the results feel off, especially business types or neighborhoods I haven't tested. To run it locally, follow the README and put your own keys in `.env` (never commit that file).
