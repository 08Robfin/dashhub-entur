"""Generate compressed stop and line snapshots from Entur's public data."""
import gzip
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://api.entur.io/journey-planner/v3/graphql"
queries = ["{stopPlaces {id name latitude longitude}}",
           "{lines {id publicCode name transportMode quays {stopPlace {id}}}}"]
# Separate queries keep each response below Entur's field-count limit.
data = {}
for query in queries:
    request = urllib.request.Request(URL, data=json.dumps({"query": query}).encode(), headers={
        "Content-Type": "application/json", "ET-Client-Name": "08robfin-dashhub-entur",
    })
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    data.update(result["data"])
rows = sorted([row["id"], row["name"], row["latitude"], row["longitude"]]
              for row in data["stopPlaces"]
              if re.fullmatch(r"NSR:StopPlace:\d+", row["id"]) and row["name"]
              and row["latitude"] is not None and row["longitude"] is not None)
lines = sorted([line["id"], line.get("publicCode") or "", line.get("name") or "", line.get("transportMode") or "",
                sorted({quay["stopPlace"]["id"] for quay in line.get("quays") or [] if quay.get("stopPlace")})]
               for line in data["lines"])
if len(rows) < 10000 or len(lines) < 1000:
    raise RuntimeError("Unexpectedly small catalogue; existing snapshot left unchanged")
payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
(ROOT / "stop-catalog.json.gz").write_bytes(gzip.compress(payload, mtime=0))
payload = json.dumps(lines, ensure_ascii=False, separators=(",", ":")).encode()
(ROOT / "line-catalog.json.gz").write_bytes(gzip.compress(payload, mtime=0))
(ROOT / "stop-catalog-source.json").write_text(json.dumps({
    "source": URL, "queries": queries, "licence": "NLOD", "generated_at": datetime.now(timezone.utc).isoformat(), "stops": len(rows), "lines": len(lines),
}, indent=2) + "\n", encoding="utf-8")
print(f"Generated {len(rows):,} stops and {len(lines):,} lines")
