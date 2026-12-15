"""Visual layer: CSS animations, KPI tiles, chart styling. No business logic."""
import base64
from html import escape
from pathlib import Path
from typing import Iterator

ICON = Path(__file__).resolve().parent.parent / "assets" / "logo.svg"

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
@property --n{syntax:'<integer>';initial-value:0;inherits:false}
html,body,.stApp,.stApp button,.stApp input,.stApp textarea,.stApp label,.stApp [data-baseweb],.stApp [data-testid="stMarkdownContainer"]{
 font-family:Inter,system-ui,-apple-system,'Segoe UI',sans-serif!important}
.stApp{color:#0F172A;font-size:15px;line-height:1.6;font-feature-settings:"tnum","cv11";-webkit-font-smoothing:antialiased}
.stApp h2,.stApp h3{font-weight:650;letter-spacing:-.02em}
.stApp code,.stApp pre{font-family:'JetBrains Mono',ui-monospace,monospace!important;font-size:13px;line-height:1.7}
.brand{display:flex;align-items:center;gap:16px;animation:up .5s ease backwards}
.brand img{width:54px;height:54px;border-radius:14px;box-shadow:0 8px 20px rgba(13,148,136,.28)}
.stApp{background:linear-gradient(180deg,#F4F7FA,#ECF1F6)}
section[data-testid="stSidebar"]{background:#fff;border-right:1px solid #E5E9F0}
h1.ti{font-size:34px;line-height:1.1;font-weight:700;letter-spacing:-.03em;margin:0;padding:0;animation:up .5s ease backwards}
h1.ti::after{content:"";display:block;height:4px;width:64px;margin-top:10px;border-radius:4px;background:#0D9488;animation:grow .9s ease backwards}
p.sub{color:#64748B;margin:8px 0 20px;animation:up .5s .1s ease backwards}
.kc{position:relative;overflow:hidden;background:#fff;border:1px solid #E5E9F0;border-radius:14px;padding:14px 16px;min-height:92px;
 box-shadow:0 1px 2px rgba(15,23,42,.04);animation:up .5s ease backwards;transition:transform .2s,box-shadow .2s,border-color .2s}
.kc::before{content:"";position:absolute;left:0;top:0;height:3px;width:100%;background:#0D9488;transform-origin:left;animation:grow .8s .3s ease backwards}
.kc:hover{transform:translateY(-3px);box-shadow:0 10px 28px rgba(15,23,42,.09);border-color:#99D5CF}
.kc.r::before{background:#DC2626}.kc.g::before{background:#16A34A}
.kl{font-size:12px;font-weight:500;color:#64748B}
.kv{font-size:28px;font-weight:650;letter-spacing:-.02em;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.kc.r .kv{color:#B91C1C}.kc.g .kv{color:#15803D}
.kc.r .kv::before{content:"";display:inline-block;width:9px;height:9px;margin-right:8px;border-radius:50%;background:#DC2626;animation:ping 1.5s ease-out infinite}
.cnt{--n:var(--to);counter-reset:n var(--n);animation:cnt 1.1s ease-out}
.cnt::after{content:counter(n)}
.d1{animation-delay:.05s}.d2{animation-delay:.12s}.d3{animation-delay:.19s}.d4{animation-delay:.26s}.d5{animation-delay:.33s}
div[data-baseweb="tab-panel"]{animation:fade .45s ease backwards}
button[data-baseweb="tab"]{font-weight:500;transition:color .2s}
[data-testid="stDataFrame"]{border:1px solid #E5E9F0;border-radius:12px;overflow:hidden;background:#fff}
[data-testid="stAlert"]{border-radius:12px}
.stButton>button,.stDownloadButton>button{background:#0D9488;color:#fff;border:0;border-radius:10px;font-weight:600;padding:.5rem 1.1rem;
 transition:transform .15s,box-shadow .15s,background .15s}
.stButton>button:hover,.stDownloadButton>button:hover{background:#0F766E;color:#fff;transform:translateY(-1px);box-shadow:0 6px 16px rgba(13,148,136,.3)}
.stButton>button:active,.stDownloadButton>button:active{transform:scale(.97)}
@keyframes up{from{opacity:0;transform:translateY(10px)}}
@keyframes fade{from{opacity:0}}
@keyframes grow{from{transform:scaleX(0)}}
@keyframes ping{0%{box-shadow:0 0 0 0 rgba(220,38,38,.5)}80%,100%{box-shadow:0 0 0 9px rgba(220,38,38,0)}}
@keyframes cnt{from{--n:0}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

def header() -> str:
    """Logo + name + tagline as HTML (logo embedded so it needs no file hosting)."""
    uri = base64.b64encode(ICON.read_bytes()).decode()
    return (f"<div class='brand'><img alt='SupplyIQ logo' src='data:image/svg+xml;base64,{uri}'>"
            "<div><h1 class='ti'>SupplyIQ</h1></div></div>"
            "<p class='sub'>Forecast demand, protect stock and rank suppliers.</p>")

def inject() -> None:
    import streamlit as st
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

def card(label: str, value, tone: str = "", i: int = 1) -> str:
    """KPI tile. Integers count up from 0; text is HTML-escaped (data comes from uploads)."""
    if isinstance(value, int):
        body = f"<style>.c{i}{{--to:{value}}}</style><div class='kv cnt c{i}'></div>"
    else:
        body = f"<div class='kv'>{escape(str(value))}</div>"
    return f"<div class='kc {tone} d{i}'><div class='kl'>{escape(label)}</div>{body}</div>"

def style(fig):
    """Clean chart look with range slider, unified hover and smooth transitions."""
    fig.update_layout(template="simple_white", font=dict(family="Inter", size=12, color="#0F172A"),
        colorway=["#0F172A", "#F59E0B", "#0D9488"], hovermode="x unified", margin=dict(l=8, r=8, t=24, b=8),
        legend=dict(orientation="h", y=1.12), transition=dict(duration=500, easing="cubic-in-out"),
        xaxis=dict(rangeslider=dict(visible=True, thickness=.06), gridcolor="#E5E9F0"),
        yaxis=dict(gridcolor="#E5E9F0", showgrid=True))
    if len(fig.data) > 2:
        fig.data[2].line.dash = "dot"
    return fig

def typewriter(text: str, delay: float = .012) -> Iterator[str]:
    """Stream text word by word for st.write_stream."""
    import time
    for word in text.split(" "):
        yield word + " "
        time.sleep(delay)
