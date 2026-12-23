"""Decision support only. The controller authenticates people, permissions and evidence."""

from html import escape
from .settings import fields, integer, name, require, text

ACTIONS = ("consult", "diagnose", "explain")


def strings(values, minimum=0):
    require(isinstance(values, list) and len(values) >= minimum, "missing observations")
    return [text(value) for value in values]


def consult(data):
    fields(
        data,
        {
            "question",
            "owner",
            "scope",
            "sources",
            "consulted",
            "options",
            "recommendation",
            "existing",
            "new_burden",
            "gap",
            "decision",
            "thread",
        },
    )
    question = text(data["question"])
    name(data["owner"])
    text(data["scope"])
    strings(data["sources"], 1)
    require(isinstance(data["consulted"], dict) and data["consulted"], "missing owners")
    for owner, reference in data["consulted"].items():
        name(owner)
        text(reference)
    choices = data["options"]
    require(isinstance(choices, dict) and len(choices) >= 2, "compare viable alternatives")
    for option, consequence in choices.items():
        name(option)
        text(consequence)
    require(name(data["recommendation"]) in choices, "unknown recommendation")
    text(data["existing"])
    require(type(data["new_burden"]) is bool, "unknown operating burden")
    if data["new_burden"]:
        text(data["gap"])
    require(data["decision"] in ("tradeoff", "proposal", "fact"), "unknown decision kind")
    # Advice never creates a thread. Require a matching host observation separately.
    thread = data["thread"]
    fields(thread, {"substantial", "related", "grant", "pending", "handoff", "acceptance"})
    require(type(thread["substantial"]) is bool, "unknown issue size")
    pending = strings(thread["pending"])
    if thread["related"] is not None:
        name(thread["related"])
        if thread["grant"] is None:
            handling = "hold"
        elif thread["handoff"] is not None:
            text(thread["handoff"])
            handling = "retain" if pending or not thread["acceptance"] else "check retirement"
            if handling == "check retirement":
                text(thread["acceptance"])
        else:
            handling = "reuse"
    elif thread["substantial"] and thread["grant"] is not None:
        handling = "check placement"
    else:
        handling = "local"
    if thread["grant"] is not None:
        text(thread["grant"])
    decision = "author" if data["new_burden"] or data["decision"] != "fact" else "owner"
    return dict(question=question, decision=decision, thread=handling, proposal=data, authority=False)


def diagnose(data):
    """Classify observed evidence for one bounded question, with no permission to run a probe."""
    fields(
        data, {"issue", "symptom", "owner", "commission", "limit", "hypotheses", "observations", "regression"}
    )
    issue = name(data["issue"])
    name(data["owner"])
    text(data["symptom"])
    commission = data["commission"]
    if commission is not None:
        fields(commission, {"role", "source", "scope", "escalate"})
        require(
            commission["role"] in ("author", "coordinator", "orchestrator"), "commission outside authority"
        )
        for key in ("source", "scope", "escalate"):
            text(commission[key])
    limit = integer(data["limit"], 1)
    predictions = data["hypotheses"]
    require(isinstance(predictions, dict) and len(predictions) >= 2, "competing hypotheses required")
    for hypothesis, pair in predictions.items():
        name(hypothesis)
        fields(pair, {"mechanism", "test", "control"})
        for value in pair.values():
            text(value)
    history = data["observations"]
    require(isinstance(history, list) and len(history) <= limit, "investigation limit exhausted")
    matched = set(predictions)
    observations = set()
    for index, item in enumerate(history, 1):
        fields(item, {"number", "investigator", "test", "control", "source", "strategy"})
        require(integer(item["number"], 1) == index, "incomplete investigation history")
        name(item["investigator"])
        source = text(item["source"])
        require(source not in observations, "duplicate observation")
        observations.add(source)
        if index >= 3:
            text(item["strategy"])
        if item["test"] is None or item["control"] is None:
            continue
        trial, control = text(item["test"]), text(item["control"])
        # Equal outcomes can distinguish the hypotheses just as unequal ones can.
        matched.intersection_update(
            h for h, p in predictions.items() if p["test"] == trial and p["control"] == control
        )
    supported = next(iter(matched)) if len(matched) == 1 else None
    status = "supported within experiment" if supported else "provisional"
    regression = data["regression"]
    if regression is not None:
        require(supported, "no discriminating evidence")
        fields(
            regression, {"correction", "before", "after", "unchanged", "expected", "source", "authorization"}
        )
        for value in regression.values():
            text(value)
        require(regression["source"] not in observations, "independent regression required")
        require(
            regression["before"] == predictions[supported]["test"]
            and regression["before"] != regression["expected"] == regression["after"]
            and regression["unchanged"] == predictions[supported]["control"],
            "correction unverified",
        )
        status = "verified in named regression"
    remaining = limit - len(history)
    action = (
        "handoff"
        if supported
        else "escalate"
        if not remaining
        else "strategy review"
        if len(history) >= 2
        else "consult owner"
    )
    return dict(
        issue=issue,
        status=status,
        supported=supported,
        remaining=remaining,
        action=action,
        authority=False,
        observations=history,
    )


def explain(data):
    fields(
        data, {"question", "symptom", "boundary", "assumptions", "unproved", "steps", "details", "evidence"}
    )
    steps = data["steps"]
    require(isinstance(steps, list) and len(steps) >= 2, "transition trace required")

    def html(value):
        return escape(text(value))

    def items(values):
        return "".join("<li>" + html(x) + "</li>" for x in strings(values, 1))

    trace = []
    for step in steps:
        fields(step, {"action", "state"})
        trace.append(f"<li><span>{html(step['action'])}</span><strong>{html(step['state'])}</strong></li>")
    return {
        "html": f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{html(data["question"])}</title>
<style>
body{{max-width:57rem;margin:4vh auto;padding:0 5vw;color:#102b38;font:1.04rem/1.55 system-ui}}
h1{{line-height:1.16;max-width:28ch}}h2{{font-size:1.15rem;margin-top:2rem}}
ol{{display:flex;list-style:none;gap:1.5em 1.9em;padding:0;flex-wrap:wrap}}
ol li{{position:relative;background:#e2f3ed;padding:.55em .9em;border-left:3px solid #076146}}
ol li+li:before{{content:'→';position:absolute;left:-1.55em;top:1em}}
span{{display:block;font-size:.85rem}}aside{{padding:1rem;background:#fff1cc}}
details{{margin:1.7rem 0}}summary{{cursor:pointer;font-weight:600}}pre{{white-space:pre-wrap}}
li,pre,p{{overflow-wrap:anywhere}}
</style><main>
<h1>{html(data["question"])}</h1><p>{html(data["symptom"])}</p><p>{html(data["boundary"])}</p>
<aside><strong>Still unproved</strong><ul>{items(data["unproved"])}</ul></aside>
<h2>Transition trace</h2><ol>{"".join(trace)}</ol>
<h2>Assumptions</h2><ul>{items(data["assumptions"])}</ul>
<details><summary>Formal details and evidence</summary>
<pre>{html(data["details"])}</pre><ul>{items(data["evidence"])}</ul>
</details></main></html>"""
    }


def perform(action, data):
    return {"consult": consult, "diagnose": diagnose, "explain": explain}[action](data)
