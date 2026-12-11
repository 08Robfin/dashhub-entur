"""Add locality labels from Entur's official NeTEx export, only at build time."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil
import tempfile
import urllib.request
from xml.etree import ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://storage.googleapis.com/marduk-production/tiamat/Current_latest.zip"
NS = {"n": "http://www.netex.org.uk/netex"}


def extract(archive):
    places, stops = {}, {}
    with zipfile.ZipFile(archive) as zipped:
        for member in zipped.namelist():
            if not member.endswith(".xml"):
                continue
            with zipped.open(member) as stream:
                record = None
                for event, element in ET.iterparse(stream, events=("start", "end")):
                    tag = element.tag.rsplit("}", 1)[-1]
                    if event == "start":
                        if tag in {"StopPlace", "TopographicPlace"} and record is None:
                            record = element
                        continue
                    if element is record:
                        ident = element.get("id")
                        if tag == "TopographicPlace":
                            name = element.findtext("n:Descriptor/n:Name", namespaces=NS) or element.findtext("n:Name", namespaces=NS)
                            if name:
                                places[ident] = name
                        else:
                            ref = element.find("n:TopographicPlaceRef", NS)
                            if ref is not None:
                                stops[ident] = ref.get("ref")
                        record = None
                    if record is None:
                        element.clear()
    return {ident: places[ref] for ident, ref in stops.items() if ref in places}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-zip", type=Path, help="Use a previously downloaded official export")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temporary:
        archive = args.source_zip or Path(temporary) / "stops.zip"
        if not args.source_zip:
            request = urllib.request.Request(URL, headers={"ET-Client-Name": "08robfin-dashhub-entur"})
            with urllib.request.urlopen(request, timeout=60) as response, archive.open("wb") as target:
                shutil.copyfileobj(response, target)
        mapping = extract(archive)
    rows = json.loads(gzip.decompress((ROOT / "stop-catalog.json.gz").read_bytes()))
    counts = Counter(row[1].casefold() for row in rows)
    duplicates = {row[0] for row in rows if counts[row[1].casefold()] > 1}
    mapping = {ident: name for ident, name in mapping.items() if ident in duplicates}
    if len(mapping) < len(duplicates) * .9:
        raise RuntimeError("Unexpectedly low municipality coverage; existing snapshot left unchanged")
    payload = json.dumps(mapping, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    (ROOT / "stop-localities.json.gz").write_bytes(gzip.compress(payload, mtime=0))
    source = ROOT / "stop-catalog-source.json"
    metadata = json.loads(source.read_text(encoding="utf-8"))
    metadata["localities"] = {"source": URL, "licence": "NLOD", "generated_at": datetime.now(timezone.utc).isoformat(),
                               "stops": len(mapping), "duplicate_stops": len(duplicates)}
    source.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Bundled municipality names for {len(mapping):,}/{len(duplicates):,} duplicate-name stops")


if __name__ == "__main__":
    main()
