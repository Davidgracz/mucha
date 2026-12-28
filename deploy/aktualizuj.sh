#!/bin/sh
# Pobiera nowy kod Muchy z GitHuba i restartuje ją, gdy coś się zmieniło.
# Na VPS leży jako /usr/local/bin/mucha-aktualizuj. Uruchamiać przez sudo.
set -e
D=/opt/mucha
cd /
g() { sudo -u mucha env HOME=$D git -C $D "$@"; }

przed=$(g rev-parse HEAD)
g pull -q --ff-only
po=$(g rev-parse HEAD)
if [ "$przed" = "$po" ]; then echo "Mucha jest aktualna: $(g log -1 --format='%h %s')"; exit 0; fi

g log --format='  %h %s' "$przed..$po"
if ! g diff --quiet "$przed" "$po" -- requirements.txt; then
    sudo -u mucha env HOME=$D /opt/mucha-python/uv/bin/uv pip install -q --python $D/.venv/bin/python -r $D/requirements.txt
fi
if ! g diff --quiet "$przed" "$po" -- deploy/mucha.service; then
    install -m 644 $D/deploy/mucha.service /etc/systemd/system/mucha.service
    systemctl daemon-reload
fi

echo "Restart, trwa ok. 40 sekund..."
systemctl restart mucha
sleep 10
systemctl is-active --quiet mucha || { echo "BLAD: Mucha nie wstala. Dziennik: journalctl -u mucha -n 50"; exit 1; }
echo "Mucha dziala na $(g log -1 --format='%h %s')"
