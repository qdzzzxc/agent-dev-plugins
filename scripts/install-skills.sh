#!/usr/bin/env bash
# Раскладывает скиллы в каталог, откуда их читает кодинговый агент.
# Формат SKILL.md переносимый, поэтому агенту достаточно увидеть каталоги скиллов.
#
#   ./scripts/install-skills.sh --agent codex
#   ./scripts/install-skills.sh --agent agents --plugins python-core,python-service
#   ./scripts/install-skills.sh --target ~/.config/my-agent/skills --mode copy
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target=""
mode="symlink"
selected=""

usage() {
  cat <<EOF
Использование: install-skills.sh [--agent <имя>] [--target <каталог>] [--mode symlink|copy] [--plugins a,b]

  --agent claude    ~/.claude/skills          личные скиллы Claude Code
  --agent codex     ~/.codex/skills           личные скиллы Codex
  --agent agents    <текущий проект>/.agents/skills
                                              переносимый каталог, который читают
                                              Codex и другие агенты, поднимаясь вверх
                                              по дереву от рабочего каталога
  --target <каталог>                          любой другой каталог
  --mode symlink    симлинки (по умолчанию): git pull сразу обновляет скиллы
  --mode copy       копии: для агентов, которые не ходят по симлинкам
  --plugins a,b     только указанные плагины, по умолчанию все

Доступные плагины: $(ls -m "$repo_root/plugins" | tr -d '\n')
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --agent)
      case "${2:-}" in
        claude) target="$HOME/.claude/skills" ;;
        codex) target="$HOME/.codex/skills" ;;
        agents) target="$PWD/.agents/skills" ;;
        *) echo "Неизвестный агент: ${2:-}. Используйте --target." >&2; exit 2 ;;
      esac
      shift 2 ;;
    --target) target="${2:?--target требует каталог}"; shift 2 ;;
    --mode) mode="${2:?--mode требует symlink или copy}"; shift 2 ;;
    --plugins) selected="${2:?--plugins требует список}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Неизвестный аргумент: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "$target" ]; then
  echo "Укажите --agent или --target." >&2
  usage >&2
  exit 2
fi
if [ "$mode" != "symlink" ] && [ "$mode" != "copy" ]; then
  echo "--mode принимает только symlink или copy." >&2
  exit 2
fi

plugin_dirs=()
if [ -n "$selected" ]; then
  IFS=',' read -ra names <<<"$selected"
  for name in "${names[@]}"; do
    dir="$repo_root/plugins/$name"
    [ -d "$dir" ] || { echo "Нет такого плагина: $name" >&2; exit 2; }
    plugin_dirs+=("$dir")
  done
else
  for dir in "$repo_root"/plugins/*/; do plugin_dirs+=("${dir%/}"); done
fi

mkdir -p "$target"
installed=0
for plugin_dir in "${plugin_dirs[@]}"; do
  [ -d "$plugin_dir/skills" ] || continue          # мета-плагин без своих скиллов
  for skill_dir in "$plugin_dir"/skills/*/; do
    skill_dir="${skill_dir%/}"
    name="$(basename "$skill_dir")"
    rm -rf "$target/$name"
    if [ "$mode" = "symlink" ]; then
      ln -s "$skill_dir" "$target/$name"
    else
      cp -r "$skill_dir" "$target/$name"
    fi
    installed=$((installed + 1))
    echo "  $name"
  done
done

echo
echo "Установлено скиллов: $installed ($mode) в $target"
if [ "$mode" = "copy" ]; then
  echo "Режим copy не обновляется сам: после git pull запустите скрипт ещё раз."
fi
