"""Most do moda Minecraft: WebSocket między serwerem gry a Muchą.

Most tylko przenosi wiadomości. Nie dotyka mózgu i niczego nie wybiera: co
zrobić z bodźcem, decyduje kod, który go odbiera (on_message).

Nasłuchuje na 127.0.0.1 i wymaga tokena w nagłówku, więc nie połączy się z nim
ani internet, ani strona otwarta w przeglądarce. Gdy gra stoi na innej maszynie,
public_port otwiera drugi port, widoczny z sieci: ten sam token, ale tylko przez
TLS 1.3, a mod sprawdza odcisk certyfikatu. Błąd mostu nigdy nie zatrzymuje bota.

Protokół (JSON, pole "type" w każdej wiadomości):
  mod -> Mucha   {"type": "hello", "protocol": 1, "mod": "0.1.0"}   pierwsza
  Mucha -> mod   {"type": "welcome", "protocol": 1}
  potem dowolnie w obie strony; nieznany typ odbiorca ignoruje.
  Treść wiadomości opisują minecraft_mind.py i minecraft/README.md.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import ssl
import time
from pathlib import Path
from typing import Awaitable, Callable

from aiohttp import WSCloseCode, WSMsgType, web

log = logging.getLogger("mucha.minecraft")

HOST = "127.0.0.1"
PATH = "/minecraft"
PROTOCOL = 1
MAX_MESSAGE_BYTES = 64 * 1024
MIN_TOKEN_LENGTH = 16
HELLO_TIMEOUT = 5.0
SEND_TIMEOUT = 2.0
CLOSE_TIMEOUT = 2.0
HEARTBEAT = 15.0
# Port widoczny z sieci będą zaczepiać obcy: ostrzeżenie najwyżej raz na tyle sekund.
REFUSAL_LOG_SECONDS = 60.0

# Kody zamknięcia, po których mod wie, że ponawianie nic nie da bez poprawki.
CLOSE_BAD_PROTOCOL = 4001
CLOSE_REPLACED = 4002

MessageHandler = Callable[[dict], Awaitable[None]]


def fingerprint(certificate_file: str | Path) -> str:
    """Odcisk SHA-256 certyfikatu, ten sam, który wpisuje się w ustawieniach moda."""
    pem = Path(certificate_file).read_text(encoding="ascii")
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


class MinecraftBridge:
    def __init__(
        self,
        port: int = 8766,
        token_env: str = "MUCHA_MINECRAFT_TOKEN",
        on_message: MessageHandler | None = None,
        public_port: int = 0,
        certificate_file: str = "",
        key_file: str = "",
    ):
        self.port = int(port)
        self.public_port = int(public_port)
        self.certificate_file = str(certificate_file)
        self.key_file = str(key_file)
        self.token_env = str(token_env)
        self.on_message = on_message
        self._token = b""
        self._runner: web.AppRunner | None = None
        self._socket: web.WebSocketResponse | None = None
        self._refused = 0
        self._refusal_logged = float("-inf")

    @property
    def connected(self) -> bool:
        return self._socket is not None and not self._socket.closed

    async def start(self) -> bool:
        """Włącza most. Zwraca False, gdy się nie da; bot działa wtedy bez niego."""
        if self._runner is not None:
            return True
        token = os.getenv(self.token_env, "").strip()
        if len(token) < MIN_TOKEN_LENGTH:
            log.error(
                "Most Minecraft wyłączony: ustaw w .env %s (co najmniej %s znaków)",
                self.token_env,
                MIN_TOKEN_LENGTH,
            )
            return False
        self._token = token.encode("utf-8")
        app = web.Application()
        app.router.add_get(PATH, self._handle)
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=CLOSE_TIMEOUT)
        try:
            await runner.setup()
            site = web.TCPSite(runner, HOST, self.port)
            await site.start()
        except OSError:
            log.exception("Most Minecraft nie wystartował na porcie %s", self.port)
            await runner.cleanup()
            return False
        self._runner = runner
        self.port = runner.addresses[0][1]  # port 0 oznacza dowolny wolny
        log.info("Most Minecraft: ws://%s:%s%s", HOST, self.port, PATH)
        if self.public_port:
            await self._start_public(runner)
        return True

    async def _start_public(self, runner: web.AppRunner) -> None:
        """Port widoczny z sieci. Gdy się nie uda, port lokalny działa dalej."""
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_3
            context.load_cert_chain(self.certificate_file, self.key_file)
            odcisk = fingerprint(self.certificate_file)
            await web.TCPSite(
                runner, "0.0.0.0", self.public_port, ssl_context=context
            ).start()
        except (OSError, ValueError):
            log.exception(
                "Szyfrowany port mostu %s nie wystartował (certyfikat: %s)",
                self.public_port,
                self.certificate_file,
            )
            return
        log.info(
            "Most Minecraft dla innej maszyny: port %s, odcisk certyfikatu %s",
            self.public_port,
            odcisk,
        )

    async def stop(self) -> None:
        socket, self._socket = self._socket, None
        runner, self._runner = self._runner, None
        try:
            if socket is not None:
                await self._close(socket, WSCloseCode.GOING_AWAY, b"mucha stop")
            if runner is not None:
                await runner.cleanup()
        except Exception:
            log.exception("Most Minecraft nie zamknął się czysto")

    async def send(self, kind: str, **data) -> bool:
        """Wysyła wiadomość do gry. False, gdy mod nie jest połączony."""
        socket = self._socket
        if socket is None or socket.closed:
            return False
        try:
            await asyncio.wait_for(
                socket.send_json({"type": kind, **data}), SEND_TIMEOUT
            )
            return True
        except (asyncio.TimeoutError, ConnectionError, RuntimeError):
            log.warning("Nie udało się wysłać do Minecrafta: %s", kind)
            return False

    def _authorized(self, request: web.Request) -> bool:
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        return scheme == "Bearer" and hmac.compare_digest(
            token.strip().encode("utf-8", "replace"), self._token
        )

    def _log_refusal(self) -> None:
        self._refused += 1
        now = time.monotonic()
        if now - self._refusal_logged < REFUSAL_LOG_SECONDS:
            return
        log.warning(
            "Odrzucono połączenie z mostem Minecraft: zły token (razem %s)",
            self._refused,
        )
        self._refusal_logged = now

    @staticmethod
    async def _close(socket: web.WebSocketResponse, code: int, reason: bytes) -> None:
        try:
            await asyncio.wait_for(
                socket.close(code=code, message=reason), CLOSE_TIMEOUT
            )
        except (asyncio.TimeoutError, ConnectionError, RuntimeError):
            pass

    @staticmethod
    def _parse(raw: str) -> dict | None:
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            return None
        if isinstance(data, dict) and isinstance(data.get("type"), str):
            return data
        return None

    async def _handle(self, request: web.Request) -> web.StreamResponse:
        if not self._authorized(request):
            self._log_refusal()
            raise web.HTTPUnauthorized(text="bad token")
        socket = web.WebSocketResponse(
            heartbeat=HEARTBEAT,
            max_msg_size=MAX_MESSAGE_BYTES,
            timeout=CLOSE_TIMEOUT,
        )
        await socket.prepare(request)
        if not await self._greet(socket):
            return socket

        # Nowe połączenie zastępuje stare: po padzie serwera gry stare bywa martwe.
        previous, self._socket = self._socket, socket
        if previous is not None and not previous.closed:
            await self._close(previous, CLOSE_REPLACED, b"replaced")
        log.info("Minecraft połączony")
        try:
            async for message in socket:
                if message.type is not WSMsgType.TEXT:
                    continue
                await self._dispatch(message.data)
        finally:
            if self._socket is socket:
                self._socket = None
                log.info("Minecraft rozłączony")
        return socket

    async def _greet(self, socket: web.WebSocketResponse) -> bool:
        try:
            first = await socket.receive(timeout=HELLO_TIMEOUT)
        except asyncio.TimeoutError:
            await self._close(socket, WSCloseCode.POLICY_VIOLATION, b"no hello")
            return False
        hello = self._parse(first.data) if first.type is WSMsgType.TEXT else None
        if hello is None or hello["type"] != "hello":
            await self._close(socket, WSCloseCode.POLICY_VIOLATION, b"no hello")
            return False
        if hello.get("protocol") != PROTOCOL:
            log.error(
                "Mod Minecraft ma inną wersję protokołu (%r, potrzebna %s)",
                hello.get("protocol"),
                PROTOCOL,
            )
            await self._close(socket, CLOSE_BAD_PROTOCOL, b"protocol")
            return False
        await socket.send_json({"type": "welcome", "protocol": PROTOCOL})
        return True

    async def _dispatch(self, raw: str) -> None:
        data = self._parse(raw)
        if data is None:
            log.warning("Pominięto niepoprawną wiadomość z Minecrafta")
            return
        if self.on_message is None:
            return
        try:
            await self.on_message(data)
        except Exception:
            log.exception("Błąd obsługi wiadomości z Minecrafta: %s", data["type"][:40])
