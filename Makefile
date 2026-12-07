.PHONY: help status files camera slice panel mcp test discover

PY := .venv/bin/python
NODE := $(shell ls -d .tools/node-v*/bin/node 2>/dev/null | head -1)

help:
	@echo "Управление FlashForge Adventurer 5M"
	@echo
	@echo "  make status     состояние принтера"
	@echo "  make files      список файлов"
	@echo "  make camera     снимок с камеры"
	@echo "  make panel      веб-панель на 127.0.0.1:8777"
	@echo "  make discover   найти принтер в сети"
	@echo "  make test       проверить все компоненты"
	@echo "  make mcp        самопроверка MCP-сервера"
	@echo
	@echo "  make slice M=models/part.stl Q=standard M2=pla"

status:
	@$(PY) ffp status

files:
	@$(PY) ffp files

camera:
	@$(PY) ffp camera -o output/camera.jpg

discover:
	@$(PY) ffp discover

panel:
	@$(PY) ffp panel

slice:
	@$(PY) ffp slice $(M) -q $(or $(Q),standard) -m $(or $(M2),pla)

mcp:
	@$(NODE) mcp/server.mjs --selftest

test:
	@echo "== принтер =="
	@$(PY) ffp probe
	@echo
	@echo "== библиотека =="
	@$(PY) -c "import ffprinter; print('версия', ffprinter.__version__)"
	@echo
	@echo "== слайсер =="
	@$(PY) -c "from ffprinter import slicer; p=slicer.find_binary(); print('найден:', p) if p else print('НЕ найден')"
	@echo
	@echo "== MCP =="
	@$(NODE) -e "console.log('Node.js', process.version)"
