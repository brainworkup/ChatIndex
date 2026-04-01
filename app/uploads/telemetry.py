"""OpenTelemetry bootstrap for exporting traces and logs to Firetiger."""

from __future__ import annotations

import base64
import binascii
import logging
import os
from dataclasses import dataclass
from typing import Mapping

LOGGER = logging.getLogger(__name__)
DEFAULT_SERVICE_NAME = "pageindex-ui"
DEFAULT_SERVICE_VERSION = "0.1.0"
DEFAULT_LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"

_INITIALIZED = False
_INSTRUMENTED_APPS: set[int] = set()


def _parse_log_level(value: str) -> int:
    """Convert an env-provided log level into the stdlib numeric value."""
    parsed = getattr(logging, value.strip().upper(), logging.INFO)
    return parsed if isinstance(parsed, int) else logging.INFO


def _build_basic_auth_header(username: str, password: str) -> str:
    """Return an HTTP Basic authorization header."""
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


def _normalize_firetiger_username(value: str) -> str:
    """Accept Firetiger usernames copied as raw text or base64-encoded values."""
    username = value.strip()
    if not username:
        return username

    padded = username + ("=" * (-len(username) % 4))
    try:
        decoded = base64.b64decode(padded, validate=True).decode("utf-8").strip()
    except (binascii.Error, UnicodeDecodeError):
        return username

    if decoded.startswith("cred__") or decoded.startswith("firetiger-"):
        return decoded
    return username


def _build_signal_endpoint(base_endpoint: str, signal_path: str) -> str:
    """Append an OTLP signal path to a base endpoint without double slashes."""
    cleaned_base = base_endpoint.rstrip("/")
    cleaned_path = signal_path.lstrip("/")
    return f"{cleaned_base}/{cleaned_path}"


@dataclass(slots=True)
class TelemetrySettings:
    base_endpoint: str
    traces_endpoint: str
    logs_endpoint: str
    auth_header: str
    service_name: str
    service_version: str
    deployment_environment: str
    log_level: int

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> TelemetrySettings | None:
        """Read Firetiger/OpenTelemetry settings from the environment."""
        env = env or os.environ
        if env.get("OTEL_SDK_DISABLED", "").strip().lower() == "true":
            return None

        base_endpoint = (
            env.get("OTEL_EXPORTER_OTLP_ENDPOINT")
            or env.get("FIRETIGER_INGEST_ENDPOINT")
            or ""
        ).strip()
        username = _normalize_firetiger_username(env.get("FIRETIGER_USERNAME", ""))
        password = env.get("FIRETIGER_PASSWORD", "").strip()
        if not (base_endpoint and username and password):
            return None

        traces_endpoint = (
            env.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
            or _build_signal_endpoint(base_endpoint, "v1/traces")
        ).strip()
        logs_endpoint = (
            env.get("OTEL_EXPORTER_OTLP_LOGS_ENDPOINT")
            or _build_signal_endpoint(base_endpoint, "v1/logs")
        ).strip()

        return cls(
            base_endpoint=base_endpoint,
            traces_endpoint=traces_endpoint,
            logs_endpoint=logs_endpoint,
            auth_header=_build_basic_auth_header(username, password),
            service_name=(env.get("OTEL_SERVICE_NAME") or DEFAULT_SERVICE_NAME).strip(),
            service_version=(env.get("OTEL_SERVICE_VERSION") or DEFAULT_SERVICE_VERSION).strip(),
            deployment_environment=(
                env.get("OTEL_DEPLOYMENT_ENVIRONMENT") or "development"
            ).strip(),
            log_level=_parse_log_level(env.get("OTEL_LOG_LEVEL", "INFO")),
        )


def _configure_python_logging(logger_provider, log_level: int) -> None:
    """Keep console logs while also exporting them through OpenTelemetry."""
    from opentelemetry.sdk._logs import LoggingHandler

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    has_console = any(
        isinstance(handler, logging.StreamHandler) and not isinstance(handler, LoggingHandler)
        for handler in root_logger.handlers
    )
    if not has_console:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)
        console_handler.setFormatter(logging.Formatter(DEFAULT_LOG_FORMAT))
        root_logger.addHandler(console_handler)

    if not any(isinstance(handler, LoggingHandler) for handler in root_logger.handlers):
        root_logger.addHandler(
            LoggingHandler(level=logging.NOTSET, logger_provider=logger_provider)
        )


def setup_telemetry() -> bool:
    """Configure global tracing and log export if Firetiger settings are present."""
    global _INITIALIZED

    if _INITIALIZED:
        return True

    settings = TelemetrySettings.from_env()
    if settings is None:
        return False

    try:
        from opentelemetry import _logs, trace
        from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.instrumentation.logging import LoggingInstrumentor
        from opentelemetry.sdk._logs import LoggerProvider
        from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        LOGGER.warning(
            "Firetiger telemetry is configured, but OpenTelemetry dependencies are not installed."
        )
        return False

    resource = Resource.create(
        {
            "service.name": settings.service_name,
            "service.version": settings.service_version,
            "deployment.environment": settings.deployment_environment,
        }
    )

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(
                endpoint=settings.traces_endpoint,
                headers={"Authorization": settings.auth_header},
            )
        )
    )
    trace.set_tracer_provider(tracer_provider)

    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(
            OTLPLogExporter(
                endpoint=settings.logs_endpoint,
                headers={"Authorization": settings.auth_header},
            )
        )
    )
    _logs.set_logger_provider(logger_provider)

    _configure_python_logging(logger_provider, settings.log_level)
    LoggingInstrumentor().instrument(set_logging_format=False)
    HTTPXClientInstrumentor().instrument()

    _INITIALIZED = True
    LOGGER.info(
        "OpenTelemetry export enabled for %s (service=%s)",
        settings.base_endpoint,
        settings.service_name,
    )
    return True


def instrument_fastapi(fastapi_app) -> bool:
    """Attach FastAPI instrumentation after the application object exists."""
    if not _INITIALIZED:
        return False

    app_id = id(fastapi_app)
    if app_id in _INSTRUMENTED_APPS:
        return True

    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    except ImportError:
        LOGGER.warning("FastAPI OpenTelemetry instrumentation is not installed.")
        return False

    FastAPIInstrumentor.instrument_app(fastapi_app)
    _INSTRUMENTED_APPS.add(app_id)
    return True
