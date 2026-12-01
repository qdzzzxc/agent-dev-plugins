#!/usr/bin/env bash
# Обновляет локальный клон и печатает команды установки для Claude Code.
# Для Codex и других агентов используйте install-skills.sh.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

read -r marketplace plugins <<<"$(python3 - "$repo_root/.claude-plugin/marketplace.json" <<'PY'
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
print(data["name"], ",".join(p["name"] for p in data["plugins"]))
PY
)"

if [ -z "$(git -C "$repo_root" status --porcelain)" ]; then
  echo "Обновляю $repo_root ..."
  git -C "$repo_root" pull --ff-only
else
  echo "В рабочем каталоге есть локальные изменения — git pull пропущен."
fi

cat <<EOF

Выполните в Claude Code (в любом проекте):

  /plugin marketplace add $repo_root
  /plugin install ${plugins%%,*}@$marketplace

Весь набор ставится мета-плагином ${plugins%%,*}. Отдельные плагины:

EOF
IFS=',' read -ra names <<<"$plugins"
for name in "${names[@]:1}"; do
  echo "  /plugin install $name@$marketplace"
done

cat <<EOF

Обновление после git pull:

  /plugin marketplace update $marketplace

Проверка: /plugin -> раздел Installed plugins.
EOF
