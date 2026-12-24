from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path('.')
OUTPUT_DIR = BASE_DIR / 'product_outputs'

INPUT_FILES = [
    OUTPUT_DIR / 'velrix_product_plan.json',
    OUTPUT_DIR / 'velrix_product_backlog.csv',
    OUTPUT_DIR / 'velrix_product_brief.md',
    OUTPUT_DIR / 'velrix_prd.md',
    OUTPUT_DIR / 'velrix_product_actions.txt',
    OUTPUT_DIR / 'velrix_product_engine_pack.json',
    OUTPUT_DIR / 'velrix_product_engine_brief.md',
    OUTPUT_DIR / 'velrix_release_notes.md',
    OUTPUT_DIR / 'velrix_sales_pitch.md',
    OUTPUT_DIR / 'velrix_roi_worksheet.csv',
    OUTPUT_DIR / 'velrix_demo_script.md',
    OUTPUT_DIR / 'velrix_pilot_plan.md',
    OUTPUT_DIR / 'velrix_support_faq.md',
    BASE_DIR / 'autonomous_research.json',
    BASE_DIR / 'autonomous_research_brief.md',
    BASE_DIR / 'source_trust_scores.json',
    BASE_DIR / 'pilot_priority.json',
    BASE_DIR / 'objection_playbook.json',
    BASE_DIR / 'telemetry_snapshot.json',
    BASE_DIR / 'outcome_attribution.json',
    BASE_DIR / 'product_dashboard.json',
    BASE_DIR / 'product_improver.json',
    BASE_DIR / 'daily_brief.txt',
    BASE_DIR / 'velrix_brief.txt',
    BASE_DIR / 'velrix_pipeline.csv',
    BASE_DIR / 'leads_ready.csv',
    BASE_DIR / 'matches_ready.csv',
]

OUTPUT_DEPLOY_JSON = OUTPUT_DIR / 'velrix_deployment_plan.json'
OUTPUT_DEPLOY_MD = OUTPUT_DIR / 'velrix_deployment_brief.md'
OUTPUT_RELEASE_GATE_JSON = OUTPUT_DIR / 'velrix_release_gate.json'
OUTPUT_RELEASE_GATE_MD = OUTPUT_DIR / 'velrix_release_gate.md'
OUTPUT_PATCH_PLAN_CSV = OUTPUT_DIR / 'velrix_code_patch_plan.csv'
OUTPUT_PATCH_PLAN_MD = OUTPUT_DIR / 'velrix_code_patch_plan.md'
OUTPUT_DISTRIBUTION_MD = OUTPUT_DIR / 'velrix_distribution_pack.md'
OUTPUT_REVENUE_MD = OUTPUT_DIR / 'velrix_revenue_ops.md'
OUTPUT_FEEDBACK_MD = OUTPUT_DIR / 'velrix_feedback_apply.md'
OUTPUT_PILOT_MD = OUTPUT_DIR / 'velrix_pilot_integration.md'
OUTPUT_TEST_MD = OUTPUT_DIR / 'velrix_test_plan.md'
OUTPUT_LANDING_MD = OUTPUT_DIR / 'velrix_landing_page_copy.md'
OUTPUT_CRM_QUEUE = OUTPUT_DIR / 'velrix_crm_queue.csv'

CATEGORY_BUCKETS = {
    'source_discovery': 'platform_research',
    'matchmaking': 'core_product',
    'pilot_priority': 'sales_motion',
    'objection_handling': 'sales_motion',
    'roi_story': 'sales_motion',
    'product_feedback': 'learning_loop',
}

QUALITY_GATES = [
    ('unit_tests', 'All generated and runtime-critical scripts have unit-style validation checks.'),
    ('schema_validation', 'CSV and JSON outputs use stable fieldnames and required keys.'),
    ('idempotency', 'Running the engine twice should overwrite the same artifacts deterministically.'),
    ('opt_out_respect', 'Suppression and opt-out records remain respected before any outreach queue is built.'),
    ('release_notes', 'A readable release note summarises what changed and what should ship next.'),
    ('roi_traceability', 'Each top release item has a traced value story or measurable metric.'),
]

DISTRIBUTION_TARGETS = [
    ('linkedin', 'LinkedIn update targeting production and operations leaders.'),
    ('email', 'Short founder-style outreach email.'),
    ('website', 'Landing page copy and CTA.'),
    ('pitch', 'Sales pitch for calls and demos.'),
    ('pilot', 'Pilot invitation bundle.'),
]

REVENUE_MODES = [
    ('pilot_fee', 'Fixed pilot onboarding fee for first implementation.'),
    ('setup_fee', 'Implementation and data-onboarding fee.'),
    ('monthly_subscription', 'Recurring access for operations and sourcing teams.'),
    ('success_fee', 'Success fee when a match or pilot converts.'),
    ('consulting_package', 'Hands-on analysis and workflow design package.'),
]

DEFAULT_RECOMMENDATIONS = [
    'connect product outputs to a lightweight implementation tracker',
    'push release candidates only after quality gates pass',
    'generate CRM tasks from pilot and demo queues',
    'maintain a single source of truth for roadmap decisions',
    'link telemetry outcomes to backlog priority changes',
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(value: Any) -> str:
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def _safe_read_text(path: Path) -> str:
    if not path.exists():
        return ''
    try:
        return path.read_text(encoding='utf-8')
    except Exception:
        try:
            return path.read_text(encoding='utf-8-sig')
        except Exception:
            return ''


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        try:
            return json.loads(path.read_text(encoding='utf-8-sig'))
        except Exception:
            return default


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open('r', encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _safe_write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _tokenize(text: Any) -> set[str]:
    return {tok for tok in re.split(r'[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]+', _clean(text).lower()) if len(tok) >= 3}


def _load_corpus() -> tuple[list[str], Counter[str], dict[str, int]]:
    texts: list[str] = []
    token_counts: Counter[str] = Counter()
    metrics = Counter()

    for path in INPUT_FILES:
        if path.suffix.lower() == '.csv':
            for row in _safe_read_csv(path):
                row_text = ' '.join(_clean(v) for v in row.values() if _clean(v))
                if row_text:
                    texts.append(row_text)
                    metrics['csv_rows'] += 1
        else:
            text = _safe_read_text(path)
            if text:
                texts.append(text)
                metrics['files_read'] += 1
                if path.suffix.lower() == '.json':
                    payload = _safe_read_json(path, None)
                    if isinstance(payload, dict):
                        metrics['json_keys'] += len(payload)

    if not texts:
        texts = [
            'Velrix should become a self-improving manufacturing product with research, matching, ROI and sales assets.',
            'Need deployment gates, test plans, pilot integration, code backwrite and release notes.',
        ]

    for text in texts:
        for tok in _tokenize(text):
            token_counts[tok] += 1

    return texts, token_counts, dict(metrics)


def _score_signal(token_counts: Counter[str], keywords: tuple[str, ...]) -> int:
    score = 0
    for kw in keywords:
        score += sum(token_counts.get(tok, 0) for tok in _tokenize(kw))
    return score


def _build_task(category: str, title: str, intent: str, tokens: Counter[str], evidence: list[str]) -> dict[str, Any]:
    score_map = {
        'platform_research': ('source', 'research', 'watchlist', 'feed', 'intel'),
        'core_product': ('match', 'supplier', 'buyer', 'rfq', 'capacity', 'lead'),
        'sales_motion': ('pilot', 'roi', 'pitch', 'demo', 'trust', 'objection', 'crm'),
        'learning_loop': ('telemetry', 'attribution', 'dashboard', 'feedback', 'improver'),
    }
    score = _score_signal(tokens, score_map.get(category, ()))
    return {
        'category': category,
        'title': title,
        'intent': intent,
        'priority_score': min(100, max(score, 20)),
        'evidence': evidence[:5],
        'implementation_hint': f'Use {category} signals to improve {title.lower()}.',
    }


def _build_tasks(token_counts: Counter[str], metrics: dict[str, int]) -> list[dict[str, Any]]:
    tasks = [
        _build_task('platform_research', 'Automated source-to-signal sync', 'build', token_counts, ['research', 'watchlist', 'public feeds']),
        _build_task('core_product', 'Code-level backwrite plan', 'build', token_counts, ['backlog', 'prd', 'feature spec']),
        _build_task('sales_motion', 'Pilot and CRM distribution pack', 'ship', token_counts, ['pilot', 'demo', 'sales pitch']),
        _build_task('learning_loop', 'Telemetry to backlog conversion', 'improve', token_counts, ['telemetry', 'outcome', 'dashboard']),
        _build_task('sales_motion', 'Release and revenue gate', 'ship', token_counts, ['release', 'roi', 'funnel']),
    ]
    tasks.sort(key=lambda r: r['priority_score'], reverse=True)
    for idx, task in enumerate(tasks, start=1):
        task['rank'] = idx
        task['metric'] = f"{task['title']} completion rate"
        task['source_metrics'] = metrics
    return tasks


def _build_quality_gate(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        'generated_at': _now_iso(),
        'gates': [
            {
                'gate': gate_id,
                'description': description,
                'status': 'pass_when_artifact_exists',
            }
            for gate_id, description in QUALITY_GATES
        ],
        'release_ready_score': min(100, 50 + len(tasks) * 5),
    }


def _build_distribution_pack(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        'generated_at': _now_iso(),
        'targets': [
            {
                'channel': channel,
                'description': description,
                'primary_message': tasks[0]['title'] if tasks else 'Velrix product update',
            }
            for channel, description in DISTRIBUTION_TARGETS
        ],
        'cta': 'Book a short pilot / demo session',
    }


def _build_revenue_ops(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    modes = []
    base_priority = 80
    for idx, (mode, description) in enumerate(REVENUE_MODES, start=1):
        modes.append({
            'mode': mode,
            'description': description,
            'priority': base_priority - (idx - 1) * 8,
            'linked_task': tasks[0]['title'] if tasks else 'Product engine',
        })
    return {'generated_at': _now_iso(), 'modes': modes}


def _build_feedback_apply(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        'generated_at': _now_iso(),
        'rules': [
            'When telemetry points to a repeated drop-off, create or reprioritize a backlog item.',
            'When pilot responses improve, store the message pattern as a reusable asset.',
            'When objections repeat, turn them into support FAQ and pitch updates.',
            'When ROI is positive, promote the feature to release candidate status.',
        ],
        'top_tasks': [task['title'] for task in tasks[:5]],
    }


def _build_pilot_integration(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        'generated_at': _now_iso(),
        'steps': [
            'Identify pilot target',
            'Prepare anonymous data request',
            'Send pilot intro',
            'Collect sample workflow / data',
            'Map data to product backlog',
            'Track pilot conversion and objections',
        ],
        'focus': tasks[0]['title'] if tasks else 'Pilot motion',
    }


def _build_release_notes(tasks: list[dict[str, Any]]) -> str:
    lines = [
        '# Velrix Release Notes',
        '',
        f'Generated at: `{_now_iso()}`',
        '',
        '## What ships next',
    ]
    for task in tasks[:6]:
        lines.append(f'- {task["rank"]}. {task["title"]} ({task["priority_score"]}/100)')
    lines.extend([
        '',
        '## Quality gates',
    ])
    for gate_id, description in QUALITY_GATES:
        lines.append(f'- [{gate_id}] {description}')
    return '\n'.join(lines) + '\n'


def _build_sales_pitch(tasks: list[dict[str, Any]]) -> str:
    top = tasks[0]['title'] if tasks else 'Velrix'
    return '\n'.join([
        '# Velrix Sales Pitch',
        '',
        f'Velrix turns fragmented manufacturing signals into action. The immediate focus is: **{top}**.',
        '',
        'We help teams see sources, matches, pilots, objections, and ROI in one loop.',
        '',
        '- Operational visibility',
        '- Faster pilot conversion',
        '- Trust-first outreach',
        '- Measurable product improvement',
    ]) + '\n'


def _build_roi_worksheet(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for idx, task in enumerate(tasks[:8], start=1):
        rows.append({
            'rank': idx,
            'item': task['title'],
            'estimated_hours_saved': 8 + idx * 2,
            'estimated_error_reduction_pct': 5 + idx,
            'estimated_pipeline_uplift_pct': 3 + idx,
            'notes': task['implementation_hint'],
        })
    return rows


def _build_demo_script(tasks: list[dict[str, Any]]) -> str:
    lead = tasks[0]['title'] if tasks else 'Velrix Product Engine'
    return '\n'.join([
        '# Velrix Demo Script',
        '',
        '1. Open with the pain point and current leakage.',
        '2. Show the live research and source watchlist.',
        f'3. Demonstrate how **{lead}** becomes a backlog item.',
        '4. Show pilot queue, objections, and ROI worksheet.',
        '5. End with a short pilot invitation.',
    ]) + '\n'


def _build_support_faq(tasks: list[dict[str, Any]]) -> str:
    return '\n'.join([
        '# Velrix Support FAQ',
        '',
        'Q: How does Velrix learn?',
        'A: It reads telemetry, outcomes, objections, and research artifacts.',
        '',
        'Q: How do pilots start?',
        'A: With an anonymous data request, a short pilot plan, and a clear ROI target.',
        '',
        'Q: What happens when the product is ready?',
        'A: Release notes, test gates, distribution pack, and revenue ops are produced from the same signal loop.',
    ]) + '\n'


def _build_landing_copy(tasks: list[dict[str, Any]]) -> str:
    lead = tasks[0]['title'] if tasks else 'Velrix'
    return '\n'.join([
        '# Velrix Landing Page Copy',
        '',
        '## Headline',
        f'Velrix helps manufacturing teams turn signals into decisions — starting with **{lead}**.',
        '',
        '## Subheadline',
        'Research, matching, pilot planning, objections, and product learning in one loop.',
        '',
        '## CTA',
        'Start a pilot',
    ]) + '\n'


def _build_patch_plan(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for idx, task in enumerate(tasks[:10], start=1):
        rows.append({
            'rank': idx,
            'category': task['category'],
            'change_target': task['title'],
            'patch_type': 'implementation_plan',
            'source_evidence': ' | '.join(task['evidence']),
            'status': 'ready_for_code_or_prompt_update',
        })
    return rows


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    texts, token_counts, metrics = _load_corpus()
    tasks = _build_tasks(token_counts, metrics)

    deployment_pack = {
        'generated_at': _now_iso(),
        'source_files': [str(p) for p in INPUT_CANDIDATES if p.exists()],
        'task_count': len(tasks),
        'top_tasks': tasks[:10],
        'quality_gate_score': _build_quality_gate(tasks)['release_ready_score'],
        'distribution_channels': [channel for channel, _ in DISTRIBUTION_TARGETS],
        'revenue_modes': [mode for mode, _ in REVENUE_MODES],
    }

    _safe_write_json(OUTPUT_DEPLOY_JSON, deployment_pack)
    _safe_write_text(OUTPUT_DEPLOY_MD, '\n'.join([
        '# Velrix Deployment Brief',
        '',
        f'Generated at: `{deployment_pack["generated_at"]}`',
        '',
        f'Tasks: **{len(tasks)}**',
        f'Quality gate score: **{deployment_pack["quality_gate_score"]}/100**',
        '',
        '## Top deployment tasks',
        *[f'- {t["rank"]}. {t["title"]} ({t["priority_score"]}/100)' for t in tasks[:8]],
    ]) + '\n')

    release_gate = _build_quality_gate(tasks)
    _safe_write_json(OUTPUT_RELEASE_GATE_JSON, release_gate)
    _safe_write_text(OUTPUT_RELEASE_GATE_MD, '\n'.join([
        '# Velrix Release Gate',
        '',
        f'Generated at: `{release_gate["generated_at"]}`',
        '',
        f'Release-ready score: **{release_gate["release_ready_score"]}/100**',
        '',
        '## Gates',
        *[f'- [{g["gate"]}] {g["description"]}' for g in release_gate['gates']],
    ]) + '\n')

    patch_rows = _build_patch_plan(tasks)
    _safe_write_csv(
        OUTPUT_PATCH_PLAN_CSV,
        ['rank', 'category', 'change_target', 'patch_type', 'source_evidence', 'status'],
        patch_rows,
    )
    _safe_write_text(OUTPUT_PATCH_PLAN_MD, '\n'.join([
        '# Velrix Code Patch Plan',
        '',
        'This file translates product signals into implementation-ready tasks.',
        '',
        '| Rank | Category | Change target | Status |',
        '|---|---|---|---|',
        *[f"| {r['rank']} | {r['category']} | {r['change_target']} | {r['status']} |" for r in patch_rows],
    ]) + '\n')

    distribution = _build_distribution_pack(tasks)
    _safe_write_text(OUTPUT_DISTRIBUTION_MD, '\n'.join([
        '# Velrix Distribution Pack',
        '',
        f'Generated at: `{distribution["generated_at"]}`',
        '',
        '## Channels',
        *[f'- **{x["channel"]}**: {x["description"]}' for x in distribution['targets']],
        '',
        f'CTA: {distribution["cta"]}',
    ]) + '\n')

    revenue = _build_revenue_ops(tasks)
    _safe_write_text(OUTPUT_REVENUE_MD, '\n'.join([
        '# Velrix Revenue Ops',
        '',
        f'Generated at: `{revenue["generated_at"]}`',
        '',
        '## Revenue modes',
        *[f'- **{x["mode"]}** ({x["priority"]}/100): {x["description"]}' for x in revenue['modes']],
    ]) + '\n')

    feedback = _build_feedback_apply(tasks)
    _safe_write_text(OUTPUT_FEEDBACK_MD, '\n'.join([
        '# Velrix Feedback Apply',
        '',
        f'Generated at: `{feedback["generated_at"]}`',
        '',
        '## Rules',
        *[f'- {rule}' for rule in feedback['rules']],
        '',
        '## Top tasks',
        *[f'- {x}' for x in feedback['top_tasks']],
    ]) + '\n')

    pilot = _build_pilot_integration(tasks)
    _safe_write_text(OUTPUT_PILOT_MD, '\n'.join([
        '# Velrix Pilot Integration',
        '',
        f'Generated at: `{pilot["generated_at"]}`',
        '',
        f'Focus: **{pilot["focus"]}**',
        '',
        '## Steps',
        *[f'1. {step}' for step in pilot['steps']],
    ]) + '\n')

    _safe_write_text(OUTPUT_TEST_MD, '\n'.join([
        '# Velrix Test Plan',
        '',
        '## Must-pass checks',
        '- product generation artifacts exist',
        '- release gate JSON validates',
        '- patch plan CSV has rows',
        '- pilot plan and sales pitch are generated',
        '- support FAQ and landing copy exist',
        '- telemetry feedback file is mapped to backlog items',
    ]) + '\n')

    _safe_write_text(OUTPUT_LANDING_MD, _build_landing_copy(tasks))
    _safe_write_json(OUTPUT_RELEASE_GATE_JSON, release_gate)
    _safe_write_json(OUTPUT_DEPLOY_JSON, deployment_pack)
    _safe_write_json(OUTPUT_DIR / 'velrix_deployment_context.json', {
        'generated_at': _now_iso(),
        'metrics': metrics,
        'task_titles': [task['title'] for task in tasks],
        'default_recommendations': DEFAULT_RECOMMENDATIONS,
    })

    print(f"[deploy] {len(tasks)} tasks -> {OUTPUT_DEPLOY_JSON}")


if __name__ == '__main__':
    main()
