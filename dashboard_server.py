from __future__ import annotations

import argparse
import html
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(".")
DATA_JSON = BASE_DIR / "product_dashboard.json"
DATA_MD = BASE_DIR / "product_dashboard.md"
LOCK = threading.Lock()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def safe_text(path: Path, default: str = "") -> str:
    if not path.exists():
        return default
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return default


def maybe_refresh() -> None:
    try:
        from product_dashboard import run_dashboard  # type: ignore
        with LOCK:
            run_dashboard()
    except Exception:
        pass


def load_data() -> dict[str, Any]:
    maybe_refresh()
    data = safe_json(DATA_JSON, {})
    if not isinstance(data, dict):
        data = {}
    defaults = {
        "generated_at": now_iso(),
        "summary": {},
        "memory": {},
        "telemetry": {},
        "telemetry_event_counts": {},
        "telemetry_source_counts": {},
        "attribution": {},
        "learnings": {},
        "revenue_momentum": {},
        "feature_flags": {},
        "experiments": [],
        "backlog": [],
        "next_actions": [],
        "health": {},
        "support": {},
        "cleanup": {},
        "sales_readiness": {},
    }
    for k, v in defaults.items():
        data.setdefault(k, v)
    return data


def esc(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return html.escape(str(value), quote=True)
    try:
        return html.escape(json.dumps(value, ensure_ascii=False, indent=2), quote=True)
    except Exception:
        return html.escape(str(value), quote=True)


def num(value: Any) -> str:
    try:
        return f"{int(float(value)):,}"
    except Exception:
        return esc(value)


def m(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def l(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def kv_table(mapping: dict[str, Any], max_rows: int | None = None) -> str:
    items = list(mapping.items())
    if max_rows is not None:
        items = items[:max_rows]
    if not items:
        return '<div class="empty">Veri yok</div>'
    rows = "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in items)
    return f"<table class='kv'><tbody>{rows}</tbody></table>"


def list_table(items: list[dict[str, Any]], columns: list[tuple[str, str]], empty_text: str = "Veri yok") -> str:
    if not items:
        return f'<div class="empty">{esc(empty_text)}</div>'
    head = "".join(f"<th>{esc(title)}</th>" for _, title in columns)
    rows = []
    for item in items:
        cells = "".join(f"<td>{esc(item.get(key, ''))}</td>" for key, _ in columns)
        rows.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def bar_list(mapping: dict[str, Any], limit: int = 10) -> str:
    rows: list[tuple[str, int]] = []
    for k, v in mapping.items():
        try:
            rows.append((str(k), int(float(v))))
        except Exception:
            continue
    rows.sort(key=lambda x: x[1], reverse=True)
    rows = rows[:limit]
    if not rows:
        return '<div class="empty">Veri yok</div>'
    mx = max(v for _, v in rows) or 1
    out = []
    for label, value in rows:
        pct = max(6, int((value / mx) * 100))
        out.append(
            f"<div class='bar-row'><div class='bar-label'>{esc(label)}</div>"
            f"<div class='bar-wrap'><div class='bar-fill' style='width:{pct}%'></div></div>"
            f"<div class='bar-value'>{num(value)}</div></div>"
        )
    return "".join(out)


def section(title: str, body: str, subtitle: str = "") -> str:
    sub = f"<div class='sub'>{esc(subtitle)}</div>" if subtitle else ""
    return f"<section class='panel'><h2>{esc(title)}</h2>{sub}{body}</section>"


def chip(text: Any, cls: str = "soft") -> str:
    return f"<span class='chip {cls}'>{esc(text)}</span>"


def render(data: dict[str, Any]) -> str:
    summary = m(data.get("summary"))
    memory = m(data.get("memory"))
    telemetry = m(data.get("telemetry"))
    attribution = m(data.get("attribution"))
    learnings = m(data.get("learnings"))
    momentum = m(data.get("revenue_momentum"))
    flags = m(data.get("feature_flags"))
    readiness = m(data.get("sales_readiness"))
    experiments = [m(x) for x in l(data.get("experiments"))]
    backlog = [m(x) for x in l(data.get("backlog"))]
    actions = [m(x) for x in l(data.get("next_actions"))]
    health = m(data.get("health"))
    support = m(data.get("support"))
    cleanup = m(data.get("cleanup"))
    t_counts = m(data.get("telemetry_event_counts"))
    s_counts = m(data.get("telemetry_source_counts"))
    focus = m(memory.get("current_focus"))

    product = memory.get("product_name", "Velrix")
    generated_at = data.get("generated_at", now_iso())
    md_preview = safe_text(DATA_MD).strip()
    md_preview = html.escape(md_preview[:2600], quote=False) if md_preview else "Henüz yok."

    cards = [
        ("Aktif flag", summary.get("active_flags", 0)),
        ("Deney", summary.get("experiment_count", 0)),
        ("Backlog", summary.get("backlog_count", 0)),
        ("İşlem", summary.get("next_action_count", 0)),
        ("Telemetry", summary.get("telemetry_event_total", 0)),
        ("Hazırlık", readiness.get("score", summary.get("sales_readiness_score", 0))),
    ]
    card_html = "".join(
        f"<div class='card'><div class='card-label'>{esc(label)}</div><div class='card-value'>{num(value)}</div></div>"
        for label, value in cards
    )

    intro = "".join(
        f"<div class='mini'><div class='mini-label'>{esc(label)}</div><div class='mini-value'>{esc(value)}</div></div>"
        for label, value in [
            ("Şirket", focus.get("dominant_company", "UNKNOWN")),
            ("Ülke", focus.get("dominant_country", "UNKNOWN")),
            ("Dominant sinyal", focus.get("dominant_signal", "UNKNOWN")),
            ("Hot RFQ", focus.get("hot_rfq", 0)),
            ("Action queue", focus.get("action_queue", 0)),
            ("Yön", memory.get("recommended_direction", "")),
        ]
    )

    readiness_box = kv_table(readiness)
    if readiness_box == '<div class="empty">Veri yok</div>':
        readiness_box = f"""
        <div class='readiness'>
          <div><span>Skor</span><strong>{num(summary.get("sales_readiness_score", 0))}</strong></div>
          <div><span>Backlog</span><strong>{num(summary.get("backlog_count", 0))}</strong></div>
          <div><span>Telemetry</span><strong>{num(summary.get("telemetry_event_total", 0))}</strong></div>
        </div>
        """

    hero = f"""
    <div class="hero">
      <div>
        <div class="eyebrow">Velrix Hunter • sales-ready cockpit</div>
        <h1>Canlı satış zekâsı ve operasyon paneli</h1>
        <p>Tek ekranda sinyal akışı, backlog, öğrenme ve sağlık durumunu gösteren temiz bir ürün yüzeyi. Veri yenilendikçe panel de kendini yeniler.</p>
        <div class="chips">
          {chip("LIVE","good")}
          {chip(f"Generated: {generated_at}","soft")}
          {chip(product,"soft")}
        </div>
      </div>
      <div class="hero-right">
        <div class="stat"><span>Son güncelleme</span><strong>{esc(generated_at)}</strong></div>
        <div class="stat"><span>Ürün odağı</span><strong>{esc(product)}</strong></div>
        <div class="stat"><span>Dominant sinyal</span><strong>{esc(focus.get('dominant_signal', 'UNKNOWN'))}</strong></div>
      </div>
    </div>
    """

    top_strip = f"""
    <div class="topstrip">
      {''.join(chip(x, "soft") for x in [
          f"Product: {product}",
          f"Country: {focus.get('dominant_country', 'UNKNOWN')}",
          f"Company: {focus.get('dominant_company', 'UNKNOWN')}",
          f"Hot RFQ: {focus.get('hot_rfq', 0)}",
          f"Manual lookup: {focus.get('manual_lookup_queue', 0)}",
      ])}
    </div>
    """

    snapshot = f"""
    <div class="split">
      <div>
        <h3>Yapılan iş</h3>
        {kv_table({
            "Product": product,
            "Dominant signal": focus.get("dominant_signal", "UNKNOWN"),
            "Dominant country": focus.get("dominant_country", "UNKNOWN"),
            "Dominant company": focus.get("dominant_company", "UNKNOWN"),
            "Hot RFQ": focus.get("hot_rfq", 0),
            "Manual lookup queue": focus.get("manual_lookup_queue", 0),
            "Recommended direction": memory.get("recommended_direction", ""),
        })}
      </div>
      <div>
        <h3>Satış hazırlığı</h3>
        {readiness_box}
      </div>
    </div>
    """

    telemetry_body = f"""
    <div class="split">
      <div><h3>Event tipleri</h3>{bar_list(t_counts)}</div>
      <div><h3>Kaynak dosyalar</h3>{bar_list(s_counts)}</div>
    </div>
    <div class="smallrow">
      <div class="smallbox"><strong>Toplam event:</strong> {num(summary.get("telemetry_event_total", 0))}</div>
      <div class="smallbox"><strong>Snapshot satırı:</strong> {num(m(telemetry.get("summary_status")).get("total_leads", 0))}</div>
    </div>
    """

    attr_body = f"""
    <div class="split">
      <div><h3>Dönüşüm özeti</h3>{kv_table(m(attribution.get("conversion_summary")))}</div>
      <div><h3>Öğrenimler</h3>{kv_table(learnings)}</div>
    </div>
    <div class="split">
      <div><h3>Momentum</h3>{kv_table(momentum)}</div>
      <div><h3>Atıf sinyalleri</h3>{list_table(l(attribution.get("top_signals")), [("signal", "Signal"), ("count", "Count")])}</div>
    </div>
    """

    flags_body = f"""
    <div class="split">
      <div><h3>Feature flags</h3>{kv_table(flags)}</div>
      <div><h3>Deneyler</h3>{list_table(experiments, [("name", "Name"), ("status", "Status"), ("result", "Result")])}</div>
    </div>
    """

    support_body = f"""
    <div class="split">
      <div><h3>Tekrar eden sıkıntılar</h3>{list_table([m(x) for x in l(support.get("recurring_pains"))], [("value", "Pain")])}</div>
      <div><h3>Cevap durumu</h3>{kv_table(m(support.get("reply_status")))}</div>
    </div>
    <div class="split">
      <div><h3>Gönderim durumu</h3>{kv_table(m(support.get("send_status")))}</div>
      <div><h3>Takip aşaması</h3>{kv_table(m(support.get("follow_up_stage")))}</div>
    </div>
    """

    health_body = f"""
    <div class="split">
      <div><h3>Health</h3>{kv_table(health)}</div>
      <div><h3>Cleanup</h3>{kv_table(cleanup)}</div>
    </div>
    """

    actions_body = list_table(actions, [("priority", "Priority"), ("action", "Action"), ("reason", "Reason"), ("owner", "Owner")])
    backlog_body = list_table(backlog, [("priority", "Priority"), ("epic", "Epic"), ("why", "Why"), ("status", "Status")])
    memory_body = f"""
    <div class="split">
      <div><h3>Tekrarlayan problemler</h3>{list_table([{"value": item} for item in l(memory.get("recurring_problems"))], [("value", "Problem")])}</div>
      <div><h3>Son deneyler</h3>{list_table([{"value": item} for item in l(memory.get("experiments"))], [("value", "Experiment")])}</div>
    </div>
    """

    return f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="30">
  <title>Velrix Hunter Dashboard</title>
  <style>
    :root {{
      --bg:#07111f; --panel:rgba(255,255,255,.06); --panel2:rgba(255,255,255,.09); --text:#e8f1ff;
      --muted:#9eb3d1; --border:rgba(255,255,255,.08); --accent:#6ea8fe; --accent2:#8b5cf6; --good:#34d399;
      --shadow:0 18px 60px rgba(0,0,0,.28);
    }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
      color:var(--text); background:
      radial-gradient(circle at top left, rgba(110,168,254,.18), transparent 28%),
      radial-gradient(circle at top right, rgba(139,92,246,.18), transparent 26%),
      linear-gradient(180deg,#050b14 0%, #07111f 100%); }}
    .wrap {{ max-width:1480px; margin:0 auto; padding:24px; }}
    .hero, .panel, .card, .mini, .smallbox, .stat {{ border:1px solid var(--border); background:linear-gradient(180deg, rgba(255,255,255,.07), rgba(255,255,255,.03)); box-shadow:var(--shadow); backdrop-filter:blur(8px); }}
    .hero {{ border-radius:28px; padding:28px; display:grid; grid-template-columns:1.5fr 1fr; gap:24px; margin-bottom:18px; }}
    .eyebrow {{ color:#c7d7ef; font-size:12px; letter-spacing:.12em; text-transform:uppercase; margin-bottom:12px; }}
    h1 {{ margin:0 0 10px 0; font-size:clamp(30px,4vw,48px); line-height:1.06; letter-spacing:-.03em; }}
    p {{ margin:0; color:var(--muted); line-height:1.65; font-size:15px; max-width:70ch; }}
    .chips, .topstrip {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:18px; }}
    .chip {{ display:inline-flex; align-items:center; gap:8px; border-radius:999px; padding:8px 12px; font-size:12px; border:1px solid var(--border); background:rgba(255,255,255,.06); }}
    .chip.good {{ background:rgba(52,211,153,.12); color:#c7ffe7; border-color:rgba(52,211,153,.24); }}
    .chip.soft {{ color:#d8e5f7; }}
    .hero-right {{ display:grid; gap:12px; align-content:start; }}
    .stat {{ border-radius:18px; padding:16px 18px; }}
    .stat span, .mini-label, .card-label, .sub {{ color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:.08em; }}
    .stat strong {{ display:block; margin-top:8px; font-size:18px; line-height:1.4; word-break:break-word; }}
    .grid {{ display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:14px; margin-bottom:18px; }}
    .card {{ border-radius:20px; padding:18px; min-height:108px; }}
    .card-value {{ font-size:32px; font-weight:800; letter-spacing:-.03em; }}
    .mini-grid {{ display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:12px; margin-bottom:16px; }}
    .mini {{ border-radius:20px; padding:14px 14px 16px; }}
    .mini-value {{ margin-top:8px; font-size:15px; font-weight:650; line-height:1.35; word-break:break-word; }}
    .panel {{ border-radius:22px; padding:20px; margin-bottom:16px; }}
    .panel h2 {{ margin:0 0 8px 0; font-size:22px; letter-spacing:-.02em; }}
    .split {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
    .smallrow {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-top:14px; }}
    .smallbox {{ border-radius:16px; padding:14px 16px; color:#f0f6ff; }}
    .smallbox strong {{ color:#fff; }}
    table {{ width:100%; border-collapse:collapse; }}
    th, td {{ border-bottom:1px solid var(--border); text-align:left; padding:11px 8px; font-size:13px; vertical-align:top; }}
    th {{ color:#cfe0f8; background:rgba(255,255,255,.03); width:34%; }}
    .kv th {{ width:38%; }}
    .empty {{ color:var(--muted); font-size:13px; padding:10px 0; }}
    .bar-row {{ display:grid; grid-template-columns:1.5fr 2.5fr .5fr; gap:10px; align-items:center; margin-bottom:10px; }}
    .bar-label {{ color:#e8f0fb; font-size:13px; word-break:break-word; }}
    .bar-wrap {{ height:11px; border-radius:999px; background:rgba(255,255,255,.08); overflow:hidden; }}
    .bar-fill {{ height:100%; border-radius:999px; background:linear-gradient(90deg,var(--accent),var(--accent2)); }}
    .bar-value {{ text-align:right; color:#dbe7f8; font-size:13px; }}
    .readiness {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; }}
    .readiness div {{ border:1px solid var(--border); background:rgba(255,255,255,.05); border-radius:16px; padding:16px; }}
    .readiness span {{ display:block; color:var(--muted); text-transform:uppercase; letter-spacing:.08em; font-size:11px; margin-bottom:8px; }}
    .readiness strong {{ font-size:24px; line-height:1.1; }}
    .preview-box {{ border-radius:18px; background:#030712; border:1px solid rgba(255,255,255,.08); padding:16px; white-space:pre-wrap; font-size:12.5px; line-height:1.55; color:#d5dfef; max-height:380px; overflow:auto; }}
    .footer-note {{ color:var(--muted); font-size:12px; margin:16px 4px 6px; line-height:1.5; }}
    @media (max-width: 1220px) {{
      .hero {{ grid-template-columns:1fr; }}
      .grid, .mini-grid {{ grid-template-columns:repeat(3,minmax(0,1fr)); }}
    }}
    @media (max-width: 760px) {{
      .wrap {{ padding:14px; }}
      .grid, .mini-grid, .split, .smallrow, .readiness {{ grid-template-columns:1fr; }}
      .hero {{ padding:18px; }}
      .panel {{ padding:16px; }}
      .card-value {{ font-size:28px; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    {hero}
    <div class="grid">{card_html}</div>
    <div class="mini-grid">{intro}</div>
    {top_strip}

    {section("Executive Snapshot", snapshot, "Tek bakışta durum", "snapshot")}
    {section("Pipeline intelligence", telemetry_body, "Sinyal akışı ve kaynak yoğunluğu", "telemetry")}
    {section("Attribution & learning", attr_body, "Hangi hamle ne işe yaradı?", "learning")}
    {section("Feature flags & experiments", flags_body, "Kontrollü büyüme ve deney takibi", "experiments")}
    {section("Support intelligence", support_body, "Satış ve operasyon notları", "support")}
    {section("Operational health", health_body, "Sağlık ve temizlik", "health")}
    {section("Next best actions", actions_body, "Hemen yapılacaklar", "actions")}
    {section("Backlog", backlog_body, "Ürün ve gelir için sıradaki işler", "backlog")}
    {section("Memory", memory_body, "Tekrarlayan problem ve öğrenmeler", "memory")}
    {section("Markdown preview", f'<div class="preview-box">{md_preview}</div>', "Üretilen özet dosyası", "preview")}

    <div class="footer-note">
      İpucu: bu panel <code>product_dashboard.json</code> ve <code>product_dashboard.md</code> üzerinden kendini yeniler.
      Arka plan verisini üretmek için başka bir terminalde <code>python orchestrator.py</code> çalıştırabilirsin.
    </div>
  </div>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "VelrixDashboard/3.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def send(self, code: int, body: str, ctype: str = "text/html; charset=utf-8") -> None:
        payload = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            if path == "/":
                self.send(200, render(load_data()))
                return
            if path == "/healthz":
                self.send(200, json.dumps({"ok": True, "time": now_iso()}, ensure_ascii=False), "application/json; charset=utf-8")
                return
            if path == "/api/dashboard":
                self.send(200, json.dumps(load_data(), ensure_ascii=False, indent=2), "application/json; charset=utf-8")
                return
            if path == "/api/raw":
                file_name = parse_qs(parsed.query).get("file", [""])[0]
                if not file_name:
                    self.send(400, "Missing file query param", "text/plain; charset=utf-8")
                    return
                candidate = (BASE_DIR / file_name).resolve()
                base = BASE_DIR.resolve()
                if base not in candidate.parents and candidate != base:
                    self.send(403, "Forbidden", "text/plain; charset=utf-8")
                    return
                if not candidate.exists() or not candidate.is_file():
                    self.send(404, "Not found", "text/plain; charset=utf-8")
                    return
                self.send(200, safe_text(candidate, ""), "text/plain; charset=utf-8")
                return
            self.send(404, "<h1>404</h1><p>Page not found.</p>")
        except Exception as exc:
            self.send(500, f"<html><body style='font-family:sans-serif;padding:24px;'><h1>Dashboard error</h1><pre>{esc(exc)}</pre></body></html>")


def main() -> None:
    parser = argparse.ArgumentParser(description="Velrix Hunter web dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), Handler)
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
