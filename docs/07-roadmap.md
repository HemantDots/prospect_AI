# 07 · Roadmap: Standard and Premium

Everything below builds on the Basic data model. Nothing in Basic needs to change shape.

## Standard (AU $13,563) — automated email campaigns
- `campaign`, `sequence_step`, `email_event` tables; sending through the client's provider (SES/Postmark or
  Smartlead/Instantly) with SPF/DKIM/DMARC checks at setup.
- First email generated from `audit.primary_findings` only (templated; the LLM may only rephrase facts that
  are present). Human review sample before bulk sends.
- Follow-ups at day 3 and day 7; reply detection stops the sequence; open/reply tracking on the contact.
- Compliance: do-not-contact list, unsubscribe link and opt-out handling, Spam Act sender identification.
- UI: the locked **Outreach** item becomes the email page from concept screen 03.

## Premium (AU $21,780) — AI voice calling, call analysis, live dashboard
- Voice provider integration (per-minute billed to the client); call placed with talking points from the
  audit; recording notice at call start.
- `call`, `call_transcript`, `call_analysis` (sentiment Interested / Hesitant / Not a fit; outcome Booked /
  Call-me-back / Not interested; stated needs; enrichment back onto the contact).
- Dashboard from concept screen 04: calls made, meetings booked, callbacks, positive-sentiment rate, average
  length, per-run and per-contact views with transcript access.
- Retention period and deletion workflow for recordings.

## Also planned (any package)
- Visibility testing: ask real AI engines customer-style prompts and record who is cited; use it to
  recalibrate catalog weights.
- Per-niche extraction schemas (chairs/sites for dental, practitioners/modalities for allied health, LGAs
  for aged care).
- Official registers as discovery sources (ABN/ABR, NDIS provider finder, AHPRA, state licence registers).
- Sitemap index expansion, Lighthouse/axe integration for AGT checks, snapshot retention.
