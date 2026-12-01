# Prefect deployment

## Test and production YAML

Держать отдельные prefect.test.yaml и prefect.prod.yaml. Для каждого адаптировать:

- top-level project name;
- deployment name;
- entrypoint в формате path/file.py:function_name;
- work pool и queue;
- Docker image;
- network;
- PREFECT_API_URL;
- cron и active flag.

В архивном template используются:

- working directory /app;
- work pool docker-common;
- queue default;
- network prefect-net;
- PREFECT_LOGGING_EXTRA_LOGGERS=src;
- test image с test-latest;
- production image с vX.Y.Z.

Считать значения environment-specific и проверять их перед применением.

## Apply

Локальный пример:

~~~text
uv run prefect deploy --prefect-file prefect/prefect.test.yaml
~~~

Не применять production-деплой и не менять расписание без явного разрешения.

## Docker

- Использовать internal uv base image, закреплённый в project или шаблоне.
- Создавать non-root app user.
- Сначала копировать pyproject.toml и lock, выполнять uv sync --frozen --no-dev.
- Затем копировать source.
- Не добавлять secret в image.
- Проверять entrypoint module import внутри image.

## CI

Подключать central prefect.yml через pinned prefect-v* tag. Project CI задаёт SRC_DIR и IMAGE_NAME. Credentials PREFECT_TEST/PROD_API_URL и PREFECT_TEST/PROD_API_KEY хранить на group level по внутреннему contract.

## Release

- Test deployment использует test-specific image.
- Production использует immutable SemVer tag.
- Version сверить с pyproject.toml и CHANGELOG.
- Проверить rollback на предыдущий image tag.
- При наличии доступа проверить schedule overlap, timezone и состояние old deployment. Иначе проверить только deployment config и отметить remote state как непроверенный.
