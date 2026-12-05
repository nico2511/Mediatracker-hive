#!/usr/bin/env python3
"""Lance l'API pour démos UI (shim OpenTelemetry avant import FastAPI)."""

from __future__ import annotations

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
sys.path.insert(0, str(root))

from tests.fastapi_otel_testclient_compat import patch_fastapi_otel_log_compat  # noqa: E402

patch_fastapi_otel_log_compat()

import uvicorn  # noqa: E402
from mediatracker.api.app import create_app  # noqa: E402
from mediatracker.config import get_settings  # noqa: E402

if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
    app = create_app(get_settings())
    uvicorn.run(app, host=host, port=port)