# Velrix Hunter Autopilot Setup

## What runs automatically

- `platform_self_dev_engine.py` refreshes `lead_queries.json` before expansion so the next cycle searches smarter
- `lead_expander.py` grows `buyers.csv` and `suppliers.csv`
- `orchestrator.py` runs the full 33-step pipeline
- `health_watchdog.py` checks freshness, writes heartbeat files, and can alert on missing or stale outputs
- Telegram notification is sent if secrets are present
- GitHub Actions commits generated outputs back to `main`

## Workflow names

- `Velrix Hunter Autopilot`
- `Velrix Hunter Watchdog`

## Required GitHub secrets

- `SMTP_HOST`
- `SMTP_PORT`
- `EMAIL_USER`
- `EMAIL_PASS`
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

## Optional environment tuning

- `VELRIX_LEAD_MIN_ROWS=50`
- `VELRIX_LEAD_MAX_ROWS=120`
- `VELRIX_LEAD_RESULTS_PER_QUERY=8`
- `VELRIX_LEAD_SLEEP_SECONDS=0.8`
- `VELRIX_AUTOSEND_ENABLED=1`
- `VELRIX_AUTOSEND_MIN_PRIORITY=50`
- `VELRIX_AUTOSEND_MAX_PER_RUN=20`
- `VELRIX_AUTOSEND_DELAY_SECONDS=4`
- `VELRIX_CONTROL_TOWER_STALE_HOURS=8`
- `VELRIX_CONTROL_TOWER_RETRY_HOURS=24`
- `VELRIX_CONTROL_TOWER_HOT_THRESHOLD=80`
- `VELRIX_WATCHDOG_STALE_MINUTES=25`

## Local run

```bash
python platform_self_dev_engine.py
python lead_expander.py
python orchestrator.py
python health_watchdog.py
```

Or on Windows PowerShell:

```powershell
.\bul.ps1
```

## Generated outputs

- `buyers.csv`
- `suppliers.csv`
- `product_outputs/lead_pool.json`
- `product_outputs/lead_expander_report.md`
- `product_outputs/platform_self_dev_plan.json`
- `product_outputs/platform_self_dev_backlog.csv`
- `product_outputs/platform_self_dev_brief.md`
- `product_outputs/platform_self_dev_patch_plan.md`
- `product_outputs/platform_self_dev_changes.txt`
- `product_outputs/velrix_autosend_log.csv`
- `product_outputs/velrix_reply_loop_updates.csv`
- `product_outputs/velrix_control_tower.json`
- `product_outputs/velrix_control_tower_retry_queue.csv`
- `product_outputs/velrix_control_tower_dead_letter.csv`
- `product_outputs/velrix_control_tower_stale_queue.csv`
- `product_outputs/velrix_watchdog.json`
- `product_outputs/velrix_watchdog.md`
- `product_outputs/velrix_watchdog_alerts.txt`
