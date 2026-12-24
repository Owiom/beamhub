"""Дооформление Discord-сервера BeamHub: значок, описание, темы каналов, роли, приветственный экран, закреплённые embed-сообщения.

Запуск: python tools\\discord_decorate.py
Токен берётся из %LOCALAPPDATA%\\BeamHub\\discord_bot_token.txt.
Скрипт идемпотентный: сообщения-embed'ы проверяются по заголовку, поля обновляются PATCH'ем.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = Path(os.environ.get("LOCALAPPDATA", ".")) / "BeamHub" / "discord_bot_token.txt"
GUILD = "1585716866632908851"
API = "https://discord.com/api/v10"
UA = "DiscordBot (https://github.com/Owiom/beamhub, 1.0)"
RAW = "https://raw.githubusercontent.com/Owiom/beamhub/main/docs/promo/"
ACCENT = 0xFF7A1A

TOKEN = TOKEN_FILE.read_text(encoding="ascii").strip()


def req(method: str, path: str, body: dict | None = None, ok_errors: bool = False):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"Bot {TOKEN}", "Content-Type": "application/json", "User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        if ok_errors:
            print(f"  [{method} {path}] {exc.code}: {detail}")
            return None
        print(f"  ERROR [{method} {path}] {exc.code}: {detail}")
        return None


def data_uri(name: str, mime: str = "image/png") -> str:
    payload = (ROOT / "docs" / "promo" / name).read_bytes()
    return f"data:{mime};base64," + base64.b64encode(payload).decode("ascii")


def channel_ids() -> dict[str, dict]:
    channels = req("GET", f"/guilds/{GUILD}/channels") or []
    return {c["name"]: c for c in channels}


def decorate_guild() -> None:
    print("— значок и описание сервера")
    patch = {
        "icon": data_uri("beamhub-discord-icon.png"),
        "description": "BeamHub — бесплатный каталог и лаунчер модов BeamNG.drive. 2 500+ модов, готовые сборки, автоустановка из «Загрузок». Windows 10/11.",
    }
    ch = channel_ids()
    if "правила" in ch:
        patch["rules_channel_id"] = ch["правила"]["id"]
    if "объявления" in ch:
        patch["system_channel_id"] = ch["объявления"]["id"]
        patch["public_updates_channel_id"] = ch["объявления"]["id"]
    patch.update({"verification_level": 1, "explicit_content_filter": 2,
                  "default_message_notifications": 0})
    if req("PATCH", f"/guilds/{GUILD}", patch) is not None:
        print("  значок/описание/системные каналы обновлены")

    print("— баннер и splash (нужны бусты)")
    result = req("PATCH", f"/guilds/{GUILD}", {"banner": data_uri("beamhub-discord-banner.png")},
                 ok_errors=True)
    if result:
        print("  баннер установлен")
    else:
        print("  Discord отклонил баннер без бустов — используем его в embed-сообщении")


TOPICS = {
    "правила": "📖 Правила сообщества BeamHub и полезные ссылки. Скачать: github.com/Owiom/beamhub/releases",
    "объявления": "📢 Релизы BeamHub и обновления каталога модов.",
    "ссылки": "🔗 Скачать BeamHub, исходники, сайт и Discord-приглашение.",
    "общий": "💬 Свободное общение участников сообщества BeamHub.",
    "скриншоты": "📸 Скриншоты из BeamNG.drive и BeamHub — покажи свой гараж.",
    "сборки": "🏁 Сборки модов: дрифт, оффроуд, JDM, драг. Делись своими.",
    "помощь": "🆘 Помощь с запуском, установкой модов и настройкой BeamHub.",
    "баги": "🐞 Баг-репорты: версия BeamHub, что делал, что произошло. Можно и в GitHub Issues.",
    "идеи": "💡 Предложения по улучшению BeamHub.",
    "моды-и-обновления": "📦 Новости каталога: новые моды и обновления версий.",
    "поиск-модов": "🔎 Не можешь найти мод? Напиши здесь — сообщество поможет.",
    "переводы": "🌍 Помощь с переводом интерфейса и описаний модов.",
}


def decorate_channels() -> None:
    print("— темы каналов и порядок категорий")
    channels = req("GET", f"/guilds/{GUILD}/channels") or []
    order = {"📌 Информация": 0, "💬 Сообщество": 1, "🛠 Поддержка": 2, "📦 Моды": 3,
             "Текстовые каналы": 10, "Голосовые каналы": 11}
    for c in channels:
        if c.get("name") in order and c.get("type") == 4:
            req("PATCH", f"/channels/{c['id']}", {"position": order[c["name"]]})
        if c.get("type") == 0 and c.get("name") in TOPICS:
            req("PATCH", f"/channels/{c['id']}", {"topic": TOPICS[c["name"]]})
    print("  готово")


def decorate_roles() -> None:
    print("— роли")
    roles = req("GET", f"/guilds/{GUILD}/roles") or []
    by_name = {r["name"]: r for r in roles}
    view = 1 << 10
    send = 1 << 11
    embed = 1 << 14
    attach = 1 << 15
    history = 1 << 16
    react = 1 << 6
    manage_messages = 1 << 13
    moderate = 1 << 40
    if "Модератор" in by_name:
        req("PATCH", f"/guilds/{GUILD}/roles/{by_name['Модератор']['id']}", {
            "hoist": True, "permissions": str(view | send | embed | attach | history | react
                                            | manage_messages | moderate | (1 << 19) | (1 << 20)),
        })
    for name, color in (("Автор сборок", 0x2563EB), ("Участник", 0x6B7280)):
        if name in by_name:
            req("PATCH", f"/guilds/{GUILD}/roles/{by_name[name]['id']}", {
                "color": color, "hoist": False,
                "permissions": str(view | send | embed | attach | history | react)})
    everyone = by_name.get("@everyone")
    if everyone:
        danger = (1 << 3) | (1 << 4) | (1 << 5) | (1 << 17) | (1 << 28) | (1 << 30) | (1 << 31)
        perms = int(everyone.get("permissions") or 0) & ~danger
        req("PATCH", f"/guilds/{GUILD}/roles/{everyone['id']}", {"permissions": str(perms)})
    print("  роли настроены")


def welcome_screen(channels: dict[str, dict]) -> None:
    print("— приветственный экран")
    picks = [("правила", "Правила и ссылки"), ("ссылки", "Скачать BeamHub"),
             ("общий", "Общение"), ("скриншоты", "Скриншоты")]
    entries = [{"channel_id": channels[name]["id"], "description": desc,
                "emoji_name": "👋"} for name, desc in picks if name in channels]
    result = req("PATCH", f"/guilds/{GUILD}/welcome-screen", {
        "enabled": True,
        "description": "BeamHub — моды BeamNG.drive без торрентов. Загляни в правила и скачай приложение!",
        "welcome_channels": entries}, ok_errors=True)
    if result:
        print("  приветственный экран включён")


def embed_message(channel_id: str, title: str, payload: dict) -> None:
    messages = req("GET", f"/channels/{channel_id}/messages?limit=50") or []
    for message in messages:
        for embed in message.get("embeds") or []:
            if (embed.get("title") or "") == title:
                updated = req("PATCH", f"/channels/{channel_id}/messages/{message['id']}",
                              {"embeds": payload.get("embeds"), "allowed_mentions": {"parse": []}})
                if updated:
                    print("  обновлено:", title)
                return
    posted = req("POST", f"/channels/{channel_id}/messages", payload)
    if posted:
        print("  отправлено:", title, posted["id"])
        pinned = req("PUT", f"/channels/{channel_id}/pins/{posted['id']}", ok_errors=True)
        if pinned is not None:
            print("    закреплено")


def decorate_messages(channels: dict[str, dict]) -> None:
    print("— закреплённые embed-сообщения")
    icon = RAW + "beamhub-discord-icon.png"
    banner = RAW + "beamhub-discord-banner.png"
    rules = channels.get("правила")
    if rules:
        embed_message(rules["id"], "BeamHub — моды BeamNG.drive без торрентов", {
            "allowed_mentions": {"parse": []},
            "embeds": [{
                "title": "BeamHub — моды BeamNG.drive без торрентов",
                "description": "Бесплатный лаунчер-каталог модов: **2 500+ модов**, готовые сборки, "
                               "автоустановка скачанных архивов, избранное, обновления и рейтинг модов.",
                "color": ACCENT,
                "thumbnail": {"url": icon},
                "fields": [
                    {"name": "📥 Скачать", "value": "[GitHub Releases](https://github.com/Owiom/beamhub/releases/latest)", "inline": False},
                    {"name": "💻 Исходники", "value": "[github.com/Owiom/beamhub](https://github.com/Owiom/beamhub)", "inline": False},
                    {"name": "🌐 Сайт", "value": "[owiom.github.io/beamhub](https://owiom.github.io/beamhub/)", "inline": False},
                    {"name": "🧭 Куда писать", "value": "Баг — в #баги, идеи — в #идеи, вопросы — в #помощь, скриншоты — в #скриншоты", "inline": False},
                ],
                "image": {"url": banner},
                "footer": {"text": "BeamHub 1.0.11 · Windows 10/11 · бесплатно"},
            }],
        })
    links = channels.get("ссылки")
    if links:
        embed_message(links["id"], "BeamHub • все ссылки", {
            "allowed_mentions": {"parse": []},
            "embeds": [{
                "title": "BeamHub • все ссылки",
                "color": ACCENT,
                "description": "**Скачать:** https://github.com/Owiom/beamhub/releases/latest\n"
                               "**Исходники:** https://github.com/Owiom/beamhub\n"
                               "**Лендинг:** https://owiom.github.io/beamhub/\n"
                               "**Discord:** https://discord.gg/5VCrrXv9pj",
                "image": {"url": banner},
                "footer": {"text": "Портативный Windows-лаунчер · без установки и Python"},
            }],
        })
    ann = channels.get("объявления")
    if ann:
        embed_message(ann["id"], "BeamHub 1.0.11 — подкатегории и рейтинг модов", {
            "allowed_mentions": {"parse": []},
            "embeds": [{
                "title": "BeamHub 1.0.11 — подкатегории и рейтинг модов",
                "color": ACCENT,
                "description": "**Что нового:**\n"
                               "• Подкатегории: Машины → Седаны, Внедорожники и пикапы, Спорткары, Дрифт и JDM, Классика, Грузовики, Хэтчбеки\n"
                               "• Карты → Город, Трассы и кольца, Оффроуд, Парки и трюки\n"
                               "• Рейтинг модов: средняя оценка ★ на карточке и оценка 1–5★ в карточке мода\n"
                               "• Обложки грузятся за секунды (кеш + wsrv.nl)\n"
                               "• Карточки на всю ширину, «Избранное» в меню, новая иконка",
                "image": {"url": RAW + "beamhub-discord-banner.png"},
                "fields": [{"name": "Скачать", "value": "[GitHub Releases](https://github.com/Owiom/beamhub/releases/latest)", "inline": False}],
                "footer": {"text": "Обновление уже на GitHub · скачай и играй"},
            }],
        })


def main() -> None:
    print("BeamHub Discord decoration")
    channels = channel_ids()
    decorate_guild()
    decorate_channels()
    decorate_roles()
    welcome_screen(channels)
    decorate_messages(channels)
    print("ГОТОВО")


if __name__ == "__main__":
    sys.exit(main())
