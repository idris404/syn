PYTHON ?= python3
EVAL_FLAGS ?=
.PHONY: eval eval-live
eval:
	$(PYTHON) -m evaluation.run --generator extractive $(EVAL_FLAGS)
eval-live:
	$(PYTHON) -m evaluation.run --generator groq $(EVAL_FLAGS)
.PHONY: eval-v2
eval-v2:
	$(PYTHON) -m evaluation.run --version v2 --generator extractive $(EVAL_FLAGS)
.PHONY: eval-live-v2 eval-live-judged eval-live-v2-judged
eval-live-v2:
	$(PYTHON) -m evaluation.run --version v2 --generator groq $(EVAL_FLAGS)
eval-live-judged:
	$(PYTHON) -m evaluation.run --version v1 --generator groq $(EVAL_FLAGS) --judge
eval-live-v2-judged:
	$(PYTHON) -m evaluation.run --version v2 --generator groq $(EVAL_FLAGS) --judge
