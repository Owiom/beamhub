"""Подкатегории каталога: машины → седаны, внедорожники и т.д."""
from __future__ import annotations

import re

CAR_RULES = (
    ("suv", "Внедорожники и пикапы",
     r"\bsuv\b|off[- ]?road|\b4x4\b|\bjeep\b|land ?cruiser|prado|defender|hilux|tacoma|pickup|"
     r"пикап|внедорожник|джип|gladiator|wrangler|bronco|f-?150|f-?250|ranger|tundra|"
     r"patrol|niva|нива|уаз|uaz|tahoe|suburban|durango|explorer|pajero|lc[0-9]|lexus gx|lx[0-9]"),
    ("truck", "Грузовики и автобусы",
     r"truck|lorry|semi[- ]?truck|bus\b|автобус|грузовик|scania|volvo fh|daf|man tg|kamaz|камаз|"
     r"trailer|тягач|дальнобой|freightliner|kenworth|peterbilt|iveco"),
    ("sedan", "Седаны",
     r"sedan|седан|camry|accord|e[- ]?class|s[- ]?class|a6|a4|a8|bmw 3|bmw 5|bmw 7|"
     r"m5|m3|passat|mondeo|civic|corolla|octavia|superb|jetta|поло|rapid|vesta|granta|"
     r"camry|sonata|elantra|optima|k5|508|malibu|lacetti|приора|приора|лада веста"),
    ("hatch", "Хэтчбеки и компакт",
     r"\bhatch(back)?\b|хэтч|\bgolf\b|\bpolo\b|\bfocus\b|\bfiesta\b|\bclio\b|\b208\b|\b307\b|\ba3\b|\ba1\b|\bi20\b|\bi30\b|\bswift\b|\byaris\b|\bfit\b|\bjazz\b|"
     r"rio|solaris|spark|matiz|picanto|micra|note"),
    ("sport", "Спорткары",
     r"supercar|hypercar|ferrari|lamborghini|mclaren|porsche|bugatti|pagani|koenigsegg|"
     r"nsx|corvette|mustang|camaro|viper|supra|gt[- ]?r|911|488|huracan|aventador|svj|"
     r"gtr|r35|gt86|brz|rx[- ]?8|laferrari|sesto|chiron|veyron|f40|f50|countach"),
    ("drift", "Дрифт и JDM",
     r"drift|дрифт|jdm|silvia|s1[345]|s14|s13|skyline|ae86|240sx|350z|370z|chaser|jzx|"
     r"e36|e46|e30|miata|mx[- ]?5|integra|mr2|celica|r34|r32|evolution|evo\b|impreza|sti\b"),
    ("classic", "Классика",
     r"\bclassic\b|\bretro\b|\bvintage\b|\bsoviet\b|ссср|\bvaz\b|ваз|лада|жигули|niva|нива|"
     r"muscle|veteran|restomod"),
    ("other", "Другие машины", r""),
)

MAP_RULES = (
    ("city", "Город", r"city|urban|город|street|downtown|town"),
    ("track", "Трассы и кольца", r"track|circuit|raceway|ring\b|кольц|трасс|autobahn|highway|шоссе"),
    ("offroad", "Оффроуд", r"off[- ]?road|mountain|forest|ice\b|snow|гряз|болот|дерев|forest|desert|пустын|rally"),
    ("arena", "Парки и трюки", r"arena|park|stunt|playground|dirt|jump|трамплин|полигон|дрифт"),
    ("other", "Другие карты", r""),
)

TOOL_RULES = (
    ("trailers", "Прицепы", r"trailer|прицеп|semi[- ]?trailer|platform|flatbed"),
    ("parts", "Тюнинг и запчасти", r"wheel|диск|engine|motor|part|kit|pack|комплект|тюнинг|tuning|"
                                    r"body|bumper|spoiler|light|фар|салон|interior|rim"),
    ("ui", "Интерфейс", r"\bui\b|hud|interface|интерфейс|меню|speedometer|dashboard"),
    ("other", "Прочие инструменты", r""),
)

GROUPS = {
    "cars": CAR_RULES,
    "maps": MAP_RULES,
    "tools": TOOL_RULES,
}

LABELS: dict[str, list[tuple[str, str]]] = {
    "cars": CAR_RULES,
    "maps": MAP_RULES,
    "tools": TOOL_RULES,
}


def assign(category: str, title: str, description: str = "") -> str:
    """Вернуть ключ подкатегории вида «cars:suv» (или пустую строку)."""
    category = category or "other"
    rules = GROUPS.get(category)
    if not rules:
        return "other:all"
    # сначала название: в описаниях встречается много лишних слов
    for source in (title or "", description or ""):
        blob = source.lower()
        if not blob.strip():
            continue
        for key, _label, pattern in rules:
            if key == "other" or not pattern:
                continue
            if re.search(pattern, blob):
                return f"{category}:{key}"
    return f"{category}:other"


def label_of(key: str) -> str:
    if not key:
        return ""
    category, _, sub = key.partition(":")
    for item_key, item_label, _pattern in GROUPS.get(category, ()):
        if item_key == sub:
            return item_label
    if key == "other:all":
        return "Другие"
    return key


def options(category: str, counts: dict[str, int] | None = None) -> list[dict]:
    """Список подкатегорий категории с количеством."""
    if category not in GROUPS:
        return []
    counts = counts or {}
    result = []
    for key, label, _pattern in GROUPS[category]:
        full = f"{category}:{key}"
        result.append({"key": full, "label": label, "count": int(counts.get(full, 0))})
    return result
