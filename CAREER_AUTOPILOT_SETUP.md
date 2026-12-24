# Career Autopilot Setup

## What runs automatically

- `career_autopilot_engine.py` searches remote roles from public web results
- It scores jobs against the candidate profile and ATS fit
- It builds tailored CV summaries, cover letters, and salary replies
- It auto-applies by SMTP when a contact email exists and the score threshold is met
- It tracks inbox replies through IMAP and classifies them into interview / offer / rejection / received buckets
- GitHub Actions commits the refreshed outputs back to `main`

## Workflow name

- `Velrix Career Autopilot`

## Local run

```bash
python career_autopilot_engine.py
```

## Required secrets

The workflow reuses the existing mail secrets:

- `EMAIL_USER`
- `EMAIL_PASS`
- `SMTP_HOST`
- `SMTP_PORT`
- `IMAP_HOST`
- `IMAP_PORT`
- `IMAP_USER`
- `IMAP_PASS`

## Optional tuning

- `CAREER_AUTO_APPLY=1`
- `CAREER_DRY_RUN=0`
- `CAREER_MIN_SCORE=72`
- `CAREER_MAX_APPS_PER_RUN=8`
- `CAREER_REQUIRE_REMOTE=1`

## Generated outputs

- `career_profile.json`
- `career_queries.json`
- `career_blacklist.txt`
- `product_outputs/career_job_feed.json`
- `product_outputs/career_job_queue.csv`
- `product_outputs/career_application_packets.json`
- `product_outputs/career_application_log.csv`
- `product_outputs/career_reply_log.csv`
- `product_outputs/career_followups.csv`
- `product_outputs/career_brief.md`
- `product_outputs/career_resume_variants.md`
- `product_outputs/career_memory.json`
- `product_outputs/career_applied.json`

## Notes

- The engine stays truthful: it tailors the materials, but does not invent experience.
- Salary replies are generated from the profile and job currency/role context.
- Non-email jobs remain queued so the system never fabricates a submission.
