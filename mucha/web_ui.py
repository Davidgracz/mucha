from __future__ import annotations

import asyncio
import ctypes
import hashlib
import hmac
import json
import logging
import os
import shutil
import subprocess
import time
import webbrowser
from pathlib import Path
from typing import Awaitable, Callable

from aiohttp import web

log = logging.getLogger("mucha.web")

SnapshotProvider = Callable[[], Awaitable[dict]]
ConnectomeProvider = Callable[[bool, str | None], Awaitable[dict]]
NeuromapProvider = Callable[[str], Awaitable[dict]]
AssociationProvider = Callable[[], Awaitable[dict]]
LiveProvider = Callable[[int], Awaitable[dict]]
ConfigProvider = Callable[[], dict]
ConfigUpdater = Callable[[dict], dict]

# Strony panelu leżą w mucha/web/: jeden szablon, wspólny styl i skrypt.
_WEB = Path(__file__).with_name("web")
_NAV = (
    ("index", "/", "Teraz"),
    ("live", "/live", "Na żywo"),
    ("connectome", "/connectome", "Obwody"),
    ("neuromap", "/neuromap", "Mapa mózgu"),
    ("associations", "/associations", "Słowa"),
    ("affinity", "/affinity", "Ludzie"),
    ("details", "/details", "Pomiary"),
    ("config", "/config", "Ustawienia"),
)
# Publicznie widać tylko strony bez osób, rozmów, kanałów i ustawień.
_PUBLIC_NAV = (
    ("public", "/public", "Podgląd"),
    ("connectome", "/public/connectome", "Obwody"),
    ("neuromap", "/public/neuromap", "Mapa mózgu"),
    ("associations", "/public/associations", "Słowa"),
)


def _safe_ids(value):
    """Zamienia długie liczby na tekst.

    JavaScript zaokrągla liczby powyżej 2**53, więc ID kanałów Discorda
    i root_id neuronów FlyWire zmieniałyby się w przeglądarce.
    """
    if isinstance(value, dict):
        return {key: _safe_ids(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_ids(item) for item in value]
    if isinstance(value, int) and abs(value) > 2**53:
        return str(value)
    return value


def _json(data, status: int = 200) -> web.Response:
    return web.json_response(
        _safe_ids(data),
        status=status,
        dumps=lambda x: json.dumps(x, ensure_ascii=False),
    )


def _web_file(name: str) -> str:
    return (_WEB / name).read_text(encoding="utf-8").strip()


def _page(name: str, title: str, public: bool = False) -> str:
    nav = () if name == "login" else _PUBLIC_NAV if public else _NAV
    links = "".join(
        f'<a href="{href}"{" aria-current=page" if key == name else ""}>{label}</a>'
        for key, href, label in nav
    )
    session = (
        ""
        if name == "login"
        else '<a href="/login">Zaloguj</a>'
        if public
        else '<a href="/logout">Wyloguj</a>'
    )
    body = _web_file(f"{name}.html").replace("{{GROUPS}}", _web_file("settings.js"))
    html = _web_file("layout.html")
    for key, value in (
        ("PUBLIC", "1" if public else ""),
        ("TITLE", title),
        ("CSS", _web_file("style.css")),
        ("HOME", "/public" if public else "/"),
        ("NAV", links),
        ("SESSION", session),
        ("BODY", f"<script>\n{_web_file('app.js')}\n</script>\n{body}"),
    ):
        html = html.replace("{{" + key + "}}", value)
    return html


OVERVIEW_HTML = _page("index", "Mucha — teraz")
HTML = _page("details", "Mucha — pomiary")
LIVE_HTML = _page("live", "Mucha — na żywo")
AFFINITY_HTML = _page("affinity", "Mucha — ludzie")
CONNECTOME_HTML = _page("connectome", "Mucha — obwody")
NEUROMAP_HTML = _page("neuromap", "Mucha — mapa mózgu")
ASSOCIATIONS_HTML = _page("associations", "Mucha — słowa")
CONFIG_HTML = _page("config", "Mucha — ustawienia")
LOGIN_HTML = _page("login", "Mucha — logowanie")
PUBLIC_OVERVIEW_HTML = _page("public", "Mucha — publiczny podgląd", public=True)
PUBLIC_CONNECTOME_HTML = _page("connectome", "Mucha — obwody", public=True)
PUBLIC_NEUROMAP_HTML = _page("neuromap", "Mucha — mapa mózgu", public=True)
PUBLIC_ASSOCIATIONS_HTML = _page("associations", "Mucha — słowa", public=True)


class WebDashboard:
    def __init__(
        self,
        snapshot_provider: SnapshotProvider,
        host: str,
        port: int,
        auto_open: bool = True,
        refresh_ms: int = 500,
        history_points: int = 180,
        auth_enabled: bool = True,
        auth_username: str = "admin",
        auth_password_env: str = "MUCHA_DASHBOARD_PASSWORD",
        session_hours: int = 168,
        chaser_status_file: str = "/opt/mucha-chaser/state/chaser_status.json",
        config_provider: ConfigProvider | None = None,
        config_updater: ConfigUpdater | None = None,
        connectome_provider: ConnectomeProvider | None = None,
        neuromap_provider: NeuromapProvider | None = None,
        association_provider: AssociationProvider | None = None,
        live_provider: LiveProvider | None = None,
        public_readonly_enabled: bool = False,
        service_unit: str = "mucha.service",
    ):
        self.snapshot_provider = snapshot_provider
        self.host = host
        self.port = int(port)
        self.auto_open = bool(auto_open)
        self.refresh_ms = max(100, int(refresh_ms))
        self.history_points = max(30, int(history_points))
        self.auth_enabled = bool(auth_enabled)
        self.auth_username = str(auth_username)
        self.auth_password_env = str(auth_password_env)
        self.auth_password = os.getenv(self.auth_password_env, "")
        self.session_hours = max(1, int(session_hours))
        configured_chaser_status = Path(chaser_status_file)
        if (
            os.name == "nt"
            and not configured_chaser_status.exists()
            and str(chaser_status_file).replace("\\", "/").startswith(
                "/opt/mucha-chaser/"
            )
        ):
            configured_chaser_status = (
                Path(__file__).resolve().parents[2]
                / "mucha-chaser"
                / "state"
                / "chaser_status.json"
            )
        self.chaser_status_file = configured_chaser_status
        self.config_provider = config_provider
        self.config_updater = config_updater
        self.connectome_provider = connectome_provider
        self.neuromap_provider = neuromap_provider
        self.association_provider = association_provider
        self.live_provider = live_provider
        self.public_readonly_enabled = bool(public_readonly_enabled)
        self.service_unit = str(service_unit or "mucha.service").strip()
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None
        self._bind_host = self.host
        self._process_started_monotonic = time.monotonic()

    def _session_token(self, expires: int) -> str:
        payload = str(int(expires))
        signature = hmac.new(
            self.auth_password.encode("utf-8"),
            payload.encode("ascii"),
            hashlib.sha256,
        ).hexdigest()
        return f"{payload}.{signature}"

    def _is_authenticated(self, request: web.Request) -> bool:
        if not self.auth_enabled:
            return True
        if not self.auth_password:
            return False

        raw = request.cookies.get("mucha_dashboard_session", "")
        try:
            expires_text, signature = raw.split(".", 1)
            expires = int(expires_text)
        except (ValueError, TypeError):
            return False

        if expires < int(time.time()):
            return False

        expected = self._session_token(expires).split(".", 1)[1]
        return hmac.compare_digest(signature, expected)

    @web.middleware
    async def _auth_middleware(
        self,
        request: web.Request,
        handler,
    ) -> web.StreamResponse:
        if request.path in {"/login", "/health"}:
            return await handler(request)

        if self.public_readonly_enabled and (
            request.path == "/public"
            or request.path.startswith("/public/")
            or request.path.startswith("/api/public/")
        ):
            return await handler(request)

        if self._is_authenticated(request):
            return await handler(request)

        if request.path.startswith("/api/"):
            raise web.HTTPUnauthorized(text="authentication required")
        raise web.HTTPFound("/login")

    async def start(self) -> None:
        if self.runner is not None:
            return

        if (
            self.auth_enabled
            and not self.auth_password
            and self.host not in {"127.0.0.1", "localhost", "::1"}
        ):
            self._bind_host = "127.0.0.1"
            log.error(
                "Public Web UI requested, but %s is empty. "
                "Binding to 127.0.0.1 until a dashboard password is configured.",
                self.auth_password_env,
            )
        else:
            self._bind_host = self.host

        app = web.Application(middlewares=[self._auth_middleware])
        app.router.add_get("/", self._index)
        app.router.add_get("/live", self._live_page)
        app.router.add_get("/details", self._details)
        app.router.add_get("/affinity", self._affinity_page)
        app.router.add_get("/connectome", self._connectome_page)
        app.router.add_get("/neuromap", self._neuromap_page)
        app.router.add_get("/associations", self._associations_page)
        app.router.add_get("/config", self._config_page)
        app.router.add_get("/public", self._public_index)
        app.router.add_get("/public/connectome", self._public_connectome_page)
        app.router.add_get("/public/neuromap", self._public_neuromap_page)
        app.router.add_get("/public/associations", self._public_associations_page)
        app.router.add_get("/brain", self._brain)
        app.router.add_get("/login", self._login_get)
        app.router.add_post("/login", self._login_post)
        app.router.add_get("/logout", self._logout)
        app.router.add_get("/api/state", self._state)
        app.router.add_get("/api/connectome", self._connectome_state)
        app.router.add_get("/api/neuromap", self._neuromap_state)
        app.router.add_get("/api/associations", self._associations_state)
        app.router.add_get("/api/public/state", self._public_state)
        app.router.add_get("/api/public/connectome", self._public_connectome_state)
        app.router.add_get("/api/public/neuromap", self._public_neuromap_state)
        app.router.add_get("/api/public/associations", self._public_associations_state)
        app.router.add_get("/api/live", self._live_state)
        app.router.add_get("/api/overview", self._overview)
        app.router.add_get("/api/config", self._config_get)
        app.router.add_post("/api/config", self._config_post)
        app.router.add_get("/health", self._health)

        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, self._bind_host, self.port)
        await self.site.start()
        log.info("Web UI: http://%s:%s", self._bind_host, self.port)

        if self.auto_open and self._bind_host in {"127.0.0.1", "localhost"}:
            url = f"http://127.0.0.1:{self.port}"
            asyncio.get_running_loop().call_later(1.0, webbrowser.open, url)

    async def stop(self) -> None:
        if self.runner is not None:
            await self.runner.cleanup()
            self.runner = None
            self.site = None

    def _html(self, page: str, status: int = 200) -> web.Response:
        page = page.replace("__REFRESH__", str(self.refresh_ms))
        page = page.replace("__HISTORY__", str(self.history_points))
        return web.Response(
            text=page,
            content_type="text/html",
            status=status,
            headers={"Cache-Control": "no-cache"},
        )

    async def _index(self, request: web.Request) -> web.Response:
        return self._html(OVERVIEW_HTML)

    async def _details(self, request: web.Request) -> web.Response:
        return self._html(HTML)

    async def _affinity_page(self, request: web.Request) -> web.Response:
        return self._html(AFFINITY_HTML)

    async def _config_page(self, request: web.Request) -> web.Response:
        return self._html(CONFIG_HTML)

    async def _connectome_page(self, request: web.Request) -> web.Response:
        return self._html(CONNECTOME_HTML)

    async def _neuromap_page(self, request: web.Request) -> web.Response:
        return self._html(NEUROMAP_HTML)

    async def _live_page(self, request: web.Request) -> web.Response:
        return self._html(LIVE_HTML)

    async def _live_state(self, request: web.Request) -> web.Response:
        if self.live_provider is None:
            raise web.HTTPServiceUnavailable(text="live provider unavailable")
        try:
            since = max(0, int(request.query.get("since", "0")))
        except ValueError:
            since = 0
        return _json(await self.live_provider(since))

    async def _associations_page(self, request: web.Request) -> web.Response:
        return self._html(ASSOCIATIONS_HTML)

    def _ensure_public_enabled(self) -> None:
        if not self.public_readonly_enabled:
            raise web.HTTPNotFound(text="public dashboard disabled")

    async def _public_index(self, request: web.Request) -> web.Response:
        self._ensure_public_enabled()
        return self._html(PUBLIC_OVERVIEW_HTML)

    async def _public_connectome_page(self, request: web.Request) -> web.Response:
        self._ensure_public_enabled()
        return self._html(PUBLIC_CONNECTOME_HTML)

    async def _public_neuromap_page(self, request: web.Request) -> web.Response:
        self._ensure_public_enabled()
        return self._html(PUBLIC_NEUROMAP_HTML)

    async def _public_associations_page(self, request: web.Request) -> web.Response:
        self._ensure_public_enabled()
        return self._html(PUBLIC_ASSOCIATIONS_HTML)

    @staticmethod
    def _safe_public_state(snap: dict) -> dict:
        diag = dict(snap.get("diag") or {})
        language_diag = dict(snap.get("language_diag") or {})
        return {
            "diag": diag,
            "scores": dict(snap.get("scores") or {}),
            "language_diag": language_diag,
            "language_ready": bool(snap.get("language_ready")),
            "paused": bool(snap.get("paused")),
            "source": snap.get("source", "unknown"),
            "last_event": "ukryte w trybie publicznym",
            "last_action": "ukryte w trybie publicznym",
        }

    async def _public_state(self, request: web.Request) -> web.Response:
        self._ensure_public_enabled()
        snap = await self.snapshot_provider()
        return _json(self._safe_public_state(snap))

    async def _public_connectome_state(self, request: web.Request) -> web.Response:
        self._ensure_public_enabled()
        if self.connectome_provider is None:
            raise web.HTTPServiceUnavailable(text="connectome provider unavailable")
        raw = str(request.query.get("follow", "")).strip().lower()
        action = str(request.query.get("action", "")).strip()
        snap = await self.connectome_provider(
            raw in {"1", "true", "yes", "on"},
            action or None,
        )
        return _json(snap)

    async def _public_neuromap_state(self, request: web.Request) -> web.Response:
        self._ensure_public_enabled()
        if self.neuromap_provider is None:
            raise web.HTTPServiceUnavailable(text="neuromap provider unavailable")
        projection = str(request.query.get("projection", "xy")).strip().lower()
        if projection not in {"xy", "xz", "yz"}:
            projection = "xy"
        snap = dict(await self.neuromap_provider(projection))
        snap["last_event"] = "ukryte w trybie publicznym"
        snap["last_action"] = "ukryte w trybie publicznym"
        return _json(snap)

    async def _public_associations_state(self, request: web.Request) -> web.Response:
        self._ensure_public_enabled()
        if self.association_provider is None:
            raise web.HTTPServiceUnavailable(text="association provider unavailable")
        snap = dict(await self.association_provider())
        snap["last_event"] = "ukryte w trybie publicznym"
        snap["last_action"] = "ukryte w trybie publicznym"
        return _json(snap)

    async def _config_get(self, request: web.Request) -> web.Response:
        if self.config_provider is None:
            raise web.HTTPServiceUnavailable(text="config provider unavailable")
        payload = self.config_provider()
        payload["config_path"] = str(
            Path(__file__).resolve().parents[1] / "config.local.toml"
        )
        payload["restarts"] = os.name != "nt"
        return _json(payload)

    async def _config_post(self, request: web.Request) -> web.Response:
        if self.config_updater is None:
            raise web.HTTPServiceUnavailable(text="config updater unavailable")
        try:
            payload = await request.json()
            if not isinstance(payload, dict):
                raise ValueError("JSON musi być obiektem")
            result = self.config_updater(payload)
            changed = list(result.get("changed") or [])
            # Windows nie ma systemd; bot i tak stosuje ustawienia od razu.
            if result.get("ok") and changed and os.name != "nt":
                result["restart"] = {
                    "scheduled": True,
                    "unit": self.service_unit,
                    "delay_seconds": 1.2,
                }
                asyncio.create_task(self._restart_service_after_config_save())
            else:
                result["restart"] = {
                    "scheduled": False,
                    "unit": self.service_unit,
                }
            return _json(result)
        except (ValueError, TypeError, OSError) as exc:
            return _json({"ok": False, "error": str(exc)}, status=400)

    async def _restart_service_after_config_save(self) -> None:
        await asyncio.sleep(1.2)
        command = ["systemctl", "restart", self.service_unit]
        if hasattr(os, "geteuid") and os.geteuid() != 0:
            command = ["sudo", "-n", *command]
        try:
            subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            log.exception(
                "Nie udało się uruchomić restartu usługi %s",
                self.service_unit,
            )

    async def _brain(self, request: web.Request) -> web.StreamResponse:
        raise web.HTTPFound("/connectome")

    async def _login_get(self, request: web.Request) -> web.Response:
        if self._is_authenticated(request):
            raise web.HTTPFound("/")
        return self._html(LOGIN_HTML.replace("__ERROR__", ""))

    async def _login_post(self, request: web.Request) -> web.StreamResponse:
        if not self.auth_enabled:
            raise web.HTTPFound("/")

        form = await request.post()
        username = str(form.get("username", ""))
        password = str(form.get("password", ""))

        user_ok = hmac.compare_digest(username, self.auth_username)
        password_ok = bool(self.auth_password) and hmac.compare_digest(
            password,
            self.auth_password,
        )

        if not (user_ok and password_ok):
            return self._html(
                LOGIN_HTML.replace("__ERROR__", "Nieprawidłowy login lub hasło."),
                status=401,
            )

        expires = int(time.time() + self.session_hours * 3600)
        response = web.HTTPFound("/")
        response.set_cookie(
            "mucha_dashboard_session",
            self._session_token(expires),
            max_age=self.session_hours * 3600,
            httponly=True,
            samesite="Strict",
            secure=request.headers.get("X-Forwarded-Proto", "").lower()
            == "https",
        )
        return response

    async def _logout(self, request: web.Request) -> web.StreamResponse:
        response = web.HTTPFound("/login")
        response.del_cookie("mucha_dashboard_session")
        return response

    async def _state(self, request: web.Request) -> web.Response:
        snap = await self.snapshot_provider()
        return _json(snap)

    async def _connectome_state(
        self,
        request: web.Request,
    ) -> web.Response:
        if self.connectome_provider is None:
            raise web.HTTPServiceUnavailable(
                text="connectome provider unavailable"
            )
        raw = str(request.query.get("follow", "")).strip().lower()
        follow_activity = raw in {"1", "true", "yes", "on"}
        action = str(request.query.get("action", "")).strip()
        snap = await self.connectome_provider(
            follow_activity,
            action or None,
        )
        return _json(snap)

    async def _neuromap_state(
        self,
        request: web.Request,
    ) -> web.Response:
        if self.neuromap_provider is None:
            raise web.HTTPServiceUnavailable(
                text="neuromap provider unavailable"
            )
        projection = str(
            request.query.get("projection", "xy")
        ).strip().lower()
        if projection not in {"xy", "xz", "yz"}:
            projection = "xy"
        snap = await self.neuromap_provider(projection)
        return _json(snap)

    async def _associations_state(
        self,
        request: web.Request,
    ) -> web.Response:
        if self.association_provider is None:
            raise web.HTTPServiceUnavailable(
                text="association provider unavailable"
            )
        snap = await self.association_provider()
        return _json(snap)

    async def _service_status(self, unit: str) -> dict:
        if os.name == "nt":
            if unit == "mucha.service":
                memory_bytes = 0
                try:
                    class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                        _fields_ = [
                            ("cb", ctypes.c_ulong),
                            ("PageFaultCount", ctypes.c_ulong),
                            ("PeakWorkingSetSize", ctypes.c_size_t),
                            ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t),
                            ("PeakPagefileUsage", ctypes.c_size_t),
                        ]

                    counters = PROCESS_MEMORY_COUNTERS()
                    counters.cb = ctypes.sizeof(counters)
                    # Bez typu 64-bitowy uchwyt jest ucinany i pamięć wychodzi 0.
                    process = ctypes.c_void_p(-1)
                    if ctypes.windll.psapi.GetProcessMemoryInfo(
                        process,
                        ctypes.byref(counters),
                        counters.cb,
                    ):
                        memory_bytes = int(counters.WorkingSetSize)
                except (AttributeError, OSError, ValueError):
                    memory_bytes = 0

                return {
                    "unit": unit,
                    "active": True,
                    "active_state": "active",
                    "sub_state": "local-windows",
                    "pid": os.getpid(),
                    "memory_bytes": memory_bytes,
                    "cpu_seconds": float(time.process_time()),
                    "uptime_seconds": max(
                        0.0,
                        time.monotonic() - self._process_started_monotonic,
                    ),
                    "error": "",
                }

            if unit == "mucha-chaser.service":
                status = self._chaser_status()
                active = bool(status.get("online")) if status else False
                try:
                    started_at = float(status.get("started_at") or 0.0)
                except (TypeError, ValueError):
                    started_at = 0.0
                return {
                    "unit": unit,
                    "active": active,
                    "active_state": "active" if active else "inactive",
                    "sub_state": "local-windows" if active else "status-file",
                    "pid": 0,
                    "memory_bytes": 0,
                    "cpu_seconds": 0.0,
                    "uptime_seconds": (
                        max(0.0, time.time() - started_at)
                        if started_at
                        else 0.0
                    ),
                    "error": (
                        ""
                        if status
                        else f"Brak statusu: {self.chaser_status_file}"
                    ),
                }

            return {
                "unit": unit,
                "active": False,
                "active_state": "unknown",
                "sub_state": "windows",
                "pid": 0,
                "memory_bytes": 0,
                "cpu_seconds": 0.0,
                "uptime_seconds": 0.0,
                "error": "Usługa systemd niedostępna w Windows.",
            }

        props = (
            "ActiveState,SubState,MainPID,MemoryCurrent,CPUUsageNSec,"
            "ActiveEnterTimestampMonotonic"
        )
        try:
            proc = await asyncio.create_subprocess_exec(
                "systemctl",
                "show",
                unit,
                f"--property={props}",
                "--no-pager",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=3.0,
            )
        except Exception as exc:
            return {
                "unit": unit,
                "active": False,
                "error": f"{type(exc).__name__}: {exc}",
            }

        data: dict[str, str] = {}
        for line in stdout.decode("utf-8", "replace").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                data[key] = value

        def as_int(value: str | None) -> int:
            try:
                return int(value or 0)
            except ValueError:
                return 0

        entered_us = as_int(data.get("ActiveEnterTimestampMonotonic"))
        uptime = (
            max(0.0, time.monotonic() - entered_us / 1_000_000.0)
            if entered_us
            else 0.0
        )
        return {
            "unit": unit,
            "active": data.get("ActiveState") == "active",
            "active_state": data.get("ActiveState", "unknown"),
            "sub_state": data.get("SubState", "unknown"),
            "pid": as_int(data.get("MainPID")),
            "memory_bytes": as_int(data.get("MemoryCurrent")),
            "cpu_seconds": as_int(data.get("CPUUsageNSec")) / 1_000_000_000.0,
            "uptime_seconds": uptime,
            "error": stderr.decode("utf-8", "replace").strip(),
        }

    def _system_status(self) -> dict:
        if os.name == "nt":
            total = 0
            available = 0
            try:
                class MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]

                status = MEMORYSTATUSEX()
                status.dwLength = ctypes.sizeof(status)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(
                    ctypes.byref(status)
                ):
                    total = int(status.ullTotalPhys)
                    available = int(status.ullAvailPhys)
            except (AttributeError, OSError, ValueError):
                pass

            try:
                get_tick_count_64 = ctypes.windll.kernel32.GetTickCount64
                get_tick_count_64.restype = ctypes.c_ulonglong
                uptime = float(get_tick_count_64()) / 1000.0
            except (AttributeError, OSError, ValueError):
                uptime = 0.0

            try:
                disk_root = Path.cwd().anchor or (
                    os.environ.get("SystemDrive", "C:") + "\\"
                )
                disk = shutil.disk_usage(disk_root)
            except OSError:
                disk = shutil.disk_usage(Path.cwd())

            used = max(0, total - available)
            percent = (used / total * 100.0) if total else 0.0
            return {
                "platform": "windows",
                "uptime_seconds": uptime,
                "load": [],
                "mem_total": total,
                "mem_available": available,
                "mem_used": used,
                "mem_percent": percent,
                "disk_total": disk.total,
                "disk_used": disk.used,
                "disk_free": disk.free,
            }

        mem: dict[str, int] = {}
        try:
            for line in Path("/proc/meminfo").read_text(
                encoding="utf-8",
            ).splitlines():
                if ":" not in line:
                    continue
                key, value = line.split(":", 1)
                number = value.strip().split()[0]
                mem[key] = int(number) * 1024
        except (OSError, ValueError):
            pass

        try:
            uptime = float(
                Path("/proc/uptime").read_text(
                    encoding="utf-8",
                ).split()[0]
            )
        except (OSError, ValueError, IndexError):
            uptime = 0.0

        try:
            load = list(os.getloadavg())
        except (OSError, AttributeError):
            load = []

        disk_root = Path.cwd().anchor or "/"
        disk = shutil.disk_usage(disk_root)
        total = int(mem.get("MemTotal", 0))
        available = int(mem.get("MemAvailable", 0))
        used = max(0, total - available)
        percent = (used / total * 100.0) if total else 0.0

        return {
            "platform": "linux",
            "uptime_seconds": uptime,
            "load": load,
            "mem_total": total,
            "mem_available": available,
            "mem_used": used,
            "mem_percent": percent,
            "disk_total": disk.total,
            "disk_used": disk.used,
            "disk_free": disk.free,
        }

    def _chaser_status(self) -> dict:
        try:
            return json.loads(
                self.chaser_status_file.read_text(encoding="utf-8")
            )
        except (OSError, json.JSONDecodeError):
            return {}

    @staticmethod
    def _log_file_tail(folder: Path, lines: int) -> list[str]:
        """Koniec najnowszego dziennika launchera, bez powtarzalnego szumu."""
        try:
            newest = max(folder.glob("*.log"), key=lambda x: x.stat().st_mtime)
            with newest.open("rb") as handle:
                handle.seek(max(0, newest.stat().st_size - 65536))
                text = handle.read().decode("utf-8", "replace")
        except (OSError, ValueError):
            return [f"Brak dziennika w {folder}"]
        noise = ("WS payload has extra keys", "ffmpeg process")
        rows = [x for x in text.splitlines() if x and not any(n in x for n in noise)]
        return rows[-lines:]

    async def _journal_tail(self, unit: str, lines: int = 18) -> list[str]:
        if os.name == "nt":
            folder = (
                Path(__file__).resolve().parents[1] / "state" / "logs"
                if unit == "mucha.service"
                else self.chaser_status_file.parent / "logs"
            )
            return await asyncio.to_thread(self._log_file_tail, folder, lines)

        try:
            proc = await asyncio.create_subprocess_exec(
                "journalctl",
                "-u",
                unit,
                "-n",
                str(max(1, min(50, int(lines)))),
                "--no-pager",
                "-o",
                "cat",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(),
                timeout=3.0,
            )
            if proc.returncode != 0:
                message = stderr.decode("utf-8", "replace").strip()
                return [message] if message else []
            return stdout.decode(
                "utf-8",
                "replace",
            ).splitlines()[-lines:]
        except Exception as exc:
            return [f"{type(exc).__name__}: {exc}"]

    async def _overview(self, request: web.Request) -> web.Response:
        snapshot_task = asyncio.create_task(self.snapshot_provider())
        mucha_task = asyncio.create_task(
            self._service_status("mucha.service")
        )
        chaser_task = asyncio.create_task(
            self._service_status("mucha-chaser.service")
        )
        mucha_logs_task = asyncio.create_task(
            self._journal_tail("mucha.service")
        )
        chaser_logs_task = asyncio.create_task(
            self._journal_tail("mucha-chaser.service")
        )

        snapshot, mucha, chaser, mucha_logs, chaser_logs = await asyncio.gather(
            snapshot_task,
            mucha_task,
            chaser_task,
            mucha_logs_task,
            chaser_logs_task,
        )

        payload = {
            "now": time.time(),
            "snapshot": snapshot,
            "system": self._system_status(),
            "services": {
                "mucha": mucha,
                "chaser": chaser,
            },
            "chaser_status": self._chaser_status(),
            "logs": {
                "mucha": mucha_logs,
                "chaser": chaser_logs,
            },
        }
        return _json(payload)

    async def _health(self, request: web.Request) -> web.Response:
        return web.json_response({"ok": True})
