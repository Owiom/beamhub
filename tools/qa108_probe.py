"""QA 1.0.8 probe: temp DB, real Tk mainloop, no network for images.

    python tools/qa108_probe.py startup <port> <tag>
    python tools/qa108_probe.py favorites <port> <tag>
    python tools/qa108_probe.py screens <port> <tag>
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SCENARIO = sys.argv[1] if len(sys.argv) > 1 else "startup"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 9270
TAG = sys.argv[3] if len(sys.argv) > 3 else f"{SCENARIO}-{PORT}"

TMP = Path(os.environ.get("TEMP") or ".") / "qa108" / TAG
if TMP.exists():
    shutil.rmtree(TMP, ignore_errors=True)
TMP.mkdir(parents=True, exist_ok=True)
(TMP / "data").mkdir()
(TMP / "mods").mkdir()
(TMP / "downloads").mkdir()
shutil.copy2(ROOT / "seed" / "beamhub.db", TMP / "beamhub.db")

os.environ["BEAMHUB_DATA"] = str(TMP / "data")
os.environ["BEAMHUB_DB"] = str(TMP / "beamhub.db")
settings = {
    "mods_dir": str(TMP / "mods"),
    "downloads_dir": str(TMP / "downloads"),
    "auto_install": False,
    "install_existing": False,
    "language": "ru",
    "game_path": str(TMP / "nope"),
    "auto_check_updates": False,
}
(TMP / "data" / "settings.json").write_text(json.dumps(settings, ensure_ascii=False), encoding="utf-8")

import tkinter as tk  # noqa: E402

import app as hubapp  # noqa: E402
from core import db, i18n, tkui  # noqa: E402

RESULT: dict = {"scenario": SCENARIO, "port": PORT, "tag": TAG, "checks": {}, "errors": [],
                 "notes": []}


def rec(key, value):
    RESULT["checks"][key] = value


def shot(app, name):
    try:
        from PIL import ImageGrab

        x = app.root.winfo_rootx()
        y = app.root.winfo_rooty()
        w = app.root.winfo_width()
        h = app.root.winfo_height()
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        out = ROOT / "docs" / "qa" / f"qa108-{TAG}-{name}.png"
        img.save(out)
        return str(out)
    except Exception as exc:  # noqa: BLE001
        RESULT["notes"].append(f"shot {name}: {exc}")
        return ""


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


def all_texts(app):
    out = []
    for w in walk(app.root):
        try:
            if isinstance(w, tk.Label):
                out.append(str(w.cget("text")))
        except Exception:  # noqa: BLE001
            pass
    return out


def roundbutton_texts(widget):
    out = []
    for w in walk(widget):
        if hasattr(w, "_text") and hasattr(w, "_command"):
            out.append(w._text)
    return out


def find_roundbutton(widget, text):
    for w in walk(widget):
        if hasattr(w, "_text") and hasattr(w, "_command") and w._text == text:
            return w
    return None


def nav_state(app):
    return {
        "view": app.view,
        "active": [k for k, p in app.nav_parts.items()
                   if p["canvas"].cget("bg") != ""][:0],
        "title": app.title_label.cget("text"),
        "count": app.count_label.cget("text"),
        "filter_fav": bool(app.filter_fav.get()),
        "fav_on_screen": any("Избранное" == t for t in all_texts(app)),
    }


def start_backend():
    hubapp.bootstrap()
    server = hubapp.Server(("127.0.0.1", PORT), hubapp.Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, name="qa-http", daemon=True).start()
    return server


server = start_backend()
url = f"http://127.0.0.1:{PORT}"

# no network in the UI probe
tkui.Api.image = lambda self, url: (_ for _ in ()).throw(RuntimeError("offline probe"))
tkui.App.check_updates = lambda self, silent=True: None

root = tk.Tk()
EXCEPTIONS = []


def report(exc, val, tb):
    EXCEPTIONS.append({
        "time": round(time.time(), 2),
        "type": getattr(exc, "__name__", str(exc)),
        "message": str(val)[:500],
        "tb": "".join(traceback.format_exception(exc, val, tb))[-1500:],
    })


root.report_callback_exception = report
app = tkui.App(root, url)

STEPS = []


def later(delay, fn):
    root.after(delay, fn)


def finish():
    RESULT["errors"] = EXCEPTIONS
    try:
        RESULT["final"] = nav_state(app)
    except Exception as exc:  # noqa: BLE001
        RESULT["notes"].append(f"final: {exc}")
    out = TMP / "result.json"
    out.write_text(json.dumps(RESULT, ensure_ascii=False, indent=1), encoding="utf-8")
    print("RESULT", out)
    try:
        server.shutdown()
    except Exception:  # noqa: BLE001
        pass
    try:
        root.destroy()
    except Exception:  # noqa: BLE001
        pass


def get_cards(app):
    frame = app._cards_frame
    if frame is None:
        return []
    out = []
    for child in frame.winfo_children():
        if isinstance(child, tk.Canvas):
            out.append({"width": child.winfo_width(), "reqwidth": child.winfo_reqwidth(),
                        "x": child.winfo_x(), "y": child.winfo_y()})
    return out


def measure_cards(app, key):
    cards = get_cards(app)
    rec(key, {
        "canvas_w": app.canvas.winfo_width(),
        "root_w": app.root.winfo_width(),
        "columns": getattr(app, "_columns", None),
        "cards": len(cards),
        "card_w_first": cards[0]["width"] if cards else None,
        "card_reqw_first": cards[0]["reqwidth"] if cards else None,
        "frame_reqwidth": app._cards_frame.winfo_reqwidth() if app._cards_frame else None,
        "frame_width": app._cards_frame.winfo_width() if app._cards_frame else None,
        "right_edge": (max(c["x"] + c["width"] for c in cards) if cards else None),
        "title_wraplength": None,
    })


if SCENARIO == "startup":
    def step0():
        rec("before_meta", {
            "cats": len(app.cat_frame.winfo_children()),
            "badges": {k: p["badge"] for k, p in app.nav_parts.items()},
            "source_values": list(app.source_combo.cget("values")),
            "tools_packed": bool(app.tools_row.winfo_manager()),
            "chips_packed": bool(app.chips_row.winfo_manager()),
            "nav_keys": list(app.nav_parts),
            "has_fav_button": hasattr(app, "fav_button"),
            "has_foot_label": hasattr(app, "foot_label"),
            "title": app.title_label.cget("text"),
            "cards": len(get_cards(app)),
            "canvas_w": app.canvas.winfo_width(),
            "root_w": app.root.winfo_width(),
            "columns": getattr(app, "_columns", None),
            "i18n": i18n.current(),
            "window_title": app.root.title(),
        })
        later(600, step1)

    def step1():
        measure_cards(app, "cards_initial")
        later(2500, step2)

    def step2():
        rec("after_meta", {
            "exceptions": len(EXCEPTIONS),
            "exception_first": (EXCEPTIONS[0]["type"] + ": " + EXCEPTIONS[0]["message"])[:300] if EXCEPTIONS else None,
            "cats": len(app.cat_frame.winfo_children()),
            "badges": {k: p["badge"] for k, p in app.nav_parts.items()},
            "source_values": list(app.source_combo.cget("values")),
            "tools_packed": bool(app.tools_row.winfo_manager()),
            "chips_packed": bool(app.chips_row.winfo_manager()),
            "i18n": i18n.current(),
            "state_count_mods": app.api.get("/api/state").get("counts", {}),
            "sources_n": len(app.api.get("/api/state").get("sources", [])),
            "categories_n": len(app.api.get("/api/state").get("categories", [])),
            "has_foot_label": hasattr(app, "foot_label"),
        })
        measure_cards(app, "cards_after_meta")
        later(300, step3)

    def step3():
        rec("title_wraplengths", sorted(set(str(w.cget("wraplength")) for w in walk(app._cards_frame)
                                              if isinstance(w, tk.Label))))
        # resize to a width still using the same number of columns
        app.root.state("normal")
        app.root.geometry("1400x900")
        later(900, step4)

    def step4():
        measure_cards(app, "cards_after_1400")
        later(100, step5)

    def step5():
        # shrink much further, likely same column count
        app.root.geometry("1150x800")
        later(900, step6)

    def step6():
        measure_cards(app, "cards_after_1150")
        later(100, step7)

    def step7():
        app.root.geometry("1500x900")
        later(900, step8)

    def step8():
        measure_cards(app, "cards_after_1500")
        # switch favorites via same call the sidebar use
        app.switch("favorites")
        later(700, step9)

    def step9():
        st = nav_state(app)
        rec("favorites_empty_view", {
            **st,
            "tools_packed": bool(app.tools_row.winfo_manager()),
            "labels": [t for t in all_texts(app) if t][:80],
            "button_texts": roundbutton_texts(app.canvas)[:20],
            "active_nav_drawn": app._nav_background("favorites"),
            "nav_bg_catalog": app._nav_background("catalog"),
            "count_label": app.count_label.cget("text"),
            "total": app.total,
            "items": len(app.items),
        })
        shot(app, "favorites-empty")
        # press "Сбросить фильтры" if present
        btn = find_roundbutton(app.canvas, "Сбросить фильтры")
        rec("reset_btn_found", bool(btn))
        if btn is not None and btn._command:
            btn._command()
        later(900, step10)

    def step10():
        st = nav_state(app)
        rec("after_reset_from_favorites", {
            **st,
            "total": app.total,
            "items": len(app.items),
            "first_item": (app.items[0].get("title") if app.items else None),
            "active_nav_bg_favorites": app._nav_background("favorites"),
            "active_nav_bg_catalog": app._nav_background("catalog"),
            "exceptions": len(EXCEPTIONS),
        })
        shot(app, "favorites-after-reset")
        later(200, step11)

    def step11():
        # switch to EN and check translations of new nav item and header
        app.switch("favorites")
        later(400, step12)

    def step12():
        before = {"title": app.title_label.cget("text"), "view": app.view}
        app.set_language("en")
        later(600, step13)

    def step13():
        texts = all_texts(app)
        rec("en_favorites", {
            "title": app.title_label.cget("text"),
            "nav_texts": [i18n.tr(t) for t in app._nav_titles.values()],
            "has_russian_favorites_label": "Избранное" in texts,
            "has_favorites_word": any("avorites" in t for t in texts),
            "lang_button": app.lang_button.cget("text") if hasattr(app.lang_button, "cget") else None,
            "exceptions": len(EXCEPTIONS),
        })
        shot(app, "en-favorites")
        later(200, finish)

    later(300, step0)

elif SCENARIO == "resize":
    def r0():
        app.root.state("normal")
        app.root.geometry("1500x900")
        later(1000, r1)

    def r1():
        measure_cards(app, "at_1500")
        app.root.geometry("1350x900")
        later(1000, r2)

    def r2():
        measure_cards(app, "at_1350_same_columns")
        shot(app, "resize-1350-clipped")
        later(100, r3)

    def r3():
        app.root.geometry("1400x900")
        later(900, r4)

    def r4():
        measure_cards(app, "at_1400_same_columns")
        later(100, r5)

    def r5():
        # switch to another column bucket and back to force re-render
        app.root.geometry("1180x800")
        later(900, r6)

    def r6():
        measure_cards(app, "at_1180_cols2")
        app.root.geometry("1500x900")
        later(900, r7)

    def r7():
        measure_cards(app, "back_to_1500")
        later(100, finish)

    later(400, r0)

elif SCENARIO == "favorites":
    STATE = {}

    def f0():
        data = app.api.get("/api/mods", limit=3)
        STATE["ids"] = [m["id"] for m in data["items"]]
        STATE["titles"] = [m.get("title") for m in data["items"]]
        rec("seed_ids", STATE["ids"])
        for mid in STATE["ids"]:
            rec("fav_" + mid[:8], app.api.post("/api/favorite", {"id": mid}))
        later(200, f1)

    def nav_paint():
        out = {}
        for key in ("catalog", "favorites", "collections"):
            c = app.nav_parts[key]["canvas"]
            fills = []
            for i in c.find_all():
                try:
                    if c.type(i) == "rectangle":
                        fills.append(c.itemcget(i, "fill"))
                except Exception:  # noqa: BLE001
                    pass
            out[key] = fills
        return out

    def f1():
        app.switch("favorites")
        later(800, f2)

    def f2():
        rec("favorites_with_3", {
            **nav_state(app), "total": app.total, "items": len(app.items),
            "item_ids": [m["id"] for m in app.items[:5]],
            "nav_fills": nav_paint(),
            "active_bg": app._nav_background("favorites"),
            "catalog_bg": app._nav_background("catalog"),
            "tools_packed": bool(app.tools_row.winfo_manager()),
            "chips_packed": bool(app.chips_row.winfo_manager()),
        })
        shot(app, "favorites-three")
        stars = [w for w in walk(app._cards_frame) if getattr(w, "_text", None) in ("★", "☆")]
        rec("star_buttons", len(stars))
        if stars:
            STATE["star"] = stars[0]
            stars[0]._command()
        later(1500, f3)

    def f3():
        rec("after_unfavorite_in_favorites", {
            **nav_state(app), "total": app.total, "items": len(app.items),
            "first_item": app.items[0].get("title") if app.items else None,
            "nav_fills": nav_paint(),
            "active_bg_fav": app._nav_background("favorites"),
            "active_bg_catalog": app._nav_background("catalog"),
            "exceptions": len(EXCEPTIONS),
        })
        shot(app, "after-unfavorite")
        # favorites left: go back and check hub highlight reset through sidebar clicks
        app.switch("favorites")
        later(700, f4)

    def f4():
        rec("favorites_with_2", {
            **nav_state(app), "total": app.total, "items": len(app.items),
            "nav_fills": nav_paint(),
        })
        app.switch("collections")
        later(700, f5)

    def f5():
        rec("on_collections_from_favorites", {
            "view": app.view, "title": app.title_label.cget("text"),
            "filter_fav": bool(app.filter_fav.get()),
            "nav_fills": nav_paint(),
        })
        app.switch("catalog")
        later(700, f6)

    def f6():
        rec("catalog_after_favorites", {
            "view": app.view, "title": app.title_label.cget("text"),
            "filter_fav": bool(app.filter_fav.get()),
            "total": app.total, "items": len(app.items),
            "fav_count_in_db": app.api.get("/api/mods", fav=1, limit=1).get("total"),
            "nav_fills": nav_paint(),
            "exceptions": len(EXCEPTIONS),
        })
        later(200, finish)

    later(400, f0)

else:
    later(300, finish)

root.mainloop()
print("DONE")
