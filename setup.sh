#!/bin/bash
# Установка окружения для управления FlashForge Adventurer 5M на новом Mac.
#
# Что делает:
#   1. создаёт Python-окружение (.venv) в папке проекта
#   2. скачивает Node.js локально в .tools/ (нужен для MCP-сервера)
#   3. скачивает и устанавливает Flash Studio Desktop (слайсер)
#   4. по флагу ставит Blender и FreeCAD
#   5. создаёт config.json из шаблона
#   6. проверяет связь с принтером
#
# Использование:
#   ./setup.sh                 базовые компоненты
#   ./setup.sh --with-3d       плюс Blender и FreeCAD
#   ./setup.sh --all           всё сразу
#   ./setup.sh --skip-slicer   без слайсера (если уже стоит)
#
# Ничего не устанавливается за пределами папки проекта, кроме приложений
# в /Applications (слайсер, Blender, FreeCAD).

set -euo pipefail

cd "$(dirname "$0")"
ROOT="$PWD"

NODE_VERSION="26.14.0"
NODE_ARCH="darwin-arm64"
FLASHSTUDIO_URL="https://flashforge-resource.oss-us-east-1.aliyuncs.com/Flash%20Studio/Flash%20Studio%20Desktop%201.7.23.pkg"
BLENDER_URL="https://download.blender.org/release/Blender5.3/blender-5.3.0-macos-arm64.dmg"
FREECAD_URL="https://github.com/FreeCAD/FreeCAD/releases/download/26.3/FreeCAD_26.3-macOS15-arm64.dmg"

WITH_3D=0
SKIP_SLICER=0

for arg in "$@"; do
  case "$arg" in
    --with-3d|--all) WITH_3D=1 ;;
    --skip-slicer)   SKIP_SLICER=1 ;;
    -h|--help)       sed -n '2,30p' "$0"; exit 0 ;;
    *) echo "Неизвестный флаг: $arg"; exit 1 ;;
  esac
done

step() { printf '\n\033[1;34m==> %s\033[0m\n' "$1"; }
ok()   { printf '    \033[0;32m✓\033[0m %s\n' "$1"; }
warn() { printf '    \033[0;33m!\033[0m %s\n' "$1"; }
fail() { printf '    \033[0;31m✗\033[0m %s\n' "$1"; }

# --- 0. проверка платформы -------------------------------------------------

step "Проверка системы"
if [[ "$(uname)" != "Darwin" ]]; then
  fail "скрипт рассчитан на macOS"
  exit 1
fi
ARCH="$(uname -m)"
ok "macOS $(sw_vers -productVersion), архитектура $ARCH"

if [[ "$ARCH" == "arm64" ]]; then
  NODE_ARCH="darwin-arm64"
else
  NODE_ARCH="darwin-x64"
fi

if ! command -v python3 >/dev/null 2>&1; then
  fail "python3 не найден. Установите: xcode-select --install"
  exit 1
fi
ok "Python $(python3 -V 2>&1 | cut -d' ' -f2)"

# --- 1. Python-окружение ---------------------------------------------------

step "Python-окружение"
if [[ -d .venv ]]; then
  ok ".venv уже существует"
else
  python3 -m venv .venv
  ok ".venv создано"
fi
.venv/bin/python -m pip install --quiet --upgrade pip
ok "pip обновлён"

# Внешних зависимостей нет — библиотека использует только stdlib.
.venv/bin/python -c "import ffprinter" && ok "ffprinter импортируется"

# --- 2. Node.js локально ---------------------------------------------------

step "Node.js для MCP-сервера"
NODE_BIN="$ROOT/.tools/node-v${NODE_VERSION}-${NODE_ARCH}/bin/node"
if [[ -x "$NODE_BIN" ]]; then
  ok "уже установлен: $("$NODE_BIN" --version)"
else
  mkdir -p .tools
  TARBALL=".tools/node-v${NODE_VERSION}-${NODE_ARCH}.tar.gz"
  if [[ ! -f "$TARBALL" ]]; then
    echo "    скачивание Node.js ${NODE_VERSION}…"
    curl -fL --progress-bar -o "$TARBALL" \
      "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-${NODE_ARCH}.tar.gz"
  fi
  tar -xzf "$TARBALL" -C .tools
  rm -f "$TARBALL"
  ok "установлен: $("$NODE_BIN" --version)"
fi

# --- 3. Слайсер Flash Studio ----------------------------------------------

if [[ "$SKIP_SLICER" == "1" ]]; then
  step "Слайсер Flash Studio — пропущен по флагу"
elif [[ -d "/Applications/Flash Studio.app" ]]; then
  step "Слайсер Flash Studio"
  ok "уже установлен"
else
  step "Слайсер Flash Studio Desktop"
  PKG="$ROOT/tmp/FlashStudio.pkg"
  mkdir -p "$ROOT/tmp"
  echo "    скачивание (225 МБ)…"
  curl -fL --progress-bar -o "$PKG" "$FLASHSTUDIO_URL"
  echo "    установка в /Applications…"
  installer -pkg "$PKG" -target / >/dev/null 2>&1 || {
    warn "installer не сработал, распаковываю вручную"
    EXPAND="$ROOT/tmp/fsexpand"
    rm -rf "$EXPAND"
    pkgutil --expand-full "$PKG" "$EXPAND"
    cp -R "$EXPAND"/*/Payload/Applications/"Flash Studio.app" /Applications/
    rm -rf "$EXPAND"
  }
  rm -f "$PKG"
  ok "установлен"
fi

if [[ -d "/Applications/Flash Studio.app" ]]; then
  SLICER="/Applications/Flash Studio.app/Contents/MacOS/Flash Studio"
  if [[ -x "$SLICER" ]]; then
    ok "CLI слайсера доступен"
    if [[ "$ARCH" == "arm64" ]] && ! /usr/bin/pgrep -q oahd; then
      warn "Flash Studio собран под x86_64 — нужна Rosetta 2:"
      warn "  softwareupdate --install-rosetta --agree-to-license"
    fi
  fi
fi

# --- 4. Программы 3D-моделирования ----------------------------------------

install_dmg_app() {
  local url="$1" appname="$2" dmg="$ROOT/tmp/$(basename "$url")"
  mkdir -p "$ROOT/tmp"
  echo "    скачивание $appname…"
  curl -fL --progress-bar -o "$dmg" "$url"
  local mnt="$ROOT/tmp/mnt_$$"
  mkdir -p "$mnt"
  hdiutil attach -nobrowse -quiet "$dmg" -mountpoint "$mnt"
  cp -R "$mnt/$appname" /Applications/
  hdiutil detach "$mnt" -quiet
  rm -f "$dmg"
  rmdir "$mnt" 2>/dev/null || true
  ok "$appname установлен"
}

if [[ "$WITH_3D" == "1" ]]; then
  step "Программы 3D-моделирования"
  if [[ -d "/Applications/Blender.app" ]]; then
    ok "Blender уже установлен"
  else
    install_dmg_app "$BLENDER_URL" "Blender.app"
  fi
  if [[ -d "/Applications/FreeCAD.app" ]]; then
    ok "FreeCAD уже установлен"
  else
    install_dmg_app "$FREECAD_URL" "FreeCAD.app"
  fi
else
  step "Программы 3D-моделирования — пропущены"
  echo "    добавить: ./setup.sh --with-3d"
fi

# --- 5. Конфигурация -------------------------------------------------------

step "Конфигурация"
if [[ -f config.json ]]; then
  ok "config.json уже существует (не перезаписываю)"
else
  cp config.example.json config.json
  ok "config.json создан из шаблона"
  warn "укажите свой IP в config.json, если принтер не 10.30.3.185"
fi

# mcp.json содержит абсолютные пути, поэтому генерируется на месте.
cat > mcp/mcp.json <<MCPEOF
{
  "_comment": "Сгенерировано setup.sh. Пути привязаны к этой папке.",
  "mcpServers": {
    "flashforge-ad5m": {
      "command": "$NODE_BIN",
      "args": ["$ROOT/mcp/server.mjs"],
      "env": {
        "PRINTER_HOST": "$(.venv/bin/python -c "import json;print(json.load(open('config.json'))['host'])")"
      }
    }
  }
}
MCPEOF
ok "mcp/mcp.json обновлён под этот путь"

# --- 6. Проверка связи -----------------------------------------------------

step "Проверка принтера"
HOST="$(.venv/bin/python -c "import json;print(json.load(open('config.json'))['host'])")"
echo "    адрес: $HOST"

if ./ffp probe 2>&1 | grep -q "открыт"; then
  ok "принтер отвечает"
  ./ffp status 2>&1 | sed 's/^/    /'
else
  warn "принтер не отвечает на $HOST"
  echo "    найти его: ./ffp discover"
  echo "    затем поправить host в config.json"
fi

# --- итог ------------------------------------------------------------------

step "Готово"
cat <<'EOF'
    Дальше:

      ./ffp status              состояние принтера
      ./ffp files               файлы в памяти
      ./ffp slice model.stl     нарезать модель
      ./ffp camera -o f.jpg     снимок с камеры
      ./ffp panel               веб-панель на 127.0.0.1:8777

    Для загрузки файлов и печати нужен LAN-only режим:
      docs/lan-mode.md

    MCP-сервер:
      .tools/node-*/bin/node mcp/server.mjs --selftest
EOF
