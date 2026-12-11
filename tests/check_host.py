"""Check all Entur languages against a real DashHub source checkout.

Usage: python tests/check_host.py PATH_TO_DASHHUB
Run separately from test_plugin.py, whose fallback host is deliberately minimal.
"""
import asyncio
from collections import Counter
import importlib.util
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(source / "server"))
from dashhub import i18n
from dashhub.api import Plugin

spec = importlib.util.spec_from_file_location("entur_host_check", ROOT / "plugin.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert issubclass(module.Entur, Plugin)
plugin = module.Entur(SimpleNamespace(), ROOT)
english = json.loads((ROOT / "locales/en.json").read_text("utf-8"))


def check_text_fields(original, translated, strings, code):
    for key in i18n.TEXT_KEYS:
        if key in original:
            assert translated[key] == strings.get(original[key], original[key]), (code, key, original[key])
    for before, after in zip(original.get("fields", []), translated.get("fields", []), strict=True):
        check_text_fields(before, after, strings, code)


async def check():
    await plugin.start()
    for code in i18n.LANGUAGES:
        path = ROOT / "locales" / f"{code}.json"
        assert path.exists(), f"Missing Entur language: {code}"
        strings = json.loads(path.read_text("utf-8"))
        assert strings.keys() == english.keys(), code
        i18n.set_language(code)
        for key, value in strings.items():
            assert value.strip(), (code, key)
            assert Counter(re.findall(r"\{(\w+)\}", value)) == Counter(re.findall(r"\{(\w+)\}", english[key])), (code, key)
            assert plugin.t(key) == value, (code, key)
        assert i18n.strings([ROOT])["entur.next_options"] == strings["entur.next_options"]
        for widget in plugin.widgets:
            check_text_fields(widget, i18n.translate_widget(widget, ROOT / "locales"), strings, code)
        action = plugin.journey_entry._dh
        check_text_fields(action, i18n.translate_field(action, ROOT / "locales"), strings, code)
        title = plugin.t("entur.route_name", **{"from": "Universitetet, Kristiansand", "to": "Universitetet, Grimstad"})
        assert "Universitetet, Kristiansand" in title and "Universitetet, Grimstad" in title
        response = await plugin.departures_route(SimpleNamespace(query={"stop": "invalid"}))
        assert response.status == 400
        assert json.loads(response.text)["error"] == strings["entur.choose_stop_error"], code
        print(f"{code}: {len(strings)} keys, editor/action labels, saved-journey title and API error OK")
    i18n.set_language("en")
    print(f"PASS: Entur supports all {len(i18n.LANGUAGES)} languages offered by this DashHub checkout")


asyncio.run(check())
