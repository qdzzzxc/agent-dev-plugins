# Observability stack

## Architecture

~~~text
Application
  logs -----+
  traces ---+--> Grafana Alloy --> Loki
  metrics --+                  --> Tempo
  profiles -+                  --> Mimir
                               --> Pyroscope
~~~

Logs, traces и metrics отправляются по OTLP. Profiles отправляются в Pyroscope endpoint. Alloy выполняет auth, batching и routing.

## Setup

- Устанавливать toolbox с opentelemetry extra через uv.
- Получать Alloy endpoint, user, password и Pyroscope endpoint из Vault.
- Создавать ServiceResourceAttributes минимум с:

  - service.name;
  - service.version;
  - environment.

- Вызывать setup_observability один раз при startup до создания telemetry instruments.
- Не писать собственный TracerProvider/MeterProvider/exporters, если helper закрывает требования.
- Не логировать credentials и exporter headers.

## Logs

- Использовать logging.getLogger(__name__).
- Писать события параметризованно и добавлять bounded structured context.
- Включать request/session correlation в logs или trace context.
- Не логировать secrets, auth headers, prompt bodies, full model response и персональные данные.
- Использовать INFO для нормальных lifecycle/business events, WARNING для degraded result, ERROR/exception для failures.

## Traces

- Создавать span на meaningful operation: request, DB query, external call, inference, batch.
- Использовать nested spans для dependency boundaries.
- Добавлять stable attributes: operation, db.system, normalized endpoint, model/version, status.
- Не писать raw SQL with values, URL query, prompt, token или full payload.
- Записывать exception и span status безопасно, не отправляя detail клиенту.

## Metrics

- Counter: requests, errors, predictions by bounded class.
- Histogram: request, DB, external call и inference duration.
- UpDownCounter: active requests/workers/connections.
- Именовать units явно, durations в seconds.
- Использовать low-cardinality attributes. Model version и finite verdict допустимы; request ID/customer ID/raw path недопустимы.
- Не создавать instruments per request.

## Profiling

- Pyroscope запускается helper автоматически, если extra/config доступны.
- Использовать одинаковые service metadata в traces и metrics.
- Оценивать CPU overhead и data policy.
- Не интерпретировать пустой profile как отсутствие проблемы без workload.

## Auto-instrumentation

Использовать готовые OpenTelemetry integrations, когда они совместимы:

- FastAPIInstrumentor;
- RedisInstrumentor;
- AioPikaInstrumentor;
- asyncpg;
- SQLAlchemy;
- httpx/aiohttp.

Проверять, не создаёт ли auto-instrumentation duplicate spans или sensitive attributes. Instrumentations дают прежде всего traces; custom domain metrics всё равно проектировать отдельно.

## Verification

1. Выполнить test request с known request ID.
2. Найти service logs в Loki.
3. Перейти из log в trace Tempo и проверить nested spans.
4. Найти bounded counters/histograms в Mimir.
5. Создать контролируемую CPU load и проверить Pyroscope.
6. Убедиться, что ни в одном backend нет secrets/raw payload.

Архив observability_example показывает полный путь, но содержит старые Vaulty declarations и pip fallback. Для нового кода применять текущий project-pinned Vaulty API и uv-only standard.
