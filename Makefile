PY=python
VENV=.venv

setup:
	$(PY) -m venv $(VENV)
	. $(VENV)/bin/activate && pip install -r requirements.txt && playwright install chromium

run:
	. $(VENV)/bin/activate && $(PY) -m app.main

index:
	. $(VENV)/bin/activate && $(PY) - <<'PY'
from app.parser.scrape_itmo import scrape_all
from app.rag.index import build_corpus, build_index
meta = scrape_all()
from dataclasses import asdict
corpus = build_corpus({k: asdict(v) for k,v in meta.items()})
build_index(corpus)
print('OK')
PY
