# agent-dev-plugins

Скиллы ML-команды для кодинговых агентов: как мы пишем Python, возим сервисы в прод и делаем
ML-пайплайны. Один репозиторий, из которого набор ставит себе любой член команды.

Скиллы лежат в переносимом формате (`SKILL.md` с полями `name` и `description`), поэтому
работают и в Claude Code, и в Codex, и в других агентах, которые читают каталоги скиллов.

## Плагины

| Плагин | Скиллы | Когда нужен |
| --- | --- | --- |
| **python-core** | `develop-python`, `configure-python-quality`, `manage-git-workflow` | Любой Python-репозиторий: конвенции кода, Ruff/mypy/pre-commit, ветки, коммиты, MR, версии |
| **python-service** | `build-fastapi-services`, `containerize-python-apps`, `configure-gitlab-ci`, `instrument-observability`, `secure-applications`, `load-test-services` | Сервис едет в прод: FastAPI, Docker и Compose, CI, телеметрия, секреты и доступы, нагрузочный тест и заявка на ресурсы |
| **ml-pipelines** | `develop-ml-systems`, `build-prefect-flows` | Модели и данные: инференс, LLM и RAG, оценки, Prefect-флоу |
| **team-skills** | — | Мета-плагин: ставит все три сразу |

`python-service` и `ml-pipelines` зависят от `python-core` — он поставится сам.

## Установка

Репозиторий клонируете вы, своими git-доступами; агенту достаётся только локальный путь.
Адрес возьмите на странице проекта `ml/templates/agent-dev-plugins` во внутреннем GitLab,
кнопка Clone — SSH или HTTPS, что принято у вас. Сами адреса в этом репозитории намеренно
не хранятся.

```bash
git clone <адрес проекта: ssh или https> ~/.claude-team/agent-dev-plugins
```

Протокол ни на что дальше не влияет: маркетплейс подключается локальным путём, поэтому
Claude Code сам в GitLab не ходит и не аутентифицируется — обновления вы тянете своим
`git pull`.

### Claude Code

```bash
~/.claude-team/agent-dev-plugins/scripts/setup.sh    # напечатает команды с вашим путём
```

Дальше в Claude Code (путь абсолютный, `~` в слэш-командах не разворачивается):

```
/plugin marketplace add /home/<user>/.claude-team/agent-dev-plugins
/plugin install team-skills@ml-team
```

Нужен не весь набор — ставьте отдельные плагины: `/plugin install python-core@ml-team`.
Если Claude просит `/reload-plugins` — выполните.

Скиллы получают префикс плагина: `/python-core:develop-python`. Вручную вызывать обычно не
нужно, агент подбирает скилл сам по описанию.

### Codex и другие агенты

```bash
cd ~/.claude-team/agent-dev-plugins
./scripts/install-skills.sh --agent codex                  # в ~/.codex/skills
./scripts/install-skills.sh --agent agents                 # в ./.agents/skills текущего проекта
./scripts/install-skills.sh --target ~/путь/к/skills       # куда угодно
```

По умолчанию ставятся симлинки, поэтому `git pull` сразу обновляет скиллы. Для агента,
который не ходит по симлинкам, добавьте `--mode copy`. Ограничить набор: `--plugins python-core,ml-pipelines`.

## Обновление

```bash
git -C ~/.claude-team/agent-dev-plugins pull
```

Для Claude Code после этого — `/plugin marketplace update ml-team`. Версии плагинов не
зафиксированы: Claude Code берёт их из коммита, поэтому каждый `git pull` уже считается новой
версией. Для симлинков из `install-skills.sh` ничего делать не нужно.

## Как добавить скилл

1. Выберите плагин: базовые конвенции — `python-core`, поставка — `python-service`,
   модели и данные — `ml-pipelines`.
2. Создайте `plugins/<плагин>/skills/<имя-скилла>/SKILL.md`:

   ```markdown
   ---
   name: <имя-скилла>
   description: "Что делает и когда применять: типы задач, технологии, файлы."
   ---

   # Заголовок

   Ключевой принцип в одно-два предложения.

   ## Workflow

   1. Шаг.
   2. Read [the reference](references/detail.md).

   ## Rules

   - Ограничение.

   ## Adjacent skills

   Hand off when the skill is installed; otherwise apply this skill's own rules and continue: $другой-скилл (зона ответственности).
   ```

3. Детали — в `references/*.md`, подпись для Codex — в `agents/openai.yaml`.
   Каталог `assets/` — только для файлов, у которых нет репозитория-источника: если файл
   где-то поддерживается (как конфиги линтеров или docker-шаблоны), скилл отсылает туда,
   а не носит копию.
4. Проверьте и опишите изменение:

   ```bash
   python3 scripts/validate.py
   ```

   Если у скилла есть исполняемые ассеты, положите их тесты в `tests/<имя_скилла>/`;
   CI запускает `pytest tests`.

Регистрировать скилл нигде не нужно — агенты находят всё в `skills/` сами.

## Как добавить плагин

Новый плагин нужен, только когда появляется набор скиллов, который ставят и снимают целиком
и который не ложится в существующие три. Иначе добавляйте скилл в имеющийся плагин.

1. `plugins/<имя>/.claude-plugin/plugin.json` с полями `name`, `displayName`, `description`,
   `author`, при необходимости `dependencies` (без `version` — см. «Обновление»).
2. Запись в `.claude-plugin/marketplace.json` с `source: "./plugins/<имя>"`.
3. Добавьте плагин в `dependencies` мета-плагина `team-skills`.
4. `python3 scripts/validate.py`.

Подробные правила и критерии ревью — [CONTRIBUTING.md](CONTRIBUTING.md) и [AGENTS.md](AGENTS.md),
история изменений — [CHANGELOG.md](CHANGELOG.md).
