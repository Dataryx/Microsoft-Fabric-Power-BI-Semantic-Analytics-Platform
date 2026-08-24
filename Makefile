.PHONY: setup lint format test quality deploy run-e2e clean bootstrap

PYTHON ?= python
ENV ?= dev
export PYTHONPATH := .;src;$(PYTHONPATH)

setup:
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) scripts/bootstrap_env.py --env $(ENV)
	@echo "Setup complete for env=$(ENV)"

lint:
	$(PYTHON) -m ruff check src scripts quality support tests fabric
	$(PYTHON) -m ruff format --check src scripts quality support tests fabric

format:
	$(PYTHON) -m ruff format src scripts quality support tests fabric
	$(PYTHON) -m ruff check --fix src scripts quality support tests fabric

test:
	$(PYTHON) -m pytest tests/unit tests/contract tests/quality tests/dax tests/integration -q --tb=short

quality:
	$(PYTHON) -m pytest tests/quality -q --tb=short
	$(PYTHON) -m quality.engine.validate_catalog

deploy:
	$(PYTHON) scripts/deploy.py --env $(ENV)

run-e2e:
	$(PYTHON) scripts/bootstrap_and_run.py --env $(ENV)

bootstrap:
	$(PYTHON) scripts/bootstrap_env.py --env $(ENV)

clean:
	$(PYTHON) -c "import shutil, pathlib; p=pathlib.Path('.local'); shutil.rmtree(p, ignore_errors=True); print('cleaned .local')"
