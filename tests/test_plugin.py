import asyncio
import importlib.util
import json
import sys
import time
import unittest
from unittest.mock import AsyncMock, patch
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
        def t(self, key, **values):
            strings = json.loads((self.folder / "locales/en.json").read_text(encoding="utf-8"))
            return strings.get(key, key).format(**values)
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

    async def test_journey_search_uses_one_cached_24_hour_request(self):
        origin = "NSR:StopPlace:24310"
        destination = "NSR:StopPlace:21924"
        request = SimpleNamespace(query={"from": origin, "to": destination, "bus_only": "true"})
        with patch.object(self.plugin, "graphql", AsyncMock(return_value={"trip": {}})) as graphql:
            for _ in range(2):
                response = await self.plugin.journeys_route(request)
                self.assertEqual(response.status, 200)
            graphql.assert_awaited_once()
            query, variables = graphql.await_args.args
            self.assertIn("searchWindow: 1440, numTripPatterns: 20", query)
            self.assertEqual(variables["modes"], {"transportModes": [{"transportMode": "bus"}]})

    async def test_catalogue_search_is_local_and_matches_accents(self):
        # The host has no HTTP client, so this also guards against external search requests.
        matches = await self.plugin.search("Moseidmoen skole")
        self.assertEqual(matches[0]["label"], "Moseidmoen skole")
        self.assertLessEqual(len(await self.plugin.search("Oslo")), 40)
        self.assertEqual(self.plugin.fold("Ørsta Ås Ærø"), "orsta as aero")
        self.assertEqual(await self.plugin.search("a"), [])

    async def test_duplicate_names_include_municipalities_without_network_calls(self):
        matches = await self.plugin.search("Universitetet")
        labels = {option["label"] for option in matches}
        self.assertIn("Universitetet, Kristiansand", labels)
        self.assertIn("Universitetet, Grimstad", labels)
        self.assertIn("Universitetet, Narvik", labels)
        self.assertIn("Universitetet, Bodø", labels)
        exact = await self.plugin.search("Universitetet Kristiansand")
        self.assertEqual(exact[0]["label"], "Universitetet, Kristiansand")
        self.assertFalse(exact[0]["hint"])
        resolved = await self.plugin.stop_route(SimpleNamespace(query={"ids": exact[0]["value"]}))
        self.assertEqual(json.loads(resolved.text)[0]["label"], exact[0]["label"])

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
                if field["key"] in {"stop", "from", "to"}:
                    self.assertEqual(field["url"], "/p/entur/stops?q={query}")
                    self.assertEqual(field["min_chars"], 2)
                    self.assertEqual(field["debounce"], 300)
        saved = self.plugin.widgets[2]["fields"]
        self.assertEqual(saved[1]["kind"], "actions")
        self.assertEqual(saved[1]["help"], "entur.journeys_help")

    async def test_slow_request_does_not_block_other_cache_entries(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def slow():
            started.set()
            await release.wait()
            return "slow"
        async def fast():
            return "fast"
        await self.plugin.cached("cached", 30, fast)
        task = asyncio.create_task(self.plugin.cached("slow", 30, slow))
        await started.wait()
        try:
            self.assertEqual(await asyncio.wait_for(self.plugin.cached("cached", 30, fast), .1), "fast")
            self.assertEqual(await asyncio.wait_for(self.plugin.cached("new", 30, fast), .1), "fast")
        finally:
            release.set()
            await task
        self.assertEqual(self.plugin.request_locks, {})

    async def test_cancelled_cache_waiter_releases_its_reference(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def fetch():
            started.set()
            await release.wait()
            return 42
        first = asyncio.create_task(self.plugin.cached("same", 30, fetch))
        await started.wait()
        second = asyncio.create_task(self.plugin.cached("same", 30, fetch))
        await asyncio.sleep(0)
        second.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await second
        release.set()
        self.assertEqual(await first, 42)
        self.assertEqual(self.plugin.request_locks, {})

    async def test_catalogues_are_warmed_in_worker_thread(self):
        import threading
        plugin = module.Entur(SimpleNamespace(), ROOT)
        threads = []
        original = plugin.load_catalogues
        def load():
            threads.append(threading.get_ident())
            original()
        with patch.object(plugin, "load_catalogues", load):
            await plugin.start()
        self.assertNotEqual(threads[0], threading.get_ident())
        self.assertIn("stop_search_index", plugin.__dict__)
        self.assertIn("line_catalogue", plugin.__dict__)

    async def test_native_dropdowns_use_local_line_catalogue(self):
        response = await self.plugin.stop_route(SimpleNamespace(query={"q": "Moseidmoen skole"}))
        options = json.loads(response.text)
        self.assertTrue(any(row["label"] == "Moseidmoen skole" for row in options))
        self.assertLessEqual(len(options), 40)
        stop = options[0]["value"]
        preserved = await self.plugin.stop_route(SimpleNamespace(query={"ids": stop}))
        self.assertEqual(json.loads(preserved.text)[0]["value"], stop)
        lines = await self.plugin.lines_route(SimpleNamespace(query={"stop": stop}))
        self.assertIn("AKT:Line:30", [row["value"] for row in json.loads(lines.text)])
        empty = await self.plugin.lines_route(SimpleNamespace(query={}))
        self.assertEqual(json.loads(empty.text), [])

    async def test_stop_endpoint_never_sends_whole_catalogue(self):
        for query in ({}, {"q": ""}, {"q": " "}, {"q": "a"}):
            response = await self.plugin.stop_route(SimpleNamespace(query=query))
            self.assertEqual(json.loads(response.text), [])
        for phrase in ("Oslo", "Ås", "as", "schoolnotfoundxyz", "st"):
            response = await self.plugin.stop_route(SimpleNamespace(query={"q": phrase}))
            self.assertLessEqual(len(json.loads(response.text)), 40)

    async def test_saved_journey_action_accepts_native_label_metadata(self):
        with patch.object(module.webbrowser, "open", return_value=True) as browser:
            await self.plugin.journey_entry(origin="NSR:StopPlace:22354", destination="NSR:StopPlace:24252",
                                            origin_label="Vennesla sentrum", destination_label="Kristiansand")
            self.assertIn("startId=NSR%3AStopPlace%3A22354", browser.call_args.args[0])

    async def test_departure_requests_limit_selected_lines_and_share_cache(self):
        stop = "NSR:StopPlace:1"
        first, second = "AKT:Line:30", "AKT:Line:31"
        data = {"stopPlace": {"id": stop, "name": "Stop", "estimatedCalls": []}}
        self.assertIn("timeRange: 86400", module.DEPARTURES)
        with patch.object(self.plugin, "graphql", AsyncMock(return_value=data)) as graphql:
            response = await self.plugin.departures_route(SimpleNamespace(
                query={"stop": stop, "lines": f"{second},{first},{second}"}))
            self.assertEqual(response.status, 200)
            graphql.assert_awaited_once_with(module.DEPARTURES, {
                "stop": stop, "limit": 20, "filters": [{"select": [{"lines": [first, second]}]}],
            })
            await self.plugin.departures(stop, [first, second])
            self.assertEqual(graphql.await_count, 1)
            await self.plugin.departures(stop)
            self.assertEqual(graphql.await_count, 2)
            graphql.assert_awaited_with(module.DEPARTURES, {"stop": stop, "limit": 20})

    def test_frontend_uses_normal_editor_saving_and_all_translations(self):
        import re
        source = "\n".join((ROOT / name).read_text(encoding="utf-8") for name in ("plugin.py", "widget.js", "routes.js"))
        self.assertNotIn("/api/admin/deck", source)
        self.assertNotIn("deck.value", source)
        keys = set(re.findall(r'[\"\'](entur\.[a-z_]+)[\"\']', source)) - {"entur.open"}
        locale = json.loads((ROOT / "locales/en.json").read_text(encoding="utf-8"))
        self.assertEqual(keys, set(locale))

    def test_translations_cover_app_languages_and_preserve_placeholders(self):
        import re
        english = json.loads((ROOT / "locales/en.json").read_text(encoding="utf-8"))
        offered = {"en", "fr", "de", "es", "it", "pt", "nl", "pl", "ru", "uk", "tr", "ja", "zh", "ko", "id", "nb"}
        self.assertTrue(offered <= {path.stem for path in (ROOT / "locales").glob("*.json")})
        for path in (ROOT / "locales").glob("*.json"):
            strings = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(set(strings), set(english), path.name)
            for key, value in strings.items():
                self.assertIn(key, english, (path.name, key))
                self.assertTrue(value.strip(), (path.name, key))
                self.assertEqual(set(re.findall(r"\{(\w+)\}", value)),
                                 set(re.findall(r"\{(\w+)\}", english[key])), (path.name, key))

    def test_backend_validation_messages_use_the_selected_translator(self):
        translate = lambda key: "translated: " + key
        for operation, key in ((lambda: module.validate_stop("bad", translate), "entur.choose_stop_error"),
                               (lambda: module.normalize_departures({}, translate), "entur.stop_unavailable"),
                               (lambda: module.normalize_journeys({"trip": {"routingErrors": [{}]}}, "a", "b", translate=translate), "entur.route_unavailable")):
            with self.assertRaises(ValueError) as error:
                operation()
            self.assertEqual(str(error.exception), translate(key))


if __name__ == "__main__":
    unittest.main()
