PYTHON ?= python3
VENV   ?= .venv
PIP     = $(VENV)/bin/pip
PY      = $(VENV)/bin/python
UVICORN = $(VENV)/bin/uvicorn

.PHONY: help install fusion-bridge ingest doctor dev backend frontend agent clean

help:
	@echo "  make install         - create venv + install Python deps"
	@echo "  make fusion-bridge   - clone + install ndoo/fusion360-mcp-bridge"
	@echo "  make ingest          - load data/knowledge/ into the Chroma store"
	@echo "  make doctor          - verify Fusion bridge + env are healthy"
	@echo "  make dev             - run FastAPI backend + React frontend (parallel)"
	@echo "  make backend         - run only the FastAPI backend"
	@echo "  make frontend        - run only the React control panel"
	@echo "  make agent           - run the agent loop in a CLI repl (no UI)"
	@echo "  make clean           - remove caches + Chroma data"

$(VENV)/bin/activate:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -e .

install: $(VENV)/bin/activate
	@echo "Python deps installed in $(VENV)"
	@cd ui/frontend && (test -d node_modules || npm install)
	@echo "Frontend deps installed"

fusion-bridge:
	@mkdir -p vendor
	@if [ ! -d vendor/fusion360-mcp-bridge ]; then \
		git clone https://github.com/ndoo/fusion360-mcp-bridge.git vendor/fusion360-mcp-bridge; \
	fi
	@if git -C vendor/fusion360-mcp-bridge apply --check ../../scripts/fusion-bridge-screenshot.patch 2>/dev/null; then \
		git -C vendor/fusion360-mcp-bridge apply ../../scripts/fusion-bridge-screenshot.patch; \
		echo "Applied fusion-bridge-screenshot.patch (screenshot API fix)"; \
	fi
	@cd vendor/fusion360-mcp-bridge && bash scripts/quickstart-mac.sh || true
	@echo ""
	@echo "==> Next: in Fusion 360, Tools -> Add-Ins (Shift+S) -> FusionMCPBridge -> Run"
	@echo "    (check 'Run on Startup' to make it persistent)"

ingest: $(VENV)/bin/activate
	$(PY) scripts/ingest_knowledge.py

doctor: $(VENV)/bin/activate
	$(PY) scripts/doctor.py

backend: $(VENV)/bin/activate
	$(UVICORN) ui.backend.app:app --host 127.0.0.1 --port 8000 --reload

frontend:
	cd ui/frontend && npm run dev

agent: $(VENV)/bin/activate
	$(PY) -m agent.main

dev:
	@trap 'kill 0' INT; \
	$(MAKE) backend & \
	$(MAKE) frontend & \
	wait

clean:
	rm -rf $(VENV) data/.chroma data/.cache **/__pycache__
	@echo "Cleaned."
