"""Постоянный бот BeamHub в Discord: держит соединение с Gateway и отвечает на упоминания.

Минимальный клиент без внешних зависимостей (stdlib: socket, ssl, json, threading).
Токен берётся из переменной DISCORD_BOT_TOKEN или файла
%LOCALAPPDATA%\\BeamHub\\discord_bot_token.txt (не хранится в репозитории).

Запуск:  python tools\\discord_bot.py
Команды в чате (по упоминанию бота или с !beamhub):
  @BeamHub            — ссылка на скачивание и краткое описание
  @BeamHub !ping      — pong
  @BeamHub !help      — список команд
"""
from __future__ import annotations

import base64
import json
import os
import random
import ssl
import struct
import sys
import threading
import time
import urllib.request
from pathlib import Path

GATEWAY = "gateway.discord.gg"
API = "https://discord.com/api/v10"
INTENTS = (1 << 0) | (1 << 9)  # GUILDS | GUILD_MESSAGES (без привилегированных)
UA = "DiscordBot (https://github.com/Owiom/beamhub, 1.0)"

HELP_TEXT = (
    "**BeamHub** — бесплатный каталог модов BeamNG.drive.\n"
    "• Скачать: https://github.com/Owiom/beamhub/releases/latest\n"
    "• Исходники: https://github.com/Owiom/beamhub\n"
    "• Сайт: https://owiom.github.io/beamhub/\n"
    "Команды: `@BeamHub` — ссылки, `@BeamHub !ping` — проверка, `@BeamHub !help` — помощь."
)
SHORT = (
    "Моды BeamNG.drive без торрентов: 2 500+ модов, сборки, автоустановка из «Загрузок».\n"
    "Скачать: https://github.com/Owiom/beamhub/releases/latest"
)


def log(message: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {message}"
    print(line, flush=True)
    try:
        log_file = Path(os.environ.get("LOCALAPPDATA", ".")) / "BeamHub" / "discord_bot.log"
        with open(log_file, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def load_token() -> str:
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    if token:
        return token
    path = Path(os.environ.get("LOCALAPPDATA", ".")) / "BeamHub" / "discord_bot_token.txt"
    if path.exists():
        return path.read_text(encoding="ascii").strip()
    raise SystemExit("Нет токена: задай DISCORD_BOT_TOKEN или положи файл discord_bot_token.txt")


class WebSocket:
    def __init__(self, host: str, path: str = "/?v=10&encoding=json", timeout: float = 90.0):
        context = ssl.create_default_context()
        raw = socket_create(host, 443, timeout)
        self.sock = context.wrap_socket(raw, server_hostname=host)
        key = base64.b64encode(os.urandom(16)).decode()
        request = (
            f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(request.encode())
        self.buffer = b""
        while b"\r\n\r\n" not in self.buffer:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("handshake closed")
            self.buffer += chunk
        header, self.buffer = self.buffer.split(b"\r\n\r\n", 1)
        if b" 101 " not in header.split(b"\r\n")[0]:
            raise ConnectionError("handshake failed: " + header[:200].decode("latin1", "replace"))
        self.send_lock = threading.Lock()

    def _read(self, count: int) -> bytes:
        while len(self.buffer) < count:
            chunk = self.sock.recv(max(4096, count - len(self.buffer)))
            if not chunk:
                raise ConnectionError("socket closed")
            self.buffer += chunk
        data, self.buffer = self.buffer[:count], self.buffer[count:]
        return data

    def send_frame(self, opcode: int, payload: bytes) -> None:
        mask = os.urandom(4)
        header = bytearray([0x80 | opcode])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", length)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", length)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        with self.send_lock:
            self.sock.sendall(bytes(header) + mask + masked)

    def send_json(self, obj: dict) -> None:
        self.send_frame(0x1, json.dumps(obj).encode("utf-8"))

    def recv_json(self, timeout: float | None = None):
        if timeout is not None:
            self.sock.settimeout(timeout)
        fragments = b""
        while True:
            first, second = self._read(2)
            fin, opcode = bool(first & 0x80), first & 0x0F
            length = second & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read(8))[0]
            masked = bool(second & 0x80)
            mask = self._read(4) if masked else None
            payload = self._read(length)
            if mask:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x9:  # ping
                self.send_frame(0xA, payload)
                continue
            if opcode == 0xA:
                continue
            if opcode == 0x8:
                raise ConnectionError("close frame: " + payload[:120].decode("utf-8", "replace"))
            fragments += payload
            if fin:
                return json.loads(fragments.decode("utf-8"))

    def close(self) -> None:
        try:
            self.send_frame(0x8, b"")
        except Exception:  # noqa: BLE001
            pass
        try:
            self.sock.close()
        except Exception:  # noqa: BLE001
            pass


def socket_create(host: str, port: int, timeout: float):
    import socket

    return socket.create_connection((host, port), timeout=timeout)


def api_post(path: str, token: str, body: dict) -> None:
    request = urllib.request.Request(
        API + path, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Authorization": f"Bot {token}", "Content-Type": "application/json",
                 "User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=20) as resp:
            resp.read()
    except Exception as exc:  # noqa: BLE001
        log(f"send error: {exc}")


def handle_message(token: str, bot_id: str, message: dict) -> None:
    author = message.get("author") or {}
    if author.get("bot") or author.get("id") == bot_id:
        return
    content = message.get("content") or ""
    mentioned = any((m or {}).get("id") == bot_id for m in message.get("mentions") or [])
    if mentioned or content.strip().lower().startswith("!beamhub"):
        command = content.lower()
        if "!ping" in command:
            reply = "🏓 pong — BeamHub на связи"
        elif "!help" in command:
            reply = HELP_TEXT
        else:
            reply = SHORT
    elif content.strip().lower() == "!beamhub":
        reply = SHORT
    else:
        return
    channel_id = message.get("channel", {}).get("id") or message.get("channel_id")
    if channel_id:
        api_post(f"/channels/{channel_id}/messages", token,
                 {"content": reply, "allowed_mentions": {"parse": []}})
        log(f"replied in channel {channel_id}")


def run_forever(token: str) -> None:
    backoff = 3
    while True:
        ws = None
        try:
            ws = WebSocket(GATEWAY)
            hello = ws.recv_json(timeout=30)
            if hello.get("op") != 10:
                raise ConnectionError("no HELLO")
            interval = (hello["d"].get("heartbeat_interval") or 41250) / 1000.0
            state: dict = {"seq": None, "stop": threading.Event(), "ws": ws}

            def heartbeat() -> None:
                while not state["stop"].wait(interval):
                    try:
                        state["ws"].send_json({"op": 1, "d": state["seq"]})
                    except Exception:  # noqa: BLE001
                        return

            threading.Thread(target=heartbeat, daemon=True).start()
            ws.send_json({
                "op": 2,
                "d": {"token": token, "intents": INTENTS,
                      "properties": {"os": "Windows", "browser": "BeamHub", "device": "BeamHub"},
                      "presence": {"since": 0, "activities": [
                          {"name": "моды BeamNG.drive", "type": 0,
                           "details": "BeamHub", "state": "2 500+ модов · github.com/Owiom/beamhub"}],
                          "status": "online", "afk": False}},
            })
            bot_id = ""
            log("connecting to Gateway")
            while True:
                event = ws.recv_json()
                if event.get("s") is not None:
                    state["seq"] = event["s"]
                op, kind, data = event.get("op"), event.get("t"), event.get("d")
                if op == 1:
                    ws.send_json({"op": 1, "d": state["seq"]})
                elif op == 7:
                    raise ConnectionError("reconnect requested")
                elif op == 9:
                    raise ConnectionError("invalid session")
                elif kind == "READY":
                    bot_id = (data.get("user") or {}).get("id") or ""
                    backoff = 3
                    log(f"READY bot={data.get('user', {}).get('username')} id={bot_id} "
                        f"guilds={len(data.get('guilds') or [])}")
                elif kind == "RESUMED":
                    log("RESUMED")
                elif kind == "MESSAGE_CREATE":
                    handle_message(token, bot_id, data or {})
        except Exception as exc:  # noqa: BLE001
            log(f"connection: {type(exc).__name__}: {exc}; retry in {backoff}s")
            try:
                if ws:
                    ws.close()
            except Exception:  # noqa: BLE001
                pass
            time.sleep(backoff)
            backoff = min(backoff * 2, 60)


def main() -> None:
    token = load_token()
    log("BeamHub bot starting")
    run_forever(token)


if __name__ == "__main__":
    sys.exit(main())
