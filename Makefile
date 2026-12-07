PYTHON ?= python3
.PHONY: eval eval-live
eval:
	$(PYTHON) -m evaluation.run --generator extractive
eval-live:
	$(PYTHON) -m evaluation.run --generator groq
.PHONY: eval-v2
eval-v2:
	$(PYTHON) -m evaluation.run --version v2 --generator extractive
.PHONY: eval-live-v2 eval-live-judged eval-live-v2-judged
eval-live-v2:
	$(PYTHON) -m evaluation.run --version v2 --generator groq
eval-live-judged:
	$(PYTHON) -m evaluation.run --version v1 --generator groq --judge
eval-live-v2-judged:
	$(PYTHON) -m evaluation.run --version v2 --generator groq --judge
