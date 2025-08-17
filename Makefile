VENV?=.venv
PY?=$(VENV)/bin/python
PIP?=$(VENV)/bin/pip

.PHONY: venv install bootstrap build editorial view clean

venv:
	python -m venv $(VENV)

install: venv
	$(PIP) install -r requirements.txt

bootstrap:
	$(PY) -m aig.cli bootstrap --out data/naval

build:
	$(PY) -m aig.cli build --episodes data/naval/episodes.csv --transcripts data/naval/transcripts --out atomic_graph

editorial:
	$(PY) -m aig.cli editorial-index-card --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed leverage --out atomic_graph/index_card.md
	$(PY) -m aig.cli editorial-crosscut  --graph atomic_graph/graph.json --ideas atomic_graph/ideas.csv --clips atomic_graph/clips.csv --seed leverage --out atomic_graph/crosscut_edl.csv

view:
	python -m http.server -d docs 9876

clean:
	rm -rf data atomic_graph .pytest_cache .venv