"""Build the static workflow pages from the public walkthrough, scorecard and example."""
from __future__ import annotations

import json
from html import escape
from markdown_it import MarkdownIt

from .config import ROOT
from .explain import render
from .pending import review_item
from .timeline import case_sections, evaluate


def audit_tables(data):
    def dollars(value):
        return f"${value / 1e9:,.3f}B"

    def percent(value):
        return f"{value:.3%}"

    def table(headers, rows):
        head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
        body = "".join("<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in row) + "</tr>"
                       for row in rows)
        return f'<div class="tablewrap" tabindex="0"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    old, new = data["previous"], data["revised"]
    readings = []
    for key, name in (("LOWER", "Direct funding"), ("CENTRAL", "Proportional attribution"),
                      ("UPPER", "Funding-linked demand")):
        before, after = old["readings"][key], new["readings"][key]
        readings.append((name, *(f"{dollars(r['backlog_at_risk'])} / {dollars(r['backlog_total'])} · "
                                 f"{percent(r['rte'])}" for r in (before, after))))
    readings.append(("Named-buyer coverage", *(f"{percent(r['coverage'])} of "
                    f"{dollars(r['coverage_denominator'])}" for r in (old, new))))
    prior = old["readings"]["CENTRAL"]["backlog_at_risk"]
    changes = []
    for step in data["bridge"]:
        subtotal = step["readings"]["CENTRAL"]["backlog_at_risk"]
        changes.append((step["title"], step["previous"], step["revised"],
                        f"{(subtotal - prior) / 1e9:+.3f}B", dollars(subtotal)))
        prior = subtotal
    pairs = [(f"{p['seller']}–{p['buyer']}", dollars(p["weighted_purchase"]),
              dollars(p["funding_from_seller"]), dollars(p["funding_total"]),
              percent(p["provenance"]), dollars(p["attributed_usd"])) for p in new["pairs"]]
    alternatives = [(row["title"], row["treatment"],
                     dollars(row["readings"]["CENTRAL"]["backlog_at_risk"]),
                     percent(row["readings"]["CENTRAL"]["rte"])) for row in data["sensitivities"]]
    return (
        '<p>Evidence cutoff October 5, 2026. '
        '<a href="../data/revision.json">Download computed revision data</a>.</p>'
        '<h2>Original and revised readings</h2>'
        + table(("Reading", "Original", "Revised"), readings)
        + '<h2>Evidence bridge</h2><p>Apply changes in the order shown. Changes interact through the same buyer funding denominator.</p>'
        + table(("Step", "Prior treatment", "Revised treatment", "Change in attributed USD", "Subtotal"), changes)
        + '<h2>Reconstruct the four contributions</h2>'
        + table(("Pair", "Weighted purchase", "Seller funding", "Buyer funding", "Funding share", "Attributed backlog"), pairs)
        + '<h2>Sensitivities</h2>'
        + table(("Case", "Change to inputs", "Modeled attribution", "Share of backlog"), alternatives)
    )


def assets():
    guide = (ROOT / "docs/WALKTHROUGH.md").read_text()
    five_minutes = guide.split("## Five minutes\n", 1)[1].split("\n## ", 1)[0]
    example = ROOT / "eval/example"
    story = json.loads((example / "story.json").read_text())
    story["events"] = [json.loads(line) for line in (example / "trace.jsonl").read_text().splitlines()]
    item = review_item(story["id"], story["deal"], story["verification"], story["reconcile"])
    parser = MarkdownIt("commonmark").enable("table")

    def page(title, content, wide=False):
        return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · Round-Trip AI</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Ctext y='13' font-size='13'%3E%F0%9F%94%81%3C/text%3E%3C/svg%3E">
<link rel="stylesheet" href="../styles.css">
</head>
<body>
<main class="reading{" timeline-reading" if wide else ""}">
<p><a href="../index.html#how">← AI workflow</a> · <a href="../index.html">Dashboard</a></p>
<h1>{escape(title)}</h1>
{content}</main>
</body>
</html>
"""

    repo = "https://github.com/davidgold00/round-trip/blob/main/"
    five_minutes = (five_minutes.replace("(TRACE_EXAMPLE.md)", "(trace.html)")
                    .replace("(../eval/RESULTS-dev.md)", "(development.html)")
                    .replace("(04-deal-agent.md#implementation-map)",
                             f"({repo}docs/04-deal-agent.md#implementation-map)"))
    five_minutes = five_minutes.replace("(FINANCIAL_AUDIT.md)", "(audit.html)")
    scores = (ROOT / "eval/RESULTS-dev.md").read_text().partition("\n")[2]
    scores = scores.replace("](evidence/", f"]({repo}eval/evidence/")
    result = page("Development evaluation", parser.render(scores))
    trace = render(story) + "\n"
    trace_html = ('<p><a href="trace.txt" download>Download the text trace</a></p>'
                  f'<pre class="trace-log">{escape(trace)}</pre>')
    audit = (ROOT / "docs/FINANCIAL_AUDIT.md").read_text().partition("\n")[2]
    for path in ("ledger/edges.csv", "ledger/backlog.csv", "docs/03-metrics-and-stress.md"):
        source = path.removeprefix("docs/") if path.startswith("docs/") else "../" + path
        audit = audit.replace(f"]({source})", f"]({repo}{path})")
    audit = audit.replace("../site/data/revision.json", "../data/revision.json")
    audit = audit.replace(" · [Dashboard audit](../site/guide/audit.html)", "")
    revision = json.loads((ROOT / "site/data/revision.json").read_text())
    timeline_dir = ROOT / "eval/timeline"
    example_cases = json.loads((timeline_dir / "walkthrough.json").read_text())
    challenge = json.loads((timeline_dir / "challenge.json").read_text())
    gold = json.loads((timeline_dir / "gold.json").read_text())
    score = evaluate(challenge, gold)
    old, new = score["scores"]["baseline"], score["scores"]["timeline"]
    timeline_intro = (
        '<p class="snapshot">Read-only reconciliation · Real SEC disclosures · No model required</p>'
        '<p class="lede">The extraction agent finds potential commitments. The timeline helps a reviewer '
        'decide whether a new disclosure refers to previously reported terms before applying any ledger change.</p>'
        '<p>In the example below, a $21B order includes an option exercise. The source does not quantify the split '
        'or identify the exact earlier order. Neither subtraction nor addition is justified.</p>'
        '<div class="timeline-metrics">'
        f'<div><small>Original matcher</small><strong>{old["correct_links"]}/{score["positive_cases"]}</strong><span>Exact links retrieved</span></div>'
        f'<div><small>Timeline matcher</small><strong>{new["correct_links"]}/{score["positive_cases"]}</strong><span>Exact links retrieved</span></div>'
        f'<div><small>Incorrect timeline links</small><strong>{new["false_links"]}/{new["correct_links"] + new["false_links"]}</strong><span>Among proposed links</span></div></div>'
        '<p class="timeline-note">A curated ten-decision, six-family challenge, not an independent holdout. '
        'Five correct links do not establish 95% future precision. No human speed trial, measured LLM gain, '
        'or change to the published financial estimate.</p>'
        '<p><a class="primary-action" href="timeline-challenge.html">Explore all ten cases</a> · '
        f'<a href="{repo}docs/deal-timeline.md">Method, limitations and local commands</a></p>'
    )
    challenge_nav = '<ul class="timeline-index">' + "".join(
        f'<li><a href="#case-{escape(c["id"], quote=True)}">{escape(c["family"])}: {escape(c["id"])}</a></li>'
        for c in challenge
    ) + "</ul>"
    challenge_intro = (
        '<p><a href="timeline.html">← Worked example and scorecard</a></p>'
        '<p>These annotated review packets use real excerpts from primary filings. Compare two matchers '
        'on identical evidence. A proposed link never establishes an incremental commitment.</p>'
        f'<p><a href="{repo}eval/timeline/README.md">Case labels and sources</a> · '
        f'<a href="{repo}eval/timeline/results.json">Machine-readable results</a></p>'
        + challenge_nav
    )
    return {
        "site/guide/timeline.html": page("Deal disclosure timeline", timeline_intro + case_sections(example_cases), wide=True),
        "site/guide/timeline-challenge.html": page("Timeline challenge replay", challenge_intro + case_sections(challenge), wide=True),
        "site/guide/audit.html": page("Financial audit and revision", audit_tables(revision) + parser.render(audit)),
        "site/guide/walkthrough.html": page("Five-minute walkthrough", parser.render(five_minutes)),
        "site/guide/development.html": result,
        "site/guide/trace.html": page("Recorded model responses and checks", trace_html),
        "site/guide/trace.txt": trace,
        "site/data/recorded_example.json": json.dumps(item, indent=2) + "\n",
    }


if __name__ == "__main__":
    for name, body in assets().items():
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
