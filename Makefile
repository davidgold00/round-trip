PY := python3
PORT ?= 8765
.DEFAULT_GOAL := help

.PHONY: help setup ingest extract build stress news refresh test serve audit clean

help:
	@echo "Run"
	@echo "  demo          replay a real extraction offline in a temporary queue"
	@echo "  timeline      score the saved real-filing reconciliation challenge"
	@echo "  serve         serve the dashboard on 127.0.0.1:$(PORT)"
	@echo "  refresh       networked acquisition and analysis (requires SEC_USER_AGENT)"
	@echo "  ingest        cache SEC filings and company facts"
	@echo "  extract       regenerate the filing candidate queue"
	@echo "  news          collect and tag EDGAR, company and news items"
	@echo "  build         compute exposure metrics"
	@echo "  stress        compute cascade scenarios and sensitivity"
	@echo "Agent"
	@echo "  agent         use local Ollama to propose deals from stored news or configured feeds"
	@echo "  agent-review  inspect and decide on pending proposals"
	@echo "  explain ID=…  show one candidate's trace and review outcome"
	@echo "Evaluate"
	@echo "  agent-eval    run local inference on development passages"
	@echo "  agent-bench   record a model and prompt comparison on development"
	@echo "  audit         recheck a sample of reviewed sources"
	@echo "Develop"
	@echo "  setup         install the pinned Python dependencies"
	@echo "  test          run the test suite, including refresh parity"
	@echo "  guide         rebuild the static workflow guide from the canonical sources"
	@echo "  links         check local Markdown links, anchors and workflow guide assets"
	@echo "  clean         delete generated interim data and exports"

.PHONY: demo explain links guide research-audit timeline
guide:
	@$(PY) -m deal_agent.guide

research-audit:
	@$(PY) -m src.research_audit
	@$(PY) -m deal_agent.guide

timeline:
	@$(PY) -m deal_agent.timeline eval/timeline/challenge.json --gold eval/timeline/gold.json

demo:
	@$(PY) -m deal_agent demo

export ID
explain:
	@test -n "$$ID" || { echo "Usage: make explain ID=<candidate_id>"; exit 2; }
	@$(PY) -m deal_agent explain "$$ID"

links:
	@$(PY) -m pytest -q tests/test_markdown_links.py

setup:
	$(PY) -m pip install -r requirements.txt

ingest:
	$(PY) -m src.ingest

extract:
	$(PY) -m src.extract

build:
	$(PY) -m src.metrics

stress:
	$(PY) -m src.stress

news:
	$(PY) -m src.news

refresh:
	$(PY) -m src.refresh $(REFRESH_ARGS)

test:
	$(PY) -m pytest tests/ -q

audit:
	$(PY) -m src.audit

serve:
	@echo "Dashboard at http://127.0.0.1:$(PORT)  (ctrl-c to stop)"
	@$(PY) -m http.server $(PORT) --bind 127.0.0.1 --directory site

clean:
	rm -rf data/interim/* data/processed/* outputs/*.json site/data/*.json

# Optional local semantic extractor. Publication still requires human review.
.PHONY: agent agent-review agent-eval
agent:
	$(PY) -m deal_agent run

agent-review:
	$(PY) -m deal_agent review

agent-eval:
	$(PY) -m deal_agent eval

.PHONY: agent-bench
agent-bench:
	$(PY) -m deal_agent bench $(AGENT_BENCH_ARGS)
