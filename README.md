# Velrix Hunter

Velrix Hunter is the 7/24 intelligence and outreach engine for Velrix AI.
It discovers demand signals, qualifies leads, finds contact data, builds supplier-to-buyer matches, drafts personalized outreach, follows up, and feeds everything back into product intelligence.

## What it does

- Scans public signals and internal lead files
- Builds its own research queries and source watchlists
- Cleans noisy leads and removes duplicate or blocked sources
- Discovers public contact emails and manual lookup candidates
- Matches buyers with suppliers using a score-based engine
- Drafts professional demo data / pilot data requests
- Sends personalized outreach by SMTP
- Builds follow-up drafts, evidence snapshots, and daily briefs
- Learns from outcomes through telemetry, attribution, dashboards, product generation, product development, product deployment, product actions, autosend, reply-loop automation, account memory, objection learning, quality gating, and control-tower monitoring
- Sends eligible outreach actions automatically with SMTP when the queue is ready
- Reads inbox replies, classifies hot RFQs / opt-outs / bounces, updates suppression, and creates next-step actions
- Tracks account memory so every company keeps a running history of touches, replies, and next steps
- Learns objection patterns from outbound and reply-loop signals
- Checks release readiness with a quality gate before later-stage actions
- Detects stale work, retry candidates, and dead-letter items with a control tower
- Runs a separate watchdog workflow that checks freshness, writes heartbeat files, and can alert on missing or stale outputs

## Main pipeline

`orchestrator.py` runs the full sequence:

1. Autonomous research
2. Signal discovery
3. Lead qualification
4. Contact enrichment
5. Supplier matching
6. Demo data request drafting
7. Outreach sending
8. Follow-up drafting
9. Evidence capture
10. Daily briefing
11. Product improvement
12. Telemetry + attribution
13. Product generation
14. Product development
15. Product deployment
16. Product action engine
17. Product autosend engine
18. Product reply loop engine
19. Account memory engine
20. Objection learning engine
21. Quality gate engine
22. Control tower engine
23. Product dashboard

## Files that matter

- `autonomous_research.py` — seed expansion, public feed collection, and source watchlists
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
- `telemetry_bus.py` / `outcome_attribution.py` / `product_generator.py` / `product_engine.py` / `product_deployment_engine.py` / `product_action_engine.py` / `product_autosend_engine.py` / `product_reply_loop_engine.py` / `account_memory_engine.py` / `objection_learning_engine.py` / `quality_gate_engine.py` / `control_tower_engine.py` / `product_dashboard.py` — learning, product-creation, deployment, action, autosend, reply-loop, memory, objection learning, control tower, and quality loop
- `health_watchdog.py` — freshness watchdog and heartbeat alerts

## Product generation outputs

`product_generator.py` writes:

- `product_outputs/velrix_product_plan.json`
- `product_outputs/velrix_product_backlog.csv`
- `product_outputs/velrix_product_brief.md`
- `product_outputs/velrix_prd.md`
- `product_outputs/velrix_product_actions.txt`

`product_engine.py` writes:

- `product_outputs/velrix_product_engine_pack.json`
- `product_outputs/velrix_product_engine_brief.md`
- `product_outputs/velrix_release_notes.md`
- `product_outputs/velrix_sales_pitch.md`
- `product_outputs/velrix_roi_worksheet.csv`
- `product_outputs/velrix_demo_script.md`
- `product_outputs/velrix_pilot_plan.md`
- `product_outputs/velrix_support_faq.md`
- `product_outputs/velrix_landing_page_copy.md`

`product_deployment_engine.py` writes:

- `product_outputs/velrix_deployment_plan.json`
- `product_outputs/velrix_deployment_brief.md`
- `product_outputs/velrix_release_gate.json`
- `product_outputs/velrix_release_gate.md`
- `product_outputs/velrix_code_patch_plan.csv`
- `product_outputs/velrix_code_patch_plan.md`
- `product_outputs/velrix_distribution_pack.md`
- `product_outputs/velrix_revenue_ops.md`
- `product_outputs/velrix_feedback_apply.md`
- `product_outputs/velrix_pilot_integration.md`
- `product_outputs/velrix_test_plan.md`
- `product_outputs/velrix_landing_page_copy.md`
- `product_outputs/velrix_crm_queue.csv`

`product_action_engine.py` writes:

- `product_outputs/velrix_action_engine_pack.json`
- `product_outputs/velrix_action_engine_brief.md`
- `product_outputs/velrix_action_queue.csv`
- `product_outputs/velrix_crm_tasks.csv`
- `product_outputs/velrix_followup_calendar.csv`
- `product_outputs/velrix_proposal_pack.md`
- `product_outputs/velrix_meeting_pack.md`
- `product_outputs/velrix_payment_reminder_pack.md`
- `product_outputs/velrix_account_plan.md`
- `product_outputs/velrix_next_actions.txt`

`product_autosend_engine.py` writes:

- `product_outputs/velrix_autosend_log.csv`
- `product_outputs/velrix_autosend_brief.md`

`product_reply_loop_engine.py` writes:

- `product_outputs/velrix_reply_loop_pack.json`
- `product_outputs/velrix_reply_loop_brief.md`
- `product_outputs/velrix_reply_loop_queue.csv`
- `product_outputs/velrix_reply_loop_crm.csv`
- `product_outputs/velrix_reply_loop_followups.csv`
- `product_outputs/velrix_reply_loop_hot_leads.csv`
- `product_outputs/velrix_reply_loop_bounces.csv`
- `product_outputs/velrix_reply_loop_updates.csv`

`account_memory_engine.py` writes:

- `product_outputs/velrix_account_memory.json`
- `product_outputs/velrix_account_memory.csv`
- `product_outputs/velrix_account_memory.md`

`objection_learning_engine.py` writes:

- `product_outputs/velrix_objection_learning.json`
- `product_outputs/velrix_objection_learning.csv`
- `product_outputs/velrix_objection_learning.md`

`quality_gate_engine.py` writes:

- `product_outputs/velrix_quality_gate.json`
- `product_outputs/velrix_quality_gate.csv`
- `product_outputs/velrix_quality_gate.md`

`control_tower_engine.py` writes:

- `product_outputs/velrix_control_tower.json`
- `product_outputs/velrix_control_tower_brief.md`
- `product_outputs/velrix_control_tower_queue.csv`
- `product_outputs/velrix_control_tower_retry_queue.csv`
- `product_outputs/velrix_control_tower_dead_letter.csv`
- `product_outputs/velrix_control_tower_stale_queue.csv`
- `product_outputs/velrix_control_tower_alerts.txt`

`health_watchdog.py` writes:

- `product_outputs/velrix_watchdog.json`
- `product_outputs/velrix_watchdog.md`
- `product_outputs/velrix_watchdog_alerts.txt`

## How to run

### Full run

```bash
python orchestrator.py
```

### Manual GitHub Actions run

Open the **Velrix Hunter Autopilot** workflow and click **Run workflow**.

Open the **Velrix Hunter Watchdog** workflow if you want a freshness-only check.

## Required environment variables

The workflow expects these secrets:

- `SMTP_HOST`
- `SMTP_PORT`
- `EMAIL_USER`
- `EMAIL_PASS`

For reply-loop and inbox tracking, IMAP credentials may also be used if configured:

- `IMAP_HOST`
- `IMAP_PORT`
- `IMAP_USER`
- `IMAP_PASS`

For Telegram alerts, these secrets can be set:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

## Runtime requirements

Install the Python dependencies from `requirements.txt`.

## Notes

- The system is designed to be safe-by-default and to keep suppression / opt-out records respected.
- New signals should be normalized before matching or sending.
- Supplier and lead schemas should stay aligned with the matcher output.
- Demo data requests are drafted only; they are not automatically sent without review.
- Autonomous research writes its own memory, query, and watchlist files for the next run.
- Product generation turns telemetry and research into backlog, PRD, and release actions.
- Product development turns backlog and signals into sales assets, pilot plans, and support documentation.
- Product deployment turns product artifacts into release gates, patch plans, distribution packs, revenue ops, and pilot integration outputs.
- Product actions turn accounts into CRM tasks, follow-up queues, proposals, meeting packs, and payment reminders.
- Product autosend turns eligible queue items into live SMTP sends with suppression respected.
- Product reply loop reads inbox replies, classifies intent, updates suppression, and creates next-step CRM actions.
- Account memory keeps each company’s running context and next best action.
- Objection learning turns outbound and reply-loop language into better future playbooks.
- Quality gating checks readiness before later-stage actions and release-related work.
- Control tower detects stale work, retry candidates, and dead-letter items so the pipeline keeps moving.
- Watchdog creates heartbeat files and alerts when key artifacts go missing or stale.
