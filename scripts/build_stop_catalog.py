"""Generate a compressed snapshot of Entur's public stop catalogue, never by hand."""
import gzip
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://api.entur.io/journey-planner/v3/graphql"
query = "{stopPlaces {id name latitude longitude}}"
request = urllib.request.Request(URL, data=json.dumps({"query": query}).encode(), headers={
    "Content-Type": "application/json", "ET-Client-Name": "08robfin-dashhub-entur",
})
with urllib.request.urlopen(request, timeout=60) as response:
    result = json.load(response)
if result.get("errors"):
    raise RuntimeError(result["errors"])
rows = sorted([row["id"], row["name"], row["latitude"], row["longitude"]]
              for row in result["data"]["stopPlaces"]
              if re.fullmatch(r"NSR:StopPlace:\d+", row["id"]) and row["name"]
              and row["latitude"] is not None and row["longitude"] is not None)
if len(rows) < 10000:
    raise RuntimeError("Unexpectedly small catalogue; existing snapshot left unchanged")
payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode()
(ROOT / "stop-catalog.json.gz").write_bytes(gzip.compress(payload, mtime=0))
(ROOT / "stop-catalog-source.json").write_text(json.dumps({
    "source": URL, "query": query, "licence": "NLOD", "generated_at": datetime.now(timezone.utc).isoformat(), "stops": len(rows),
}, indent=2) + "\n", encoding="utf-8")
print(f"Generated {len(rows):,} stops")
