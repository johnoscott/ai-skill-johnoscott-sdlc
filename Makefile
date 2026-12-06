# Thin wrappers over the `sdlc` CLI (uv run sdlc --help for everything).
VENDOR ?= claude
SCOPE  ?= user
PROJECT ?= .

.PHONY: build test lint install uninstall status doctor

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
