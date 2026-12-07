PYTHON ?= python3
.PHONY: eval eval-live
eval:
	$(PYTHON) -m evaluation.run --generator extractive
eval-live:
	$(PYTHON) -m evaluation.run --generator groq
