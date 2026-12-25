from __future__ import annotations

import argparse
import html
import json
import os
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(".")
DATA_JSON = BASE_DIR / "product_dashboard.json"
DATA_MD = BASE_DIR / "product_dashboard.md"

REFRESH_LOCK = threading.Lock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _safe_json_load(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _safe_text_load(path: Path, default: str = "") -> str:
    if not path.exists():
        return default
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return default


def _maybe_refresh_dashboard() -> None:
    """
    Rebuild the dashboard cache if the local product dashboard module exists.
    This keeps the web UI aligned with the latest generated JSON/MD outputs.
    """
    try:
        from product_dashboard import run_dashboard  # type: ignore

        with REFRESH_LOCK:
            run_dashboard()
    except Exception:
        # The web UI must still work even if the generator module is missing/broken.
        return


def _load_dashboard() -> dict[str, Any]:
    _maybe_refresh_dashboard()

    data = _safe_json_load(DATA_JSON, {})
    if not isinstance(data, dict):
        data = {}

    data.setdefault("generated_at", _now_iso())
    data.setdefault("summary", {})
    data.setdefault("memory", {})
    data.setdefault("telemetry", {})
    data.setdefault("telemetry_event_counts", {})
    data.setdefault("telemetry_source_counts", {})
    data.setdefault("attribution", {})
    data.setdefault("learnings", {})
    data.setdefault("revenue_momentum", {})
    data.setdefault("feature_flags", {})
    data.setdefault("experiments", [])
    data.setdefault("backlog", [])
    data.setdefault("next_actions", [])
    data.setdefault("health", {})
    data.setdefault("support", {})
    data.setdefault("cleanup", {})
    return data


def _textify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    try:
        return json.dumps(value, ensure_ascii=False, indent=2)
    except Exception:
        return str(value)


def _esc(value: Any) -> str:
    return html.escape(_textify(value), quote=True)


def _fmt_number(value: Any) -> str:
    try:
        return f"{int(float(value)):,}"
    except Exception:
        return _esc(value)


def _kv_table(mapping: dict[str, Any], max_rows: int | None = None) -> str:
    items = list(mapping.items())
    if max_rows is not None:
        items = items[:max_rows]
    if not items:
        return '<div class="empty">Veri yok</div>'
    rows = []
    for key, value in items:
        rows.append(f"<tr><th>{_esc(key)}</th><td>{_esc(value)}</td></tr>")
    return f"<table class='kv-table'><tbody>{''.join(rows)}</tbody></table>"


def _list_table(items: list[dict[str, Any]], columns: list[tuple[str, str]], empty_text: str = "Veri yok") -> str:
    if not items:
        return f'<div class="empty">{_esc(empty_text)}</div>'
    header = "".join(f"<th>{_esc(title)}</th>" for _, title in columns)
    body_rows = []
    for item in items:
        tds = []
        for key, _ in columns:
            tds.append(f"<td>{_esc(item.get(key, ''))}</td>")
        body_rows.append(f"<tr>{''.join(tds)}</tr>")
    return f"<table><thead><tr>{header}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def _bar_list(mapping: dict[str, Any], limit: int = 10) -> str:
    if not mapping:
        return '<div class="empty">Veri yok</div>'
    cleaned: list[tuple[str, int]] = []
    for key, value in mapping.items():
        try:
            cleaned.append((str(key), int(float(value))))
        except Exception:
            continue
    cleaned.sort(key=lambda x: x[1], reverse=True)
    cleaned = cleaned[:limit]
    if not cleaned:
        return '<div class="empty">Veri yok</div>'
    max_val = max(v for _, v in cleaned) or 1
    parts = []
    for key, value in cleaned:
        pct = max(6, int((value / max_val) * 100))
        parts.append(
            "<div class='bar-row'>"
            f"<div class='bar-label'>{_esc(key)}</div>"
            f"<div class='bar-wrap'><div class='bar-fill' style='width:{pct}%'></div></div>"
            f"<div class='bar-value'>{_fmt_number(value)}</div>"
            "</div>"
        )
    return "".join(parts)


def _render_cards(summary: dict[str, Any]) -> str:
    cards = [
        ("Aktif flag", summary.get("active_flags", 0)),
        ("Deney", summary.get("experiment_count", 0)),
        ("Backlog", summary.get("backlog_count", 0)),
        ("İşlem", summary.get("next_action_count", 0)),
        ("Telemetry", summary.get("telemetry_event_total", 0)),
    ]
    out = []
    for label, value in cards:
        out.append(
            "<div class='card'>"
            f"<div class='card-label'>{_esc(label)}</div>"
            f"<div class='card-value'>{_fmt_number(value)}</div>"
            "</div>"
        )
    return "".join(out)


def _render_section(title: str, body: str, subtitle: str | None = None) -> str:
    subtitle_html = f"<div class='section-subtitle'>{_esc(subtitle)}</div>" if subtitle else ""
    return (
        "<section class='panel'>"
        f"<h2>{_esc(title)}</h2>"
        f"{subtitle_html}"
        f"{body}"
        "</section>"
    )


def _render_html(data: dict[str, Any]) -> str:
    summary = data.get("summary", {}) or {}
    memory = data.get("memory", {}) or {}
    telemetry = data.get("telemetry", {}) or {}
    attribution = data.get("attribution", {}) or {}
    learnings = data.get("learnings", {}) or {}
    momentum = data.get("revenue_momentum", {}) or {}
    flags = data.get("feature_flags", {}) or {}
    experiments = data.get("experiments", []) or []
    backlog = data.get("backlog", []) or []
    actions = data.get("next_actions", []) or []
    health = data.get("health", {}) or {}
    support = data.get("support", {}) or {}
    cleanup = data.get("cleanup", {}) or {}
    telemetry_counts = data.get("telemetry_event_counts", {}) or {}
    source_counts = data.get("telemetry_source_counts", {}) or {}
    current_focus = memory.get("current_focus", {}) or {}

    intro_boxes = [
        ("Ürün", memory.get("product_name", "Velrix")),
        ("Dominant sinyal", current_focus.get("dominant_signal", "UNKNOWN")),
        ("Ülke", current_focus.get("dominant_country", "UNKNOWN")),
        ("Şirket", current_focus.get("dominant_company", "UNKNOWN")),
        ("Hot RFQ", current_focus.get("hot_rfq", 0)),
        ("Manual lookup", current_focus.get("manual_lookup_queue", 0)),
        ("Yön", memory.get("recommended_direction", "")),
    ]
    intro = "".join(
        "<div class='mini-card'>"
        f"<div class='mini-label'>{_esc(label)}</div>"
        f"<div class='mini-value'>{_esc(value)}</div>"
        "</div>"
        for label, value in intro_boxes
    )

    telemetry_body = (
        "<div class='split-grid'>"
        "<div>"
        "<h3>Event tipleri</h3>"
        f"{_bar_list(telemetry_counts)}"
        "</div>"
        "<div>"
        "<h3>Kaynak dosyalar</h3>"
        f"{_bar_list(source_counts)}"
        "</div>"
        "</div>"
        f"<div class='subgrid'>"
        f"<div class='small-box'><strong>Snapshot satırı:</strong> {_fmt_number((telemetry.get('summary_status', {}) or {}).get('total_leads', 0))}</div>"
        f"<div class='small-box'><strong>Toplam event:</strong> {_fmt_number(summary.get('telemetry_event_total', 0))}</div>"
        f"</div>"
    )

    attributions_body = (
        "<div class='split-grid'>"
        "<div>"
        "<h3>Dönüşüm özeti</h3>"
        f"{_kv_table((attribution.get('conversion_summary', {}) or {}))}"
        "</div>"
        "<div>"
        "<h3>Öğrenimler</h3>"
        f"{_kv_table((learnings if isinstance(learnings, dict) else {'value': learnings}))}"
        "</div>"
        "</div>"
        "<div class='split-grid'>"
        "<div>"
        "<h3>Momentum</h3>"
        f"{_kv_table((momentum if isinstance(momentum, dict) else {'value': momentum}))}"
        "</div>"
        "<div>"
        "<h3>Atıf sinyalleri</h3>"
        f"{_list_table((attribution.get('top_signals', []) or []), [('signal', 'Signal'), ('count', 'Count')])}"
        "</div>"
        "</div>"
    )

    flags_body = (
        "<div class='split-grid'>"
        "<div>"
        "<h3>Feature flags</h3>"
        f"{_kv_table(flags if isinstance(flags, dict) else {'value': flags})}"
        "</div>"
        "<div>"
        "<h3>Deneyler</h3>"
        f"{_list_table((experiments if isinstance(experiments, list) else []), [('name', 'Name'), ('status', 'Status'), ('result', 'Result')])}"
        "</div>"
        "</div>"
    )

    support_body = (
        "<div class='split-grid'>"
        "<div>"
        "<h3>Tekrar eden sıkıntılar</h3>"
        f"{_list_table((support.get('recurring_pains', []) or []), [('value', 'Pain')])}"
        "</div>"
        "<div>"
        "<h3>Cevap durumu</h3>"
        f"{_kv_table((support.get('reply_status', {}) or {}))}"
        "</div>"
        "</div>"
        "<div class='split-grid'>"
        "<div>"
        "<h3>Gönderim durumu</h3>"
        f"{_kv_table((support.get('send_status', {}) or {}))}"
        "</div>"
        "<div>"
        "<h3>Takip aşaması</h3>"
        f"{_kv_table((support.get('follow_up_stage', {}) or {}))}"
        "</div>"
        "</div>"
    )

    health_body = (
        "<div class='split-grid'>"
        "<div>"
        "<h3>Health</h3>"
        f"{_kv_table((health if isinstance(health, dict) else {'value': health}))}"
        "</div>"
        "<div>"
        "<h3>Cleanup</h3>"
        f"{_kv_table((cleanup if isinstance(cleanup, dict) else {'value': cleanup}))}"
        "</div>"
        "</div>"
    )

    actions_body = _list_table(
        (actions if isinstance(actions, list) else []),
        [("priority", "Priority"), ("action", "Action"), ("reason", "Reason"), ("owner", "Owner")],
    )

    backlog_body = _list_table(
        (backlog if isinstance(backlog, list) else []),
        [("priority", "Priority"), ("epic", "Epic"), ("why", "Why")],
    )

    memory_body = (
        "<div class='split-grid'>"
        "<div>"
        "<h3>Tekrarlayan problemler</h3>"
        f"{_list_table([{'value': item} for item in (memory.get('recurring_problems', []) or [])], [('value', 'Problem')])}"
        "</div>"
        "<div>"
        "<h3>Son deneyler</h3>"
        f"{_list_table([{'value': item} for item in (memory.get('experiments', []) or [])], [('value', 'Experiment')])}"
        "</div>"
        "</div>"
    )

    generated_at = data.get("generated_at", _now_iso())
    md_preview = _safe_text_load(DATA_MD, "").strip()
    md_preview_html = html.escape(md_preview[:2500], quote=False) if md_preview else "Yok"

    return f"""<!doctype html>
<html lang=\"tr\">
<head>
  <meta charset=\"utf-8\">
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
  <meta http-equiv=\"refresh\" content=\"30\">
  <title>Velrix Hunter Dashboard</title>
  <style>
    :root {{
      --bg: #f6f7fb;
      --panel: #ffffff;
      --text: #111827;
      --muted: #6b7280;
      --border: #e5e7eb;
      --accent: #2563eb;
      --accent-soft: #dbeafe;
      --good: #16a34a;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif;
      background: var(--bg);
      color: var(--text);
    }}
    .wrap {{
      max-width: 1400px;
      margin: 0 auto;
      padding: 24px;
    }}
    .hero {{
      background: linear-gradient(135deg, #0f172a, #1d4ed8);
      color: white;
      border-radius: 22px;
      padding: 28px;
      box-shadow: 0 20px 50px rgba(15, 23, 42, .18);
      margin-bottom: 20px;
    }}
    .hero-top {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
      align-items: flex-start;
    }}
    .hero h1 {{ margin: 0 0 8px 0; font-size: 30px; }}
    .hero p {{ margin: 0; opacity: .92; line-height: 1.5; }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: rgba(255,255,255,.14);
      color: white;
      padding: 10px 14px;
      border-radius: 999px;
      font-size: 13px;
      margin-bottom: 12px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 14px;
      margin: 18px 0;
    }}
    .card, .mini-card, .panel, .small-box {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 18px;
    }}
    .card {{
      padding: 18px;
      min-height: 108px;
      box-shadow: 0 4px 18px rgba(15, 23, 42, .04);
    }}
    .card-label, .mini-label {{
      font-size: 12px;
      color: rgba(255,255,255,.78);
      text-transform: uppercase;
      letter-spacing: .06em;
      margin-bottom: 10px;
    }}
    .mini-label {{ color: var(--muted); }}
    .card-value {{
      font-size: 32px;
      font-weight: 800;
      color: #0f172a;
    }}
    .mini-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
      margin-top: 14px;
    }}
    .mini-card {{
      padding: 14px;
      border-radius: 16px;
    }}
    .mini-value {{
      font-size: 16px;
      font-weight: 650;
      line-height: 1.35;
      word-break: break-word;
    }}
    .panel {{
      padding: 18px;
      margin-bottom: 16px;
    }}
    .panel h2 {{
      margin: 0 0 6px 0;
      font-size: 22px;
    }}
    .section-subtitle {{
      color: var(--muted);
      font-size: 13px;
      margin-bottom: 14px;
    }}
    h3 {{
      margin: 0 0 10px 0;
      font-size: 15px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      overflow: hidden;
    }}
    th, td {{
      border-bottom: 1px solid var(--border);
      text-align: left;
      padding: 10px 8px;
      vertical-align: top;
      font-size: 13px;
    }}
    th {{
      color: #374151;
      background: #f9fafb;
      width: 32%;
    }}
    .kv-table th {{
      width: 34%;
    }}
    .empty {{
      color: var(--muted);
      font-size: 13px;
      padding: 10px 0;
    }}
    .split-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
    }}
    .subgrid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      margin-top: 14px;
    }}
    .small-box {{
      padding: 12px 14px;
      font-size: 13px;
      color: #1f2937;
    }}
    .bar-row {{
      display: grid;
      grid-template-columns: 1.6fr 2.5fr .5fr;
      gap: 10px;
      align-items: center;
      margin-bottom: 10px;
    }}
    .bar-label {{
      font-size: 13px;
      color: #1f2937;
      word-break: break-word;
    }}
    .bar-wrap {{
      background: #e5e7eb;
      border-radius: 999px;
      height: 10px;
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      background: linear-gradient(90deg, #2563eb, #60a5fa);
      border-radius: 999px;
    }}
    .bar-value {{
      font-size: 13px;
      text-align: right;
      color: #111827;
    }}
    .footer-note {{
      margin-top: 18px;
      color: var(--muted);
      font-size: 12px;
    }}
    .md-box {{
      background: #0b1020;
      color: #d1d5db;
      border-radius: 16px;
      padding: 14px;
      overflow: auto;
      white-space: pre-wrap;
      line-height: 1.5;
      font-size: 12px;
      border: 1px solid #111827;
    }}
    @media (max-width: 1100px) {{
      .grid, .mini-grid, .split-grid, .subgrid {{ grid-template-columns: 1fr 1fr; }}
    }}
    @media (max-width: 720px) {{
      .grid, .mini-grid, .split-grid, .subgrid {{ grid-template-columns: 1fr; }}
      .wrap {{ padding: 14px; }}
      .hero h1 {{ font-size: 24px; }}
    }}
  </style>
</head>
<body>
  <div class=\"wrap\">
    <div class=\"hero\">
      <div class=\"hero-top\">
        <div>
          <div class=\"pill\">Velrix Hunter • canlı dashboard</div>
          <h1>Operasyon ve öğrenme paneli</h1>
          <p>Bu panel, repodaki üretim çıktılarından beslenir; veri güncellendikçe kendini yeniler.</p>
        </div>
        <div>
          <div class=\"pill\">Generated at: {_esc(generated_at)}</div>
        </div>
      </div>
      <div class=\"grid\">{_render_cards(summary)}</div>
      <div class=\"mini-grid\">{intro}</div>
    </div>

    {_render_section("Executive Snapshot", _kv_table({
        "Product": memory.get("product_name", "Velrix"),
        "Dominant signal": current_focus.get("dominant_signal", "UNKNOWN"),
        "Dominant country": current_focus.get("dominant_country", "UNKNOWN"),
        "Dominant company": current_focus.get("dominant_company", "UNKNOWN"),
        "Hot RFQ": current_focus.get("hot_rfq", 0),
        "Manual lookup queue": current_focus.get("manual_lookup_queue", 0),
        "Recommended direction": memory.get("recommended_direction", ""),
    }))}

    {_render_section("Telemetry", telemetry_body)}

    {_render_section("Attribution & Momentum", attributions_body)}

    {_render_section("Feature Flags & Experiments", flags_body)}

    {_render_section("Support Intelligence", support_body)}

    {_render_section("Health & Cleanup", health_body)}

    {_render_section("Next Best Actions", actions_body)}

    {_render_section("Backlog", backlog_body)}

    {_render_section("Memory", memory_body)}

    {_render_section("Markdown preview", f"<div class='md-box'>{md_preview_html}</div>", "Last rendered product_dashboard.md preview from disk")}

    <div class=\"footer-note\">
      İpucu: başka bir terminalde <code>python orchestrator.py</code> çalışırken bu panel 30 saniyede bir otomatik tazelenir.
      API için <code>/api/dashboard</code> ve sağlık kontrolü için <code>/healthz</code> kullanılabilir.
    </div>
  </div>
</body>
</html>
"""


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "VelrixDashboard/1.0"

    def _send(self, code: int, content: str, content_type: str = "text/html; charset=utf-8") -> None:
        payload = content.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        # Keep the console clean; the dashboard itself shows the useful state.
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        try:
            if path == "/healthz":
                self._send(200, json.dumps({"ok": True, "time": _now_iso()}, ensure_ascii=False), "application/json; charset=utf-8")
                return

            if path == "/api/dashboard":
                data = _load_dashboard()
                self._send(200, json.dumps(data, ensure_ascii=False, indent=2), "application/json; charset=utf-8")
                return

            if path == "/api/raw":
                query = parse_qs(parsed.query)
                file_name = query.get("file", [""])[0]
                if not file_name:
                    self._send(400, "Missing file query param", "text/plain; charset=utf-8")
                    return
                candidate = (BASE_DIR / file_name).resolve()
                base = BASE_DIR.resolve()
                if base not in candidate.parents and candidate != base:
                    self._send(403, "Forbidden", "text/plain; charset=utf-8")
                    return
                if not candidate.exists() or not candidate.is_file():
                    self._send(404, "Not found", "text/plain; charset=utf-8")
                    return
                text = _safe_text_load(candidate, "")
                self._send(200, text, "text/plain; charset=utf-8")
                return

            if path == "/":
                data = _load_dashboard()
                self._send(200, _render_html(data))
                return

            self._send(404, "<h1>404</h1><p>Page not found.</p>")
        except Exception as exc:
            body = (
                "<html><body style='font-family:sans-serif;padding:24px;'>"
                "<h1>Dashboard error</h1>"
                f"<pre>{_esc(exc)}</pre>"
                "</body></html>"
            )
            self._send(500, body)


def main() -> None:
    parser = argparse.ArgumentParser(description="Velrix Hunter web dashboard")
    parser.add_argument("--host", default=os.getenv("VELRIX_DASHBOARD_HOST", "127.0.0.1"))
    parser.add_argument("--port", default=int(os.getenv("VELRIX_DASHBOARD_PORT", "8000")), type=int)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    server.daemon_threads = True
    print(f"Velrix dashboard running at http://{args.host}:{args.port}")
    print("API: /api/dashboard | Health: /healthz")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
