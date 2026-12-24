"""Создаёт структуру Discord-сервера BeamHub: роли, категории, каналы, приветствие.

Использование:
    set DISCORD_BOT_TOKEN=...        (Windows: $env:DISCORD_BOT_TOKEN="...")
    python tools\\setup_discord.py --guild 123456789012345678 --invite

Нужны права бота: Manage Channels, Manage Roles, Manage Server (для приглашения
достаточно Create Invite). Скрипт идемпотентный.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://discord.com/api/v10"

ROLES = [
    ("Модератор", 0xD97706),
    ("Автор сборок", 0x2563EB),
    ("Участник", 0x6B7280),
]

WELCOME = (
    "**BeamHub — каталог модов BeamNG.drive без торрентов**\n\n"
    "• 2 500+ модов с modsgaming.ru, beamngland.com и beamngmods.net\n"
    "• скачал архив — приложение само подхватит его из «Загрузок» и поставит\n"
    "• готовые сборки: дрифт, оффроуд, JDM, драг, карты\n"
    "• Windows 10/11, портативно, бесплатно\n\n"
    "Скачать: https://github.com/Owiom/beamhub/releases/latest\n"
    "Исходники и баги: https://github.com/Owiom/beamhub\n\n"
    "Правила: уважаем друг друга, без спама и рекламы, баги — в #баги, идеи — в #идеи. Приятной игры!"
)

STRUCTURE = {
    "📌 Информация": [
        ("правила", "Правила сообщества BeamHub", WELCOME),
        ("объявления", "Релизы и обновления BeamHub", ""),
        ("ссылки", "GitHub · скачать · лендинг", WELCOME),
    ],
    "💬 Сообщество": [
        ("общий", "Свободное общение", ""),
        ("скриншоты", "Скриншоты из игры и приложения", ""),
        ("сборки", "Делись своими сборками модов", ""),
    ],
    "🛠 Поддержка": [
        ("помощь", "Проблемы с запуском и установкой", ""),
        ("баги", "Багрепорты (можно и в GitHub Issues)", ""),
        ("идеи", "Предложения по улучшению", ""),
    ],
    "📦 Моды": [
        ("моды-и-обновления", "Новости каталога и обновления модов", ""),
        ("поиск-модов", "Ищу мод для…", ""),
        ("переводы", "Помощь с переводом интерфейса и описаний", ""),
    ],
}


def request(method: str, path: str, token: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"Bot {token}",
        "Content-Type": "application/json",
        "User-Agent": "BeamHubSetup/1.0 (+https://github.com/Owiom/beamhub)",
    })
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        raise SystemExit(f"Discord API {method} {path} → {exc.code}: {detail}")


def main() -> None:
    argp = argparse.ArgumentParser()
    argp.add_argument("--guild", required=True, help="ID сервера Discord")
    argp.add_argument("--invite", action="store_true", help="создать приглашение и напечатать ссылку")
    args = argp.parse_args()
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Нет DISCORD_BOT_TOKEN в переменных окружения.")
    guild = args.guild.strip()

    roles = {r["name"]: r["id"] for r in request("GET", f"/guilds/{guild}/roles", token)}
    for name, color in ROLES:
        if name not in roles:
            created = request("POST", f"/guilds/{guild}/roles", token, {
                "name": name, "color": color, "mentionable": False, "hoist": False})
            roles[name] = created["id"]
            print("роль:", name)

    channels = request("GET", f"/guilds/{guild}/channels", token)
    existing_cats = {c["name"]: c["id"] for c in channels if c.get("type") == 4}
    existing_ch = {c["name"]: c for c in channels if c.get("type") == 0}

    for cat_name, items in STRUCTURE.items():
        cat_id = existing_cats.get(cat_name)
        if not cat_id:
            cat = request("POST", f"/guilds/{guild}/channels", token, {
                "name": cat_name, "type": 4})
            cat_id = cat["id"]
            print("категория:", cat_name)
        for name, topic, welcome in items:
            if name in existing_ch:
                continue
            channel = request("POST", f"/guilds/{guild}/channels", token, {
                "name": name, "type": 0, "parent_id": cat_id, "topic": topic})
            print("канал: #" + name)
            if welcome:
                request("POST", f"/channels/{channel['id']}/messages", token, {"content": welcome})

    if args.invite:
        target = existing_ch.get("правила") or existing_ch.get("ссылки")
        if target:
            inv = request("POST", f"/channels/{target['id']}/invites", token,
                          {"max_age": 0, "max_uses": 0, "unique": False})
            print("\nПриглашение:", "https://discord.gg/" + inv["code"])
        else:
            print("Канал для приглашения не найден — запусти скрипт ещё раз.")
    print("Готово. Добавь ссылку-приглашение в README и docs/index.html.")


if __name__ == "__main__":
    sys.exit(main())
