import asyncio
import importlib.util
import json
import sys
import time
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
# These logic tests use a small host API double; the release was also tested in DashHub.
try:
    import dashhub.api
except ImportError:
    from types import ModuleType
    package = ModuleType("dashhub")
    api = ModuleType("dashhub.api")
    class Plugin:
        def __init__(self, host, folder):
            self.host, self.folder = host, folder
    def field(key, label, kind="text", **kwargs):
        return {"key": key, "label": label, "kind": kind, **kwargs}
    def action(*args, **kwargs):
        return lambda function: function
    api.Plugin, api.field, api.action = Plugin, field, action
    sys.modules["dashhub"], sys.modules["dashhub.api"] = package, api
spec = importlib.util.spec_from_file_location("entur_plugin", ROOT / "plugin.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TransitTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.plugin = module.Entur(SimpleNamespace(), ROOT)
        await self.plugin.start()

    def test_rejects_arbitrary_urls_and_graphql_injection(self):
        for value in ["https://example.com", 'NSR:StopPlace:1") { token }', "", None]:
            with self.assertRaises(ValueError):
                module.validate_stop(value)

    async def test_cache_coalesces_requests_and_retries_failures(self):
        calls = 0
        async def fetch():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0.01)
            return {"ok": True}
        results = await asyncio.gather(*(self.plugin.cached("key", 30, fetch) for _ in range(8)))
        self.assertEqual(calls, 1)
        self.assertTrue(all(result["ok"] for result in results))
        async def failure():
            raise RuntimeError("offline")
        with self.assertRaises(RuntimeError):
            await self.plugin.cached("bad", 30, failure)
        self.assertNotIn("bad", self.plugin.cache)
        self.plugin.cache["key"] = (time.monotonic() - 31, {})
        await self.plugin.cached("key", 30, fetch)
        self.assertEqual(calls, 2)

    async def test_cache_bounded(self):
        async def fetch():
            return {}
        for i in range(140):
            await self.plugin.cached(i, 30, fetch)
        self.assertEqual(len(self.plugin.cache), 128)

    def test_departures_sorted_and_cancelled_preserved(self):
        def call(hour, cancelled=False, live=False):
            return {"expectedDepartureTime": f"2026-12-11T{hour}:00:00+01:00", "realtime": live,
                    "cancellation": cancelled, "serviceJourney": {"journeyPattern": {"line": {
                        "id": "AKT:Line:30", "publicCode": "30"}}}}
        result = module.normalize_departures({"stopPlace": {"id": "NSR:StopPlace:1", "name": "Stop",
            "estimatedCalls": [call("16"), call("14", True), call("15", live=True)]}})
        self.assertTrue(result["items"][0]["cancelled"])
        self.assertTrue(result["items"][1]["realtime"])
        self.assertEqual(len(result["items"]), 3)
        self.assertEqual(result["items"][0]["lineId"], "AKT:Line:30")

    def test_journeys_sorted_include_transfers_and_walks(self):
        def leg(mode, line=None):
            return {"mode": mode, "line": {"publicCode": line} if line else None,
                    "expectedStartTime": "2026-12-11T14:00:00+01:00", "expectedEndTime": "2026-12-11T14:10:00+01:00"}
        def pattern(hour):
            return {"expectedStartTime": f"2026-12-11T{hour}:00:00+01:00", "expectedEndTime": f"2026-12-11T{hour}:30:00+01:00",
                    "duration": 1800, "legs": [leg("foot"), leg("bus", "30"), leg("bus", "31")]}
        result = module.normalize_journeys({"trip": {"tripPatterns": [pattern("16"), pattern("14")]}},
                                           "NSR:StopPlace:1", "NSR:StopPlace:2", True)
        self.assertLess(result["items"][0]["departure"], result["items"][1]["departure"])
        self.assertEqual(result["items"][0]["transfers"], 1)
        self.assertEqual(len(result["items"][0]["legs"]), 3)
        self.assertIn("startId=NSR%3AStopPlace%3A1", result["items"][0]["url"])
        self.assertIn("transportModes=bus%2Cflybuss", result["items"][0]["url"])

    async def test_bad_stop_returns_400_without_upstream_request(self):
        response = await self.plugin.departures_route(SimpleNamespace(query={"stop": "invalid"}))
        self.assertEqual(response.status, 400)
        self.assertIn("error", json.loads(response.text))

    async def test_catalogue_search_is_local_and_matches_accents(self):
        # The host has no HTTP client, so this also guards against external search requests.
        matches = await self.plugin.search("Moseidmoen skole")
        self.assertEqual(matches[0]["label"], "Moseidmoen skole")
        self.assertLessEqual(len(await self.plugin.search("Oslo")), 40)
        self.assertEqual(self.plugin.fold("Ørsta Ås Ærø"), "orsta as aero")
        self.assertEqual(await self.plugin.search("a"), [])

    async def test_open_runs_browser_on_host_with_constructed_entur_url(self):
        with patch.object(module.webbrowser, "open", return_value=True) as browser:
            await self.plugin.open_on_pc(origin="NSR:StopPlace:1", destination="NSR:StopPlace:2", departure=1800000000)
            url = browser.call_args.args[0]
            self.assertTrue(url.startswith("https://entur.no/travel-result?"))
            self.assertIn("date=1800000000000", url)
            self.assertIn("startId=NSR%3AStopPlace%3A1", url)
        with patch.object(module.webbrowser, "open") as browser:
            for invalid in ("https://example.com", 'NSR:StopPlace:1&url=https://example.com'):
                with self.assertRaises(ValueError):
                    await self.plugin.open_on_pc(stop=invalid)
            with self.assertRaises(ValueError):
                await self.plugin.open_on_pc(origin="NSR:StopPlace:1", destination="NSR:StopPlace:2", departure=float("nan"))
            browser.assert_not_called()

    def test_widget_fields_and_locales(self):
        locale = json.loads((ROOT / "locales/en.json").read_text(encoding="utf-8"))
        for widget in self.plugin.widgets:
            self.assertEqual(widget["may"], ["entur.open"])
            keys = [field["key"] for field in widget["fields"]]
            self.assertEqual(len(keys), len(set(keys)))
            for field in widget["fields"]:
                self.assertIn(field["label"], locale)
        saved = self.plugin.widgets[2]["fields"]
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["help"], "entur.setup_help")


if __name__ == "__main__":
    unittest.main()
