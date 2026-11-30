"""Look and motion for ProcessLens: warm paper, dark olive panels, soft yellow accents, small mono labels.

Everything visual is plain HTML, CSS and canvas drawn from the real data; no external scripts.
"""
from __future__ import annotations

import html as _h
import json

import streamlit as st

PAPER, PAPER2, INK, OLIVE, OLIVE2, MUTED, LINE = "#F8F8F1", "#EEEEE6", "#2E3024", "#3D4030", "#55583F", "#8A8C7C", "#DCDCD0"
YELLOW, YELLOW2, GOOD, WARN = "#FFF29A", "#F2DF5E", "#5E7A4A", "#B5703A"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,300;6..72,400;6..72,500&family=Inter:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, p, li, label, input, textarea {{ font-family: 'Inter', system-ui, sans-serif; }}
h1, h2, h3, .pl-serif {{ font-family: 'Newsreader', Georgia, serif !important; font-weight: 400 !important; letter-spacing: -0.01em; color:{INK}; }}
h1 {{ font-size: 2.6rem !important; line-height: 1.12 !important; }}
.block-container {{ padding-top: 3.4rem; max-width: 1240px; }}
.pl-label {{ font-family:'IBM Plex Mono', monospace; font-size:.72rem; letter-spacing:.12em; text-transform:uppercase; color:{MUTED};
            display:flex; align-items:center; gap:.5rem; margin:.2rem 0 .4rem; }}
.pl-label:before {{ content:''; width:8px; height:8px; border-radius:50%; background:{MUTED}; opacity:.7; }}
.pl-label.on:before {{ background:{INK}; opacity:1; }}
.pl-lede {{ font-size:1.08rem; color:{MUTED}; max-width: 760px; line-height:1.55; }}
.pl-card {{ background:#FFFFFB; border:1px solid {LINE}; border-radius:16px; padding:18px 20px; }}
.pl-dark {{ background:{OLIVE}; color:#F3F3EA; border-radius:18px; padding:26px; position:relative; overflow:hidden; }}
.pl-dark .pl-label {{ color:#B9BBA6; }}
.pl-pill {{ display:inline-flex; align-items:center; gap:.45rem; font-family:'IBM Plex Mono', monospace; font-size:.72rem;
           letter-spacing:.08em; text-transform:uppercase; padding:.32rem .75rem; border-radius:999px; background:{PAPER2}; color:{INK}; }}
.pl-pill.y {{ background:{YELLOW}; }} .pl-pill.d {{ background:{OLIVE}; color:#F3F3EA; }}
.pl-pill.g {{ background:#E3EBD9; color:{GOOD}; }} .pl-pill.w {{ background:#F6E5D6; color:{WARN}; }}
.pl-pill:before {{ content:''; width:7px; height:7px; border-radius:50%; background:currentColor; }}
.pl-big {{ font-family:'Newsreader', Georgia, serif; font-size:2.7rem; line-height:1; color:{INK}; }}
.pl-stat .pl-big {{ animation: plIn .7s ease both; }}
.pl-stat small {{ display:block; margin-top:.35rem; color:{MUTED}; font-size:.82rem; }}
@keyframes plIn {{ from {{ opacity:0; transform:translateY(8px); }} to {{ opacity:1; transform:none; }} }}
@keyframes plTick {{ from {{ opacity:0; transform:translateX(-6px); }} to {{ opacity:1; transform:none; }} }}
@keyframes plGrow {{ from {{ width:0; }} }}
@keyframes plDash {{ to {{ stroke-dashoffset:0; }} }}
@keyframes plRingIn {{ from {{ stroke-dashoffset:var(--c); }} }}
@keyframes plPulse {{ 0%,100% {{ box-shadow:0 0 0 0 rgba(242,223,94,.55); }} 50% {{ box-shadow:0 0 0 8px rgba(242,223,94,0); }} }}
/* buttons: soft pills, primary in yellow */
.stButton > button, .stDownloadButton > button {{ border-radius:999px !important; font-family:'IBM Plex Mono', monospace !important;
   font-size:.78rem !important; letter-spacing:.06em; text-transform:uppercase; border:1px solid {LINE} !important; background:#FFFFFB !important; color:{INK} !important;
   transition: transform .15s ease, box-shadow .15s ease; }}
.stButton > button:hover {{ transform: translateY(-1px); box-shadow:0 6px 18px rgba(46,48,36,.10); }}
.stButton > button[kind="primary"] {{ background:{YELLOW} !important; border-color:{YELLOW2} !important; }}
.stButton > button[kind="primary"]:before {{ content:''; width:7px; height:7px; border-radius:50%; background:{INK}; display:inline-block; margin-right:.55rem; }}
/* top navigation as pills */
[data-testid="stTopNavLink"] span, [data-testid="stSidebarNavLink"] span {{ font-family:'IBM Plex Mono', monospace; letter-spacing:.08em; text-transform:uppercase; font-size:.74rem; }}
div[data-testid="stMetricValue"] {{ font-family:'Newsreader', Georgia, serif; font-weight:400; }}
[data-testid="stExpander"] details {{ border-radius:14px; border-color:{LINE}; background:#FFFFFB; }}
header[data-testid="stHeader"] {{ background: transparent; }}
</style>
"""


def _frame(html: str, height: int) -> None:
    """Our own generated HTML (data only, never user input) in a script-enabled frame."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:  # older Streamlit
        import streamlit.components.v1 as components
        components.html(html, height=height)


def _svg_frame(body: str, height: int) -> None:
    """SVG is stripped by st.html, so SVG pieces get their own small frame with the same fonts and motion."""
    _frame(f"""<html><head><style>
@import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,400&family=IBM+Plex+Mono:wght@400;500&display=swap');
html,body{{margin:0;background:transparent;font-family:'IBM Plex Mono',monospace;}}
@keyframes plTick {{ from {{ opacity:0; transform:translateX(-6px); }} to {{ opacity:1; transform:none; }} }}
@keyframes plDash {{ to {{ stroke-dashoffset:0; }} }}
@keyframes plRingIn {{ from {{ stroke-dashoffset:var(--c); }} }}
</style></head><body>{body}</body></html>""", height)


def setup() -> None:
    st.html(CSS)


def label(text: str, on: bool = False) -> None:
    st.html(f"<div class='pl-label{' on' if on else ''}'>{_h.escape(text)}</div>")


def pill(text: str, kind: str = "") -> str:
    return f"<span class='pl-pill {kind}'>{_h.escape(text)}</span>"


def stats(items: list[tuple[str, str]], cols: int | None = None) -> None:
    """Big numbers with a short line under each, fading in one after another."""
    cells = "".join(f"<div class='pl-stat' style='animation-delay:{i * .08}s'><div class='pl-big' style='animation-delay:{i * .08}s'>"
                    f"{_h.escape(v)}</div><small>{_h.escape(k)}</small></div>" for i, (v, k) in enumerate(items))
    n = cols or len(items)
    st.html(f"<div style='display:grid;grid-template-columns:repeat({n},1fr);gap:18px;margin:6px 0 10px'>{cells}</div>")


def ticket_card(tid: str, title: str, steps: list[tuple[str, str]], verdict: str, verdict_kind: str, chips: list[str]) -> None:
    """The incoming ticket on a dark panel; its steps tick in one after another, then the verdict."""
    rows = "".join(
        f"<div style='display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;"
        f"border-radius:10px;background:#F1F1E8;color:{INK};margin-top:8px;font-size:.9rem;opacity:0;"
        f"animation:plTick .45s ease {0.25 + i * .45:.2f}s forwards'><span>{_h.escape(a)}</span>"
        f"<span style='font-family:IBM Plex Mono,monospace;font-size:.75rem;color:{MUTED}'>{_h.escape(b)} ✓</span></div>"
        for i, (a, b) in enumerate(steps))
    color = {"auto": YELLOW, "ask": "#E6E6DA"}.get(verdict_kind, "#E6E6DA")
    delay = 0.25 + len(steps) * .45
    chip_html = " ".join(f"<span style='font-family:IBM Plex Mono,monospace;font-size:.68rem;letter-spacing:.06em;"
                         f"padding:3px 8px;border-radius:6px;background:#EAEAE0;color:{OLIVE2}'>{_h.escape(c)}</span>" for c in chips)
    blocks = "".join(f"<div style='position:absolute;left:{x}%;top:{y}%;width:{w}px;height:{h}px;border-radius:6px;"
                     f"background:rgba(255,255,255,.06)'></div>"
                     for x, y, w, h in ((4, 8, 120, 46), (70, 6, 150, 60), (8, 70, 90, 70), (78, 64, 130, 40), (40, 84, 110, 36),
                                        (88, 30, 60, 60), (2, 40, 70, 40)))
    st.html(f"""
<div class='pl-dark' style='padding:46px 24px;min-height:360px'>{blocks}
  <div style='position:relative;max-width:560px;margin:0 auto;background:#FAFAF4;border-radius:16px;padding:18px 18px 16px;
              box-shadow:0 24px 60px rgba(0,0,0,.28);animation:plIn .5s ease both'>
    <div style='font-family:IBM Plex Mono,monospace;font-size:.7rem;letter-spacing:.1em;color:{MUTED}'>INCOMING TICKET · {_h.escape(tid)}</div>
    <div class='pl-serif' style='font-size:1.35rem;margin:4px 0 8px;color:{INK}'>{_h.escape(title)}</div>
    <div style='display:flex;flex-wrap:wrap;gap:6px'>{chip_html}</div>
    {rows}
    <div style='margin-top:12px;padding:12px 14px;border-radius:12px;background:{color};color:{INK};font-weight:500;opacity:0;
                animation:plTick .5s ease {delay:.2f}s forwards{', plPulse 1.8s ease ' + f'{delay + .5:.2f}s 2' if verdict_kind == 'auto' else ''}'>
      {verdict}</div>
  </div>
</div>""")


def journey(nodes: list[tuple[str, str]], ok: bool) -> None:
    """The ticket's real path: nodes drawn left to right, the line drawing itself between them."""
    n = len(nodes)
    w = 760
    xs = [60 + i * (w - 120) / max(1, n - 1) for i in range(n)]
    path = " ".join(f"{'M' if i == 0 else 'L'} {x:.0f} 60" for i, x in enumerate(xs))
    length = xs[-1] - xs[0] + 1
    circles = "".join(
        f"<g style='opacity:0;animation:plTick .4s ease {0.3 + i * .55:.2f}s forwards'>"
        f"<circle cx='{x:.0f}' cy='60' r='{16 if i == n - 1 else 11}' fill='{(YELLOW if ok else '#F0D9C6') if i == n - 1 else OLIVE}'"
        f" stroke='{INK if i == n - 1 else OLIVE}' stroke-width='1.5'/>"
        f"<text x='{x:.0f}' y='100' text-anchor='middle' font-family='IBM Plex Mono, ui-monospace, monospace' font-size='11' fill='{INK}'>{_h.escape(a)}</text>"
        f"<text x='{x:.0f}' y='28' text-anchor='middle' font-family='IBM Plex Mono, ui-monospace, monospace' font-size='10' fill='{MUTED}'>{_h.escape(b)}</text></g>"
        for i, (x, (a, b)) in enumerate(zip(xs, nodes)))
    _svg_frame(f"""<svg viewBox='0 0 {w} 120' preserveAspectRatio='xMidYMid meet' style='width:100%;height:132px;background:#FFFFFB;border:1px solid {LINE};border-radius:16px;box-sizing:border-box'>
<path d='{path}' fill='none' stroke='{OLIVE2}' stroke-width='2' stroke-dasharray='{length:.0f}' stroke-dashoffset='{length:.0f}'
 style='animation:plDash {0.55 * n:.2f}s ease .3s forwards'/>{circles}</svg>""", 150)


def ring(value: float, text: str, sub: str, color: str = OLIVE, size: int = 150) -> str:
    """An animated ring gauge (0..1), returned as HTML so several can sit in one row."""
    r = 52
    c = 2 * 3.14159 * r
    off = c * (1 - max(0.0, min(1.0, value)))
    return f"""<div style='text-align:center'><svg width='{size}' height='{size}' viewBox='0 0 130 130'>
<circle cx='65' cy='65' r='{r}' fill='none' stroke='{PAPER2}' stroke-width='12'/>
<circle cx='65' cy='65' r='{r}' fill='none' stroke='{color}' stroke-width='12' stroke-linecap='round' transform='rotate(-90 65 65)'
 stroke-dasharray='{c:.1f}' style='stroke-dashoffset:{off:.1f};--c:{c:.1f};animation:plRingIn 1s ease both'/>
<text x='65' y='71' text-anchor='middle' font-family='Newsreader, Georgia, serif' font-size='26' fill='{INK}'>{_h.escape(text)}</text></svg>
<div style='font-family:IBM Plex Mono,monospace;font-size:.7rem;letter-spacing:.1em;text-transform:uppercase;color:{MUTED}'>{_h.escape(sub)}</div></div>"""


def rings(items: list[str]) -> None:
    _svg_frame(f"<div style='display:grid;grid-template-columns:repeat({len(items)},1fr);gap:8px'>{''.join(items)}</div>", 200)


def bars(rows: list[tuple[str, float, str]], color: str = OLIVE) -> None:
    """Horizontal bars that grow in, with the value written at the end."""
    out = "".join(
        f"<div style='display:grid;grid-template-columns:150px 1fr 64px;align-items:center;gap:10px;margin:7px 0'>"
        f"<span style='font-family:IBM Plex Mono,monospace;font-size:.74rem;color:{MUTED};text-transform:uppercase;letter-spacing:.06em'>{_h.escape(a)}</span>"
        f"<div style='height:12px;background:{PAPER2};border-radius:99px;overflow:hidden'><div style='height:100%;width:{max(0, min(1, v)) * 100:.1f}%;"
        f"background:{color if i == 0 else OLIVE2};border-radius:99px;animation:plGrow .9s ease {i * .1:.1f}s both'></div></div>"
        f"<span style='font-family:Newsreader,serif;font-size:1.1rem;color:{INK}'>{_h.escape(t)}</span></div>"
        for i, (a, v, t) in enumerate(rows))
    st.html(f"<div>{out}</div>")


def constellation(points: list[dict], height: int = 430) -> None:
    """A slowly turning 3D map of real tickets: each dot is a later ticket, grouped by the team that resolved it.
    Yellow dots were routed with no person; drag to turn it."""
    data = json.dumps(points)
    _frame(f"""
<div id='wrap' style='position:relative;width:100%;height:{height}px;background:{OLIVE};border-radius:18px;overflow:hidden;cursor:grab'>
<canvas id='c' style='width:100%;height:100%'></canvas>
<div style='position:absolute;left:18px;bottom:14px;font-family:IBM Plex Mono,monospace;font-size:11px;letter-spacing:.1em;color:#C9CBB6'>
 <span style='display:inline-block;width:8px;height:8px;border-radius:50%;background:{YELLOW};margin-right:6px'></span>ROUTED WITH NO PERSON
 <span style='display:inline-block;width:8px;height:8px;border-radius:50%;background:#D7D8C8;margin:0 6px 0 16px'></span>SENT TO A DISPATCHER
 <span style='margin-left:16px;opacity:.7'>DRAG TO TURN</span></div>
</div>
<script>
const P = {data};
const cv = document.getElementById('c'), ctx = cv.getContext('2d');
function fit(){{ const r = cv.getBoundingClientRect(); cv.width = r.width*devicePixelRatio; cv.height = r.height*devicePixelRatio; }}
fit(); addEventListener('resize', fit);
let a = 0.6, b = -0.35, drag = null, t0 = performance.now();
cv.addEventListener('pointerdown', e => {{ drag = [e.clientX, e.clientY, a, b]; cv.style.cursor='grabbing'; }});
addEventListener('pointerup', () => {{ drag = null; cv.style.cursor='grab'; }});
addEventListener('pointermove', e => {{ if (!drag) return; a = drag[2] + (e.clientX-drag[0])/180; b = Math.max(-1.2, Math.min(1.2, drag[3] + (e.clientY-drag[1])/180)); }});
function frame(t){{
  const W = cv.width, H = cv.height, s = Math.min(W, H) * 0.42, k = Math.min(1, (t - t0) / 1800), ease = 1 - Math.pow(1-k, 3);
  if (!drag) a += 0.0022;
  ctx.clearRect(0,0,W,H);
  const ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b);
  const pts = P.map(p => {{
    const x0 = p.sx + (p.x - p.sx)*ease, y0 = p.sy + (p.y - p.sy)*ease, z0 = p.sz + (p.z - p.sz)*ease;
    let x = x0*ca - z0*sa, z = x0*sa + z0*ca, y = y0*cb - z*sb; z = y0*sb + z*cb;
    const f = 2.6/(2.6+z); return [W/2 + x*s*f, H/2 + y*s*f, z, f, p];
  }}).sort((u,v) => v[2]-u[2]);
  for (const [X,Y,Z,F,p] of pts) {{
    ctx.globalAlpha = 0.35 + 0.65*(1-(Z+1)/2);
    ctx.fillStyle = p.auto ? '{YELLOW}' : '#D7D8C8';
    ctx.beginPath(); ctx.arc(X, Y, (p.auto ? 2.6 : 1.9)*F*devicePixelRatio, 0, 6.283); ctx.fill();
  }}
  ctx.globalAlpha = 1;
  requestAnimationFrame(frame);
}}
requestAnimationFrame(frame);
</script>""", height + 6)
