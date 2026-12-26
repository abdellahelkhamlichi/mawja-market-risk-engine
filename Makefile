.PHONY: all test lint
all:                         # a new run compared with the evidence, the documents and the page: about 25 minutes, 71 MB of prices
	mawja fetch && mawja study && mawja docs && mawja page
test:
	pytest -q
lint:
	ruff check .
