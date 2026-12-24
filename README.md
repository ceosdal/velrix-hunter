# Velrix Hunter

Velrix Hunter is the 7/24 intelligence and outreach engine for Velrix AI.
It discovers demand signals, qualifies leads, finds contact data, builds supplier-to-buyer matches, drafts personalized outreach, follows up, and feeds everything back into product intelligence.

## What it does

- Scans public signals and internal lead files
- Cleans noisy leads and removes duplicate or blocked sources
- Discovers public contact emails and manual lookup candidates
- Matches buyers with suppliers using a score-based engine
- Drafts professional demo data / pilot data requests
- Sends personalized outreach by SMTP
- Builds follow-up drafts, evidence snapshots, and daily briefs
- Learns from outcomes through telemetry, attribution, and product dashboards

## Main pipeline

`orchestrator.py` runs the full sequence:

1. Signal discovery
2. Lead qualification
3. Contact enrichment
4. Supplier matching
5. Demo data request drafting
6. Outreach sending
7. Follow-up drafting
8. Evidence capture
9. Daily briefing
10. Product improvement
11. Telemetry + attribution
12. Product dashboard

## Files that matter

- `intel_hub.py` / `intel_to_leads.py` / `promote_intel.py` — external intelligence to lead flow
- `tr_supplier_hunter.py` / `tr_filter.py` / `tr_promote.py` — Türkiye supplier discovery flow
- `clean_leads.py` — removes noisy rows
- `discover_local.py` / `finder.py` — email discovery helpers
- `matcher.py` — buyer/supplier matching and email personalization
- `demo_data_request.py` — pilot / demo data request draft generator
- `sender_v2.py` — SMTP sending with score gates
- `followup_eml.py` / `followup.py` — follow-up automation
- `auto_tick.py` / `evidence_snapshot.py` — evidence and archive outputs
- `daily_brief.py` — executive summary
- `product_improver.py` — self-improvement layer
- `telemetry_bus.py` / `outcome_attribution.py` / `product_dashboard.py` — learning loop

## How to run

### Full run

```bash
python orchestrator.py
```

### Manual GitHub Actions run

Open the **Velrix Hunter 7/24 Cloud Engine** workflow and click **Run workflow**.

## Required environment variables

The workflow expects these secrets:

- `SMTP_HOST`
- `SMTP_PORT`
- `EMAIL_USER`
- `EMAIL_PASS`

## Runtime requirements

Install the Python dependencies from `requirements.txt`.

## Notes

- The system is designed to be safe-by-default and to keep suppression / opt-out records respected.
- New signals should be normalized before matching or sending.
- Supplier and lead schemas should stay aligned with the matcher output.
- Demo data requests are drafted only; they are not automatically sent without review.
