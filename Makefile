PYTHON ?= python3
.PHONY: eval eval-live
eval:
	$(PYTHON) -m evaluation.run --generator extractive
eval-live:
	$(PYTHON) -m evaluation.run --generator groq
.PHONY: eval-v2
eval-v2:
	$(PYTHON) -m evaluation.run --version v2 --generator extractive
