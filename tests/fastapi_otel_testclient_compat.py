"""Compat OpenTelemetry / FastAPI TestClient (démo et scripts uniquement).

FastAPI 0.165 appelle encore ``get_logger(nom, version, provider)`` en positionnel ;
OpenTelemetry ≥ 1.46 n'accepte que ``nom`` en positionnel. Sans ce shim, TestClient
lève TypeError sur chaque requête HTTP.
"""

from __future__ import annotations


def patch_fastapi_otel_log_compat() -> None:
    try:
        from opentelemetry import _logs as otel_logs
    except ImportError:
        return
    if getattr(otel_logs.get_logger, "_mt_demo_patched", False):
        return

    _orig = otel_logs.get_logger

    def _compat_get_logger(name: str, *args, **kwargs):
        if not args and not kwargs:
            return _orig(name)
        version = args[0] if len(args) > 0 else kwargs.pop("version", None)
        logger_provider = args[1] if len(args) > 1 else kwargs.pop("logger_provider", None)
        return _orig(name, version=version, logger_provider=logger_provider, **kwargs)

    _compat_get_logger._mt_demo_patched = True  # type: ignore[attr-defined]
    otel_logs.get_logger = _compat_get_logger  # type: ignore[assignment]