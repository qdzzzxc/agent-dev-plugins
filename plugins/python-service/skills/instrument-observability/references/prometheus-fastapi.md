# Prometheus and FastAPI

## Endpoint and registry

- Создавать dedicated CollectorRegistry, если приложение или tests могут загрузить несколько registries.
- Передавать registry каждому Counter/Histogram.
- Создавать ASGI metrics app через prometheus_client.make_asgi_app(registry=registry).
- Монтировать /metrics только в ожидаемой network boundary.
- Добавить scrape target в infrastructure/monitoring; endpoint сам по себе не начинает сбор.

## HTTP metrics

Минимум:

- requests_total с method, normalized route и status class/code;
- request_duration_seconds с normalized route;
- active_requests при необходимости.

Использовать matched route template, например /items/{item_id}, а не request.url.path. Unknown/unmatched routes группировать в bounded fallback.

Измерять duration через time.perf_counter. Записывать metric в finally или через exception-aware middleware, чтобы failures не исчезали.

## Inference metrics

Допустимы:

- inference_errors_total по bounded error_type и model_version;
- model_prediction_score histogram без user label;
- model_prediction_classes_total по конечному bounded label;
- inference_duration_seconds.

Проверить, что class vocabulary ограничен. Если model возвращает свободный текст, не использовать его как label.

## Production-safe handler

- Не ловить Exception только ради возврата str(exception).
- Логировать traceback server-side через logger.exception с request ID.
- Увеличивать error counter с bounded error_type.
- Возвращать neutral RFC 9457 5xx body.
- Не дублировать generic HTTP metrics и OpenTelemetry metrics без выбранного источника истины.

## Archived example corrections

Prometheus archive полезен для CollectorRegistry, make_asgi_app и model metrics, но перед production:

- отформатировать Ruff и добавить types/docstrings;
- заменить time.time на monotonic perf_counter;
- убрать unused request payload;
- не возвращать exception text;
- нормализовать endpoint labels;
- учитывать raised exceptions в middleware;
- не использовать global mutable registry в tests без isolation;
- сверить metric names с existing dashboards.

## Tests

- Scrape /metrics и проверить наличие expected series.
- Выполнить success и failure request.
- Проверить, что dynamic IDs не создают новые label values.
- Проверить duration unit и bucket usefulness.
- Проверить, что response/logs/metrics не содержат secret input.
