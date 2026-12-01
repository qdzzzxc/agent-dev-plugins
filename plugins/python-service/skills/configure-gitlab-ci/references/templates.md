# Central GitLab CI templates

Источник: проект ml/templates/ci-templates во внутреннем GitLab. Адрес хоста брать из remote текущего репозитория, а не из этого файла.

## Selection

| Project | File | Tag family | Required project variables |
|---|---|---|---|
| Python service | /service.yml | service-v* | SRC_DIR, IMAGE_NAME |
| Python library | /library.yml | library-v* | PACKAGE_DIR, TESTS_DIR, optional DOCS_TEMPLATE |
| Prefect flow | /prefect.yml | prefect-v* | SRC_DIR, IMAGE_NAME |
| Backend + frontend plugin | /plugin.yml | plugin-v* | BACKEND_DIR, FRONTEND_DIR, IMAGE_NAME; optional context/image overrides |

Snapshot tags from the supplied archive:

- service-v1.0.2;
- library-v1.0.1;
- prefect-v1.0.0;
- plugin-v1.0.0.

Не считать snapshot актуальной версией. Если источник шаблонов доступен, проверить текущий versioned tag и влияние миграции. Если недоступен, сохранить существующий pin или использовать snapshot с явной пометкой, что актуальность не проверена.

## Include examples

Service:

~~~yaml
include:
  - project: "ml/templates/ci-templates"
    ref: "service-v1.0.2"
    file: "/service.yml"

variables:
  SRC_DIR: "src"
  IMAGE_NAME: "$HARBOR_URL/ml/my-service"
~~~

Library:

~~~yaml
include:
  - project: "ml/templates/ci-templates"
    ref: "library-v1.0.1"
    file: "/library.yml"

variables:
  PACKAGE_DIR: "my_lib"
  TESTS_DIR: "tests"
~~~

Plugin:

~~~yaml
include:
  - project: "ml/templates/ci-templates"
    ref: "plugin-v1.0.0"
    file: "/plugin.yml"

variables:
  BACKEND_DIR: "backend"
  FRONTEND_DIR: "frontend"
  IMAGE_NAME: "$HARBOR_URL/ml/my-plugin"
~~~

## Plugin contract

Ожидается repository:

~~~text
backend/
  pyproject.toml
  src/
  tests/
  Dockerfile
frontend/
  package.json
  .npmrc
deploy/
  docker-compose.portainer.prod.yml
~~~

Frontend package.json должен иметь typecheck, test и build scripts. Multi-stage Dockerfile собирает frontend и добавляет bundle в backend image.

## Overrides

Переопределять job только в .gitlab-ci.yml проекта и только при обоснованной причине. Для отключения использовать rules when: never. Custom security/test job добавлять в существующий stage и ограничивать rules нужными events.

После include проверить:

- hidden helpers и inherited variables;
- MR, test и main rules;
- artifacts/cache;
- image tags;
- deploy side effects;
- version checks.

## Template repository release

Каждый template versioned независимо. При изменении central template:

1. Изменить только нужный YAML.
2. Обновить его _CI_TEMPLATE_VERSION.
3. Проверить backward compatibility.
4. Создать commit по convention template repository.
5. Создать prefixed tag нужной family.
6. Push/tag выполнять только с authorization.

Обновлять только consumers, явно входящие в scope задачи. Остальные затронутые проекты перечислить без изменения.
