# GitLab CI variables and secrets

## Project variables

IMAGE_NAME задаёт имя, под которым пайплайн собирает образ. Compose-файлы проекта должны
ссылаться на это же имя, а не заводить своё написание.

### Service

- SRC_DIR: по умолчанию src.
- IMAGE_NAME: обязательный полный путь в Harbor, включая сегмент проекта.

### Library

- PACKAGE_DIR: обязательный путь к пакету.
- TESTS_DIR: по умолчанию tests.
- DOCS_TEMPLATE: по умолчанию lib.

### Prefect

- SRC_DIR: по умолчанию src.
- IMAGE_NAME: обязательный полный путь в Harbor.

### Plugin

- BACKEND_DIR: по умолчанию backend.
- FRONTEND_DIR: по умолчанию frontend.
- DOCKER_CONTEXT: по умолчанию корень репозитория.
- DOCKERFILE: по умолчанию backend/Dockerfile.
- IMAGE_NAME: обязательный путь в Harbor.
- UV_IMAGE: внутренний образ uv, закреплённый в текущем проекте или в центральном шаблоне.
- NODE_IMAGE: в snapshot-архиве по умолчанию node:22-alpine.

## Group-level secrets

- CI_TEMPLATES_TOKEN: токен с областью read_api для проверки версии шаблона.
- HARBOR_URL.
- HARBOR_USER.
- HARBOR_PASSWORD: robot-токен, Masked.
- MAIN_DEVPI_INDEX.
- TEST_DEVPI_INDEX.
- DEVPI_USER.
- DEVPI_PASSWORD.
- PREFECT_PROD_API_URL.
- PREFECT_PROD_API_KEY.
- PREFECT_TEST_API_URL.
- PREFECT_TEST_API_KEY.

Проверить реальный ID проекта ci-templates: в архиве стоит заглушка 12345, оставлять её нельзя.

## Project-level deployment secrets

- PORTAINER_WEBHOOK_TEST.
- PORTAINER_WEBHOOK_MAIN.
- Для плагина NPM_TOKEN: область read-package, флаги Masked и Protected.

## npm in Docker

Передавать NPM_TOKEN как BuildKit secret:

~~~dockerfile
RUN --mount=type=secret,id=npm_token \
    NPM_TOKEN=$(cat /run/secrets/npm_token) npm ci
~~~

Сборка в CI должна использовать secret id npm_token из окружения. Не передавать токен через ARG или ENV и не копировать .npmrc с подставленным значением в runtime-образ.

## Scope and protection

- Групповую область использовать только для общих учётных данных, нужных всем соответствующим проектам.
- Проектную область использовать для деплой-вебхуков и токенов конкретного проекта.
- Включать Masked для секретов.
- Включать Protected, если учётные данные должны работать только на защищённых ветках и тегах.
- Ограничивать роль и область токена минимумом: проверка версии шаблона требует read_api и роли Reporter.
- Не выводить переменные через echo, env, set -x или отладочные артефакты.

## Naming drift

Контракты центрального архива используют HARBOR_URL, часть шаблонов проектов — DOCKERHUB_URL. Перед изменением:

1. открыть реально закреплённый центральный YAML;
2. найти переменную, которая действительно используется для docker login и сборки образа;
3. привести IMAGE_NAME проекта к этому контракту;
4. не задавать оба имени как молчаливый fallback.

## Verification

- Проверить, что в файлах нет ни настоящих секретов, ни правдоподобных заглушек, похожих на действующий токен.
- При наличии доступа проверить флаги Masked и Protected в настройках GitLab. Без доступа отметить их как непроверенные.
- Проверить, что секрет не попадает в слой образа, артефакт, dotenv-отчёт или лог.
- При наличии доступа проверить правила веток для production-секретов. По одному YAML не заявлять, что удалённая защита настроена.
