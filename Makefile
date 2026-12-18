PYTHON ?= .venv/bin/python
VERIFY_PROFILES ?= all

.PHONY: verify
verify:
	$(PYTHON) -I -B tools/verify.py --profile $(VERIFY_PROFILES) $(if $(VERIFY_OUTPUT),--output-dir "$(VERIFY_OUTPUT)")
