PYTHON ?= python3.12
VENV   := .venv

.PHONY: setup check clean

setup:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --upgrade pip
	$(VENV)/bin/pip install -r requirements.txt

check:
	@test -d $(VENV) || $(MAKE) setup
	$(VENV)/bin/python 00-setup/check_setup.py

clean:
	rm -rf $(VENV)
