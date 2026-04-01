"""Reusable OpenTelemetry helpers for wrapping Luria pipeline stages.

Usage
-----
    from app.instrumentation_helpers import instrument_stage

    with instrument_stage("pipeline.my_stage", {"doc_count": n}):
        result = do_work()

Works correctly in both sync and async contexts (use ``with``, not
``async with``).  When OTel is not configured, spans are no-ops and
the stage is still logged + timed.
"""
from __future__ import annotations

import logging
import time
from contextlib import contextmanager, nullcontext
from typing import Any

LOGGER = logging.getLogger(__name__)

_TRACER_NAME = "luria.pipeline"
_METER_NAME = "luria.pipeline"

# Lazily initialized — None = not yet attempted; False = ImportError
_tracer = None
_histogram = None
_trace_mod = None
_StatusCode = None
_otel_ready: bool | None = None


def _init_instruments() -> None:
    global _tracer, _histogram, _trace_mod, _StatusCode, _otel_ready
    if _otel_ready is not None:
        return
    try:
        from opentelemetry import metrics, trace
        from opentelemetry.trace import StatusCode

        _trace_mod = trace
        _StatusCode = StatusCode
        _tracer = trace.get_tracer(_TRACER_NAME)
        _histogram = metrics.get_meter(_METER_NAME).create_histogram(
            name="luria.stage.duration_ms",
            description="Duration of each Luria pipeline stage in milliseconds",
            unit="ms",
        )
        _otel_ready = True
    except ImportError:
        _otel_ready = False


@contextmanager
def instrument_stage(
    stage_name: str,
    attributes: dict[str, Any] | None = None,
):
    """Wrap a pipeline stage with an OTel span, histogram metric, and log lines.

    - On success: logs ``[stage:<name>] done  elapsed_ms=<n>`` + records histogram.
    - On error: logs the exception, records histogram with ``status=error``,
      sets span status to ERROR, and re-raises unchanged.
    - Yields the active ``Span`` (or ``None`` when OTel is unavailable).
    """
    _init_instruments()
    attrs: dict[str, Any] = {"stage": stage_name, **(attributes or {})}
    start = time.perf_counter()
    LOGGER.info("[stage:%s] start", stage_name, extra=attrs)

    span_cm = (
        _tracer.start_as_current_span(stage_name, attributes=attrs)
        if _otel_ready and _tracer
        else nullcontext()
    )

    with span_cm as span:
        try:
            yield span
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000
            LOGGER.error(
                "[stage:%s] error  elapsed_ms=%.1f  error=%r",
                stage_name,
                elapsed_ms,
                str(exc),
                extra={
                    **attrs,
                    "elapsed_ms": elapsed_ms,
                    "status": "error",
                    "error.message": str(exc),
                },
            )
            if _histogram is not None:
                _histogram.record(elapsed_ms, attributes={**attrs, "status": "error"})
            if _otel_ready and _trace_mod and _StatusCode:
                current = _trace_mod.get_current_span()
                current.record_exception(exc)
                current.set_status(_StatusCode.ERROR, str(exc))
            raise
        else:
            elapsed_ms = (time.perf_counter() - start) * 1000
            LOGGER.info(
                "[stage:%s] done  elapsed_ms=%.1f",
                stage_name,
                elapsed_ms,
                extra={**attrs, "elapsed_ms": elapsed_ms, "status": "ok"},
            )
            if _histogram is not None:
                _histogram.record(elapsed_ms, attributes={**attrs, "status": "ok"})
