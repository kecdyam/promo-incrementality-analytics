PYTHON ?= python

.PHONY: install run test lint notebooks powerbi benchmark clean

install:
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pip install --no-deps -e .

run:
	$(PYTHON) -m promolens run

test:
	$(PYTHON) -m pytest --cov=promolens

lint:
	$(PYTHON) -m ruff check .

notebooks:
	$(PYTHON) scripts/build_notebooks.py
	JUPYTER_PREFER_ENV_PATH=1 $(PYTHON) -m jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb

powerbi:
	$(PYTHON) scripts/build_powerbi.py

benchmark:
	$(PYTHON) scripts/benchmark_queries.py

clean:
	rm -rf data outputs/tables outputs/results.json
