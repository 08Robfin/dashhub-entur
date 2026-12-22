"""Norwegian departures and saved journeys for DashHub. No API key required."""

import asyncio
import gzip
import json
import math
import re
import time
import unicodedata
import webbrowser
from collections import OrderedDict
from datetime import datetime
from functools import cached_property
from urllib.parse import urlencode

import aiohttp
from aiohttp import web
from dashhub.api import Plugin, action, field

CLIENT = {"ET-Client-Name": "08robfin-dashhub-entur"}
GRAPHQL = "https://api.entur.io/journey-planner/v3/graphql"
STOP = re.compile(r"NSR:StopPlace:\d+\Z")
DEPARTURE_LIMIT = 20


def stop_field(key, label):
    return field(key, label, kind="remote", url="/p/entur/stops?q={query}",
                 debounce=300, min_chars=2, help="entur.stop_help")


def journey_fields(origin="from", destination="to"):
    return [
        field("title", "entur.journey_name"),
        stop_field(origin, "entur.from"),
        stop_field(destination, "entur.to"),
        field("bus_only", "entur.bus_only", kind="bool", default=False),
        field("show_departure", "entur.show_departure", kind="bool", default=False),
    ]

DEPARTURES = """
query Departures($stop: String!, $limit: Int!, $filters: [EstimatedCallFilterInput!]) {
  stopPlace(id: $stop) {
    id name
    estimatedCalls(timeRange: 86400, numberOfDepartures: $limit, filters: $filters,
      includeCancelledTrips: true) {
      aimedDepartureTime expectedDepartureTime realtime cancellation
      destinationDisplay { frontText }
      quay { publicCode }
      serviceJourney { id journeyPattern { line { id publicCode name transportMode } } }
    }
  }
}
"""
JOURNEYS = """
query Journeys($from: Location!, $to: Location!, $modes: Modes) {
  trip(from: $from, to: $to, searchWindow: 1440, numTripPatterns: 20, modes: $modes) {
    fromPlace { name }
    toPlace { name }
    routingErrors { code description }
    tripPatterns {
      expectedStartTime expectedEndTime duration
      legs {
        mode aimedStartTime expectedStartTime expectedEndTime realtime
        fromPlace { name quay { publicCode } }
        toPlace { name }
        line { id publicCode name transportMode }
        serviceJourney { id }
      }
    }
  }
}
"""


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def validate_stop(value, translate=str):
    if not isinstance(value, str) or not STOP.fullmatch(value):
        raise ValueError(translate("entur.choose_stop_error"))
    return value


def journey_url(origin, destination, departure=None, bus_only=False):
    params = {"startId": origin, "stopId": destination, "timepickerMode": "departAfter"}
    if departure:
        params["date"] = int(departure * 1000)
    if bus_only:
        params["transportModes"] = "bus,flybuss"
    return "https://entur.no/travel-result?" + urlencode(params)


def normalize_departures(data, translate=str):
    stop = data.get("stopPlace")
    if not stop:
        raise ValueError(translate("entur.stop_unavailable"))
    items = []
    for call in stop.get("estimatedCalls") or []:
        service = call.get("serviceJourney") or {}
        line = (service.get("journeyPattern") or {}).get("line") or {}
        expected = call.get("expectedDepartureTime") or call.get("aimedDepartureTime")
        if not expected:
            continue
        items.append({
            "departure": timestamp(expected),
            "aimed": timestamp(call.get("aimedDepartureTime") or expected),
            "realtime": bool(call.get("realtime")), "cancelled": bool(call.get("cancellation")),
            "line": line.get("publicCode") or line.get("name") or "?", "lineId": line.get("id", ""),
            "mode": line.get("transportMode", "bus"),
            "destination": (call.get("destinationDisplay") or {}).get("frontText") or line.get("name", ""),
            "platform": (call.get("quay") or {}).get("publicCode", ""),
            "serviceJourney": service.get("id", ""),
        })
    items.sort(key=lambda item: item["departure"])
    return {"stop": stop["id"], "name": stop["name"], "items": items,
            "url": "https://entur.no/nearby-stop-place-detail?" + urlencode({"id": stop["id"]}),
            "limited": len(items) >= DEPARTURE_LIMIT, "updated": time.time()}


def normalize_journeys(data, origin, destination, bus_only=False, translate=str):
    trip = data.get("trip") or {}
    patterns = trip.get("tripPatterns") or []
    if not patterns and trip.get("routingErrors"):
        raise ValueError(translate("entur.route_unavailable"))
    items = []
    for pattern in patterns:
        legs = []
        for leg in pattern.get("legs") or []:
            line = leg.get("line") or {}
            legs.append({
                "mode": leg.get("mode"), "line": line.get("publicCode") or line.get("name"),
                "lineName": line.get("name", ""),
                "from": (leg.get("fromPlace") or {}).get("name", ""),
                "to": (leg.get("toPlace") or {}).get("name", ""),
                "platform": ((leg.get("fromPlace") or {}).get("quay") or {}).get("publicCode", ""),
                "departure": timestamp(leg["expectedStartTime"]),
                "arrival": timestamp(leg["expectedEndTime"]), "realtime": bool(leg.get("realtime")),
            })
        start = timestamp(pattern["expectedStartTime"])
        transit = [leg for leg in legs if leg["line"]]
        items.append({"departure": start, "arrival": timestamp(pattern["expectedEndTime"]),
                      "duration": pattern["duration"], "transfers": max(0, len(transit) - 1),
                      "legs": legs, "realtime": any(leg["realtime"] for leg in transit),
                      "url": journey_url(origin, destination, start, bus_only)})
    items.sort(key=lambda item: (item["departure"], item["arrival"]))
    return {"items": items, "updated": time.time(), "url": journey_url(origin, destination, bus_only=bus_only),
            "from_name": (trip.get("fromPlace") or {}).get("name", ""),
            "to_name": (trip.get("toPlace") or {}).get("name", "")}


class Entur(Plugin):
    id = "entur"
    name = "entur.name"
    description = "entur.description"
    icon = "map-pin"
    interval = None
    private_storage = True
    widgets = [
        dict(type="entur.departures", label="entur.departures", icon="clock", w=8, h=6, may=["entur.open"], fields=[
            field("title", "entur.board_title"),
            stop_field("stop", "entur.stop"),
            field("lines", "entur.lines", kind="remote", multi=True, url="/p/entur/lines?stop={stop}", help="entur.lines_help"),
        ]),
        dict(type="entur.journey", label="entur.journey", icon="branch", w=8, h=6, may=["entur.open"], fields=journey_fields()),
        dict(type="entur.journeys", label="entur.journeys", icon="list", w=8, h=6, may=["entur.open"], fields=[
            field("title", "entur.list_title", help="entur.journeys_help"),
            field("journeys", "entur.journeys", kind="actions", help="entur.journeys_help"),
        ]),
    ]

    async def start(self):
        self.cache = OrderedDict()
        self.request_locks = {}
        # Reading, decompressing and indexing the catalogues never blocks the server loop.
        await asyncio.to_thread(self.load_catalogues)

    def load_catalogues(self):
        self.stop_search_index
        self.line_catalogue
        self.stop_index

    @cached_property
    def line_catalogue(self):
        return json.loads(gzip.decompress((self.folder / "line-catalog.json.gz").read_bytes()))

    @cached_property
    def stop_index(self):
        return {ident: (name, lat, lon) for normal, ident, name, lat, lon, duplicate in self.stop_search_index}

    @cached_property
    def stop_catalogue(self):
        return json.loads(gzip.decompress((self.folder / "stop-catalog.json.gz").read_bytes()))

    @cached_property
    def stop_localities(self):
        return json.loads(gzip.decompress((self.folder / "stop-localities.json.gz").read_bytes()))

    @staticmethod
    def fold(value):
        return "".join(char for char in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(char)).replace("ø", "o").replace("æ", "ae")

    @cached_property
    def stop_search_index(self):
        rows = [(ident, f"{name}, {self.stop_localities[ident]}" if ident in self.stop_localities else name, lat, lon)
                for ident, name, lat, lon in self.stop_catalogue]
        counts = {}
        for ident, name, lat, lon in rows:
            counts[name] = counts.get(name, 0) + 1
        return [(self.fold(name).replace(",", ""), ident, name, lat, lon, counts[name] > 1)
                for ident, name, lat, lon in rows]

    async def cached(self, key, ttl, fetch):
        def fresh():
            hit = self.cache.get(key)
            if hit and time.monotonic() - hit[0] < ttl:
                self.cache.move_to_end(key)
                return hit
            return None
        hit = fresh()
        if hit:
            return hit[1]
        lock, users = self.request_locks.get(key, (asyncio.Lock(), 0))
        self.request_locks[key] = (lock, users + 1)
        try:
            async with lock:
                hit = fresh()
                if hit:
                    return hit[1]
                value = await fetch()
                self.cache[key] = (time.monotonic(), value)
                self.cache.move_to_end(key)
                while len(self.cache) > 128:
                    self.cache.popitem(last=False)
                return value
        finally:
            _, users = self.request_locks[key]
            if users == 1:
                del self.request_locks[key]
            else:
                self.request_locks[key] = (lock, users - 1)

    async def graphql(self, query, variables):
        async with self.http.post(GRAPHQL, headers=CLIENT, json={"query": query, "variables": variables}) as response:
            response.raise_for_status()
            result = await response.json()
        if result.get("errors") or not result.get("data"):
            raise RuntimeError(self.t("entur.api_error"))
        return result["data"]

    async def departures(self, stop, lines=()):
        stop = validate_stop(stop, self.t)
        lines = tuple(sorted(set(filter(None, lines))))
        async def fetch():
            variables = {"stop": stop, "limit": DEPARTURE_LIMIT}
            if lines:
                variables["filters"] = [{"select": [{"lines": list(lines)}]}]
            return normalize_departures(await self.graphql(DEPARTURES, variables), self.t)
        return await self.cached(("departures", stop, lines), 30, fetch)

    async def journeys(self, origin, destination, bus_only=False):
        origin, destination = validate_stop(origin, self.t), validate_stop(destination, self.t)
        if origin == destination:
            raise ValueError(self.t("entur.different_stops"))
        async def fetch():
            modes = {"transportModes": [{"transportMode": "bus"}]} if bus_only else None
            data = await self.graphql(JOURNEYS, {"from": {"place": origin}, "to": {"place": destination}, "modes": modes})
            return normalize_journeys(data, origin, destination, bus_only, self.t)
        return await self.cached(("journeys", origin, destination, bus_only), 30, fetch)

    async def search(self, query):
        query = self.fold(query.strip()[:120]).replace(",", "")
        if len(query) < 2:
            return []
        matches = [(0 if normal == query else 1 if normal.startswith(query) else 2, normal, ident, name, lat, lon, duplicate)
                   for normal, ident, name, lat, lon, duplicate in self.stop_search_index if query in normal]
        return [{"value": ident, "label": name,
                 "hint": f"{lat:.4f}, {lon:.4f}" if duplicate else ""}
                for _, _, ident, name, lat, lon, duplicate in sorted(matches)[:40]]

    @action("open", "entur.open_entur", hidden=True, fields=[
        field("stop", "entur.stop"), field("origin", "entur.from"), field("destination", "entur.to"),
        field("departure", "entur.departure", kind="number"), field("bus_only", "entur.bus_only", kind="bool"),
    ])
    async def open_on_pc(self, stop="", origin="", destination="", departure=None, bus_only=False):
        if stop:
            url = "https://entur.no/nearby-stop-place-detail?" + urlencode({"id": validate_stop(stop, self.t)})
        else:
            try:
                stamp = None if departure in (None, "") else float(departure)
            except (ValueError, TypeError):
                raise ValueError(self.t("entur.invalid_departure")) from None
            if stamp is not None and (not math.isfinite(stamp) or not 0 <= stamp <= 4102444800):
                raise ValueError(self.t("entur.invalid_departure"))
            url = journey_url(validate_stop(origin, self.t), validate_stop(destination, self.t), stamp, bool(bus_only))
        if not await asyncio.to_thread(webbrowser.open, url):
            raise RuntimeError(self.t("entur.open_failed"))

    @action("journey", "entur.journey_entry", icon="branch", fields=journey_fields("origin", "destination"))
    async def journey_entry(self, title="", origin="", destination="", bus_only=False,
                            origin_label="", destination_label="", show_departure=False):
        await self.open_on_pc(origin=origin, destination=destination, bus_only=bus_only)

    def routes(self):
        return [("GET", "stops", self.stop_route), ("GET", "lines", self.lines_route),
                ("GET", "departures", self.departures_route), ("GET", "journeys", self.journeys_route)]

    async def respond(self, operation):
        try:
            data = await operation()
            return web.json_response(data, headers={"Cache-Control": "no-store"})
        except ValueError as error:
            return web.json_response({"error": str(error)}, status=400)
        except (aiohttp.ClientError, asyncio.TimeoutError, RuntimeError, KeyError, TypeError):
            return web.json_response({"error": self.t("entur.api_error")}, status=502)

    async def stop_route(self, req):
        async def get():
            if "ids" in req.query:
                ids = dict.fromkeys(req.query["ids"].split(",")[:128])
                return [{"value": ident, "label": self.stop_index[ident][0]} for ident in ids if ident in self.stop_index]
            return await self.search(req.query.get("q", ""))
        return await self.respond(get)

    async def lines_route(self, req):
        async def get():
            stop = req.query.get("stop", "")
            if not stop:
                return []
            rows = [{"value": ident, "label": f"{code} · {name}".strip(" ·"), "group": ident.split(":")[0]}
                    for ident, code, name, mode, stops in self.line_catalogue if not stop or stop in stops]
            return sorted(rows, key=lambda row: (row["group"], self.fold(row["label"])))
        return await self.respond(get)

    async def departures_route(self, req):
        lines = req.query.get("lines", "").split(",")
        return await self.respond(lambda: self.departures(req.query.get("stop", ""), lines))

    async def journeys_route(self, req):
        return await self.respond(lambda: self.journeys(req.query.get("from", ""), req.query.get("to", ""),
                                                      req.query.get("bus_only") == "true"))
