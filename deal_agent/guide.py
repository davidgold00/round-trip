"""Build the static workflow pages from the public walkthrough, scorecard and example."""
from __future__ import annotations

import json
from html import escape
from markdown_it import MarkdownIt

from .config import ROOT
from .explain import render
from .pending import review_item


def assets():
    guide = (ROOT / "docs/WALKTHROUGH.md").read_text()
    five_minutes = guide.split("## Five minutes\n", 1)[1].split("\n## ", 1)[0]
    example = ROOT / "eval/example"
    story = json.loads((example / "story.json").read_text())
    story["events"] = [json.loads(line) for line in (example / "trace.jsonl").read_text().splitlines()]
    item = review_item(story["id"], story["deal"], story["verification"], story["reconcile"])
    parser = MarkdownIt("commonmark").enable("table")

    def page(title, content):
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
<main class="reading">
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
    scores = (ROOT / "eval/RESULTS-dev.md").read_text().partition("\n")[2]
    scores = scores.replace("](evidence/", f"]({repo}eval/evidence/")
    result = page("Development evaluation", parser.render(scores))
    trace = render(story) + "\n"
    trace_html = ('<p><a href="trace.txt" download>Download the text trace</a></p>'
                  f'<pre class="trace-log">{escape(trace)}</pre>')
    return {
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
