# 01 · Project overview

## The product

Prospect AI is a licensed, login-based web platform that a sales team runs themselves. The team defines a
target market (industry, niche, region, optional domain list). The platform then:

1. **Finds** the businesses that match, from public registers, maps and search results.
2. **Profiles** each one: website, services, address, phone, a named decision maker and a verified email.
3. **Cleans** the data: deduplicated, standardised, incomplete rows excluded.
4. **Audits** each prospect's website for AI-search readiness and produces a 0–100 score, the specific gaps,
   and an evidence-backed opening line for outreach.
5. **Delivers** the result in the UI and as CSV / Excel, ready for the team's CRM or email platform.

The pitch, in the words of the client deck: *most data providers hand you a list; we hand you a list with a
reason to reach out attached.*

## Who uses it

From the proposal's target-audience slide:

| Group | Need | Package |
|---|---|---|
| Sales teams, in-house outreach teams | Always-on flow of qualified, enriched leads; they do the outreach | Basic |
| Sales representatives | A factual reason for every call or email | Basic |
| Growth teams | Automated top-of-funnel email outreach | Standard |
| Hands-off pipeline teams | AI calling and a live dashboard, first signal to booked meeting | Premium |
| Businesses being prospected | Often unaware their site is invisible to AI search; the gap is the reason to talk | — |

## Source material

All in [reference/](reference/):

- `source/Prospect AI 3.pdf` — the 12-slide client deck (done-for-you positioning).
- `source/Dotsquares-Proposal_Document-Prospect_AI-V.1.0.docx` — the commercial proposal (licensed platform, 3 packages). Scope of record.
- `source/AI Readiness 1.docx` — engineering notes: collector layers, discovery sources, extraction, verification, the audit catalog and scoring rules this repo implements.
- `ui-concepts/*.png` — the five concept screens from the proposal. Illustrative, not final.

## Corrections carried into the build

The deck and proposal say **llm.txt** and claim it "tells AI models how to cite the site". The file is
**llms.txt**, and there is no solid evidence that major AI search systems rely on it. The audit therefore
weights it at 1 point of 100 and never leads with it. The headline findings are provable ones: AI
retrieval bots blocked in robots.txt or by the firewall, content that only appears after JavaScript,
service pages with no structured data, missing or duplicated H1s.

Likewise the score is labelled an **AI technical-readiness score**, as the proposal's assumptions state: it
measures access and structure, not actual AI rankings or citations.
