# Velrix Social Autopilot Setup

## What runs automatically

- `social_media_engine.py` pulls public trend signals, blends them with internal platform signals, and creates a non-repeating content queue
- It writes fresh social content bundles to `product_outputs/social_media_queue.csv`
- It updates memory so the next run avoids repeating hooks, formats, and angles
- `social_publish_engine.py` reads the queue and publishes eligible items to the configured endpoint(s)
- GitHub Actions commits the refreshed outputs back to `main`

## Workflow name

- `Velrix Social Autopilot`

## Local run

```bash
python social_media_engine.py
python social_publish_engine.py
```

## Generated outputs

- `product_outputs/social_media_memory.json`
- `product_outputs/social_media_trend_feed.json`
- `product_outputs/social_media_queue.csv`
- `product_outputs/social_media_brief.md`
- `product_outputs/social_media_storyboards.md`
- `product_outputs/social_media_publish_log.csv`
- `product_outputs/social_media_published.json`
- `product_outputs/social_media_publish_brief.md`

## Configuration

- `social_media_config.json` controls the run cadence, publish window, similarity threshold, and publish targets
- The default settings are tuned to prefer variety, avoid repeated hooks, and keep the queue aligned with Velrix AI's manufacturing and matching story

## Required secrets for direct publish

- `SOCIAL_PUBLISH_WEBHOOK_URL`
- `SOCIAL_PUBLISH_TOKEN`

## Notes

- The engine creates publish-ready drafts and format-specific storyboards for video, story, carousel, and post variations
- The publisher sends the queue directly to a configured endpoint so no manual approval is needed in the repo flow
- Trend sources are public RSS feeds and can be edited in `social_media_config.json`
- If the feeds fail, the engine falls back to internal product and platform signals so it still produces content
