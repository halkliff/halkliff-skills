"""Deterministic offline report. All controls filter the existing projection locally."""

import base64
import hashlib
from html import escape

from .settings import digest, encode


STYLE = """*{box-sizing:border-box}body{margin:0;background:#f6f6f2;color:#172d33;font:16px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:clamp(1rem,4vw,3.5rem)}h1,h2,h3,p{margin:0}h1{font-size:clamp(2rem,5vw,3.8rem);letter-spacing:-.045em;line-height:1.15}
h2{margin:1.8rem 0 .35rem;font-size:1.25rem}h3{font-size:1.12rem}
small,.dim{color:#53666c}code{font-size:.88em}a{color:#006d69}a:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #dc8441}
header{overflow-wrap:anywhere;border-top:5px solid #176c63;padding-top:1rem;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:end;gap:1rem}
label,.cap{display:block;font-size:.78rem;font-weight:650;letter-spacing:.075em;text-transform:uppercase}
strong{color:#176c63}meter{width:100%;height:1.4rem;accent-color:#176c63}header p{font-size:1.6rem}
section,article{overflow-wrap:anywhere}article,.info{background:white;border:1px solid #ced7d4;border-radius:.5rem;margin-top:.75rem;padding:1rem 1.2rem}
article{border-left:4px solid #87999c}article[data-proven=yes]{border-left-color:#176c63}
article[data-risk=yes]{border-left-color:#ae512c}.alert{color:#923516}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr));gap:.85rem}
input,select{min-width:0;background:white;border:1px solid #869990;color:inherit;padding:.6rem;width:100%;font:inherit;border-radius:.35rem}
details{margin-top:.8rem;border-top:1px solid #d5dcd8;padding-top:.5rem}summary{cursor:pointer;font-weight:550}ul{padding-left:1.25rem;margin:.3em 0}footer{margin-top:2rem;font-size:.87rem;overflow-wrap:anywhere}
@media print{.filter{display:none}article{break-inside:avoid}article[hidden]{display:block}}"""

SCRIPT = """const owner=document.getElementById('owner'), query=document.getElementById('query');
function filter(){
 let count=0;
 for(const row of document.querySelectorAll('article')){
  const match=(!owner.value||owner.value===row.dataset.owner)&&row.dataset.task.toLowerCase().includes(query.value.toLowerCase().trim());
  row.hidden=!match;
  if(match)count++;
 }
 document.getElementById('found').textContent=count+' shown';
}
owner.addEventListener('change',filter);
query.addEventListener('input',filter);"""


def policy(payload):
    return "'sha256-" + base64.b64encode(hashlib.sha256(payload.encode()).digest()).decode() + "'"


def show(item):
    return escape(str(item), quote=True)


def card(item):
    proven = item["evidence"]
    risk = item["gaps"]
    evidence = ""
    if proven:
        evidence = f'<p><a href="{show(proven["artifact"])}">Recorded result</a> · <code>{show(proven["candidate"])}</code></p><p>Decision · {show(proven["receipt"])}</p>'
    needs = " · ".join(map(show, item["requires"])) or "None"
    status = "Current evidence" if proven else "Proof pending"
    gaps = f'<p class="alert">{show(" · ".join(risk))}</p>' if risk else ""
    resource = show(item["reservation"] or "No active reservation")
    return f"""<article data-task="{show(item["id"])}" data-owner="{show(item["owner"])}" data-proven="{"yes" if proven else "no"}" data-risk="{"yes" if risk else "no"}">
<div class="grid"><div><h3>{show(item["id"])}</h3><p>{show(item["state"])} · {status}</p></div>
<div><span class="cap">Owner</span>{show(item["owner"])}</div>
<div><span class="cap">Next</span>{show(item["next"] or "Complete")}</div></div>
{gaps}<details><summary>Evidence and obligations</summary>{evidence}
<p>Attempt {item["attempt"]} · {show(item["last_disposition"] or "No terminal receipt")} · Generation {item["generation"]} · {item["rounds"]} of {item["limit"]} assessment rounds</p>
<p>Depends on · {needs}</p><p>{resource}</p></details></article>"""


def render(view):
    token = digest(encode(view).encode())
    done = view["progress"]["demonstrated"]
    total = view["progress"]["total"]
    route = " → ".join(map(show, view["longest_unproved_path"])) or "None"
    rows = "".join(map(card, view["outcomes"]))
    menu = "".join(f"<option>{show(owner)}</option>" for owner in sorted(view["owners"]))
    flags = (
        "".join(
            f"<li>{show(f['kind'])} · {show(f['task'])} · {show(f['detail'])} ({show(f['owner'])})</li>"
            for f in view["flags"]
        )
        or "<li>No open flags recorded.</li>"
    )
    idle = (
        "".join(
            f"<li>{show(owner)} · {show(', '.join(data['outstanding']))}</li>"
            for owner, data in view["owners"].items()
            if not data["live"] and data["outstanding"]
        )
        or "<li>None recorded.</li>"
    )
    live = len(view["custody"]["reservations"])
    unsettled = len(view["custody"]["unsettled"])
    csp = (
        "default-src 'none'; base-uri 'none'; form-action 'none'; style-src "
        + policy(STYLE)
        + "; script-src "
        + policy(SCRIPT)
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{show(csp)}">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Progress · {show(view["run"])}</title><style>{STYLE}</style></head>
<body><main><header><div><span class="cap">Controller snapshot · {show(view["run"])}</span>
<h1>Delivery progress</h1></div><p><strong>{done}</strong> / {total} demonstrated</p></header>
<meter value="{done}" max="{max(total, 1)}" aria-label="Demonstrated outcomes"></meter>
<section><p class="dim">Offline view · Run <code>dashboard-check</code> before relying on this snapshot. Private review records are excluded.</p>
<div class="grid"><div><h2>Decisions and risks</h2><ul>{flags}</ul></div><div>
<h2>Idle owners with open work</h2><ul>{idle}</ul></div></div>
<div class="info"><b>Longest unproved path</b><p>{route}</p><small>Forecast unavailable. {show(view["forecast_reason"])}</small></div>
<p class="dim">Live reservations · {live} &nbsp; Charges awaiting settlement · {unsettled}</p>\n<h2>Outcomes</h2><div class="grid filter"><div><label for="owner">Owner</label>
<select id="owner"><option value="">All owners</option>{menu}</select></div><div><label for="query">Outcome</label>
<input type="search" id="query" autocomplete="off"></div></div>
<small id="found" aria-live="polite">{total} shown</small>{rows}</section>
<footer>Configuration · <code>{show(view["revision"])}</code><br>Checkout · <code>{show(view["observed_head"] or "Unknown")}</code>
<br>Snapshot · <code>{token}</code></footer></main><script>{SCRIPT}</script></body></html>""".encode()
