PIPE = cd pipeline && uv run atlas
.PHONY: scrape extract segment link enrich aggregate test lint web-dev
scrape: ; $(PIPE) scrape
extract: ; $(PIPE) extract
segment: ; $(PIPE) segment
link: ; $(PIPE) link
enrich: ; $(PIPE) enrich
aggregate: ; $(PIPE) aggregate
test: ; cd pipeline && uv run pytest -q
lint: ; cd pipeline && uv run ruff check .
web-dev: ; cd web && npm run dev
