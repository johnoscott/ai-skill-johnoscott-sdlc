# Thin wrappers over the `sdlc` CLI (uv run sdlc --help for everything).
VENDOR ?= claude
SCOPE  ?= user
PROJECT ?= .
UPSTREAM ?= $(HOME)/Developer/deck-factory-A/workflow

.PHONY: build test lint install uninstall status doctor import import-check

build:            ## render dist/<vendor>/ for every vendor
	uv run sdlc build -v all

test:             ## unit + install + end-to-end hook tests
	uv run pytest -q

lint:
	uv run ruff check .

install:          ## make install VENDOR=codex SCOPE=project PROJECT=~/Developer/foo
	uv run sdlc install -v $(VENDOR) --scope $(SCOPE) --project-dir $(PROJECT)

uninstall:
	uv run sdlc uninstall -v $(VENDOR) --scope $(SCOPE) --project-dir $(PROJECT)

status:
	uv run sdlc status --project-dir $(PROJECT)

doctor:           ## make doctor PROJECT=~/Developer/foo
	uv run sdlc doctor --project-dir $(PROJECT)

import:           ## re-import from deck-factory's live workflow (then review git diff src/)
	uv run python tools/import_deck_factory.py $(UPSTREAM)

import-check:     ## does src/ match what an import from $(UPSTREAM) would write? (drift check)
	uv run python tools/import_deck_factory.py --check $(UPSTREAM)
