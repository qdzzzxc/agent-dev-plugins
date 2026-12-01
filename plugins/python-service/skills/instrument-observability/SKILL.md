---
name: instrument-observability
description: "Designs, implements, tests, and reviews production observability for Python services using team logging, Toolbox OpenTelemetry, Grafana Alloy, Loki, Tempo, Mimir, Pyroscope, Prometheus, request context, traces, metrics, and profiling. Use when adding or changing logs, spans, metrics, dashboards, /metrics, OTLP export, correlation IDs, inference telemetry, alert signals, or production diagnostics."
---

# Instrument Observability

Build telemetry that answers operational questions without leaking data or creating unbounded cardinality and cost.

## Workflow

1. Define service objectives, critical operations, failure modes, correlations, and the questions operators must answer.
2. Read [the observability stack reference](references/observability-stack.md).
3. For a Prometheus endpoint or custom HTTP/model metrics, also read [the Prometheus and FastAPI reference](references/prometheus-fastapi.md).
4. Reuse toolbox[opentelemetry] and setup_observability instead of custom provider/exporter wiring.
5. Add bounded logs, spans, metrics, and profiling metadata at meaningful boundaries.
6. Test success and failure paths. If the target stack is accessible, verify a correlated log, trace, metric, and profile; otherwise validate local emission/export configuration and report end-to-end delivery as unverified.

## Rules

- Use module loggers, structured context, and parameterized messages.
- Put request IDs and other high-cardinality correlation data in traces or logs, never metric labels.
- Record durations in seconds with a monotonic clock.
- Fetch Alloy credentials from Vault and never log exporter headers or secret values.
- Return neutral 5xx responses while retaining exception detail server-side.
- Treat the archived raw Prometheus example as instructional and apply the production corrections in the reference.

## Adjacent skills

Hand off when the skill is installed; otherwise apply this skill's own rules and continue: $build-fastapi-services (the HTTP service itself), $containerize-python-apps (runtime images), $secure-applications (secrets in exporters and logs), $develop-ml-systems (model and inference telemetry).
