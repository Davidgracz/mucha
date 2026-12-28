#!/bin/sh
# Start Muchy na Linuksie. Zapisuje w dzienniku, na jakim kodzie, ustawieniach
# i stanie wystartowała, tak jak tools/start_local.py na Windows.
cd "$(dirname "$0")/.." || exit 1

sum() { if [ -f "$1" ]; then sha256sum "$1" | cut -d' ' -f1; else echo brak; fi; }

MUCHA_RUN_INFO="start: $(date --iso-8601=seconds)
python: $(.venv/bin/python -c 'import platform; print(platform.python_version(), platform.platform())')
commit: $(git rev-parse HEAD) ($(git branch --show-current))
zmiany poza commitem: $(git status --porcelain | tr '\n' ';')
sha256 config.toml: $(sum config.toml)
sha256 config.local.toml: $(sum config.local.toml)
sha256 data/connectome/manifest.json: $(sum data/connectome/manifest.json)
sha256 state/brain_state.npz: $(sum state/brain_state.npz)"
export MUCHA_RUN_INFO
echo "$MUCHA_RUN_INFO" | sed 's/^/# /'

# exec: sygnał zatrzymania ma trafić prosto do bota, żeby zapisał mózg.
exec .venv/bin/python -X utf8 -u bot.py
