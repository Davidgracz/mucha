"""Panel: strony się składają, publiczne niczego nie zdradzają, ID się nie zaokrąglają."""
import asyncio
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import aiohttp

from mucha import web_ui
from mucha.web_ui import WebDashboard

BIG = 720575940640331473
SECRET = "Tajna Osoba"
PRIVATE = ("/live", "/details", "/affinity", "/config", "/logout")


async def snapshot():
    return {
        "diag": {"neurons": 5}, "scores": {"stay": 0.5}, "paused": False,
        "last_event": SECRET, "last_action": SECRET, "top_neurons": [[BIG, 0.5]],
        "voice_debug": [{"guild": SECRET, "guild_id": BIG}],
        "vote_history": {BIG: [{"t": 1, "a": "stay", "c": ["stay"], "s": {}}]},
        "user_affinities": [{"display_name": SECRET}],
        "action_history": [{"detail": SECRET}], "audio_debug": {"text": SECRET},
    }


async def live(since):
    return {"since": since, "talk": [{"text": SECRET}]}


async def view(*_):
    return {"nodes": [], "last_event": SECRET, "last_action": SECRET}


async def main():
    saved = []

    def save(payload):
        saved.append(payload)
        return {"ok": True, "changed": ["discord.blocked_text_channel_ids"]}

    with tempfile.TemporaryDirectory() as tmp:
        logs = Path(tmp) / "logs"
        logs.mkdir()
        (logs / "chaser-1.log").write_text(
            "jeden\nWS payload has extra keys: 1\ndwa\n", encoding="utf-8"
        )
        panel = WebDashboard(
            snapshot, "127.0.0.1", 18799, auto_open=False,
            auth_password_env="MUCHA_TEST_PANEL",
            chaser_status_file=str(Path(tmp) / "chaser_status.json"),
            config_provider=lambda: {"channels": {"text": [{"id": BIG}]}},
            config_updater=save, live_provider=live, connectome_provider=view,
            neuromap_provider=view, association_provider=view,
            public_readonly_enabled=True,
        )
        restarts = []

        async def restart():
            restarts.append(1)

        panel._restart_service_after_config_save = restart
        # Hasło tylko na czas testu; prawdziwe jest w .env i tu się nie pojawia.
        panel.auth_password = "test"
        await panel.start()
        base = "http://127.0.0.1:18799"
        jar = aiohttp.CookieJar(unsafe=True)
        try:
            async with aiohttp.ClientSession(cookie_jar=jar) as http:
                async def text(path, code=200):
                    async with http.get(base + path, allow_redirects=False) as r:
                        assert r.status == code, (path, r.status)
                        return await r.text()

                # Bez logowania: strony prywatne zamknięte, publiczne czyste.
                for path in ("/", "/live", "/details", "/affinity", "/config"):
                    await text(path, 302)
                for path in ("/api/state", "/api/live", "/api/overview", "/api/config"):
                    await text(path, 401)
                await text("/api/public/live", 404)
                for path in ("", "/connectome", "/neuromap", "/associations"):
                    html = await text("/public" + path)
                    assert 'data-public="1"' in html and "{{" not in html
                    for link in PRIVATE:
                        assert f'href="{link}' not in html, (path, link)
                for name in ("state", "connectome", "neuromap", "associations"):
                    body = await text("/api/public/" + name)
                    if name != "connectome":
                        assert SECRET not in body, name
                login = await text("/login")
                assert "__ERROR__" not in login and 'href="/config"' not in login

                async with http.post(
                    base + "/login", data={"username": "admin", "password": "zle"}
                ) as r:
                    assert r.status == 401 and "Nieprawidłowy" in await r.text()
                async with http.post(
                    base + "/login", data={"username": "admin", "password": "test"}
                ) as r:
                    assert r.status == 200 and str(r.url) == base + "/"

                for path in ("/", "/live", "/details", "/affinity", "/config",
                             "/connectome", "/neuromap", "/associations"):
                    html = await text(path)
                    assert "{{" not in html and "__REFRESH__" not in html, path
                    assert html.count("aria-current=page") == 1, path

                assert json.loads(await text("/api/live?since=7"))["since"] == 7
                assert json.loads(await text("/api/live?since=zle"))["since"] == 0

                # Długie ID przechodzą jako tekst, bo JavaScript by je zaokrąglił.
                state = json.loads(await text("/api/state"))
                assert state["top_neurons"][0][0] == str(BIG)
                assert state["voice_debug"][0]["guild_id"] in state["vote_history"]
                config = json.loads(await text("/api/config"))
                assert config["channels"]["text"][0]["id"] == str(BIG)
                async with http.post(
                    base + "/api/config", json={"blocked_text_channel_ids": [str(BIG)]}
                ) as r:
                    answer = await r.json()
                await asyncio.sleep(0)
                assert saved == [{"blocked_text_channel_ids": [str(BIG)]}]
                windows = web_ui.os.name == "nt"
                assert answer["restart"]["scheduled"] is (not windows)
                assert bool(restarts) is (not windows)

                overview = json.loads(await text("/api/overview"))
                if windows:
                    assert overview["logs"]["chaser"] == ["jeden", "dwa"]
                    assert overview["services"]["mucha"]["memory_bytes"] > 1_000_000
        finally:
            await panel.stop()

    # Każdy element, którego szuka skrypt strony, istnieje.
    for name in dir(web_ui):
        if name.endswith("HTML"):
            page = getattr(web_ui, name)
            script = page.split("<main>")[1]
            ids = set(re.findall(r'id="([\w-]+)"', page))
            used = set(re.findall(r'(?:\$|put)\("([\w-]+)"', script))
            assert used <= ids | {"conn", "guilds"}, (name, used - ids)
    print("OK: panel")


asyncio.run(main())
