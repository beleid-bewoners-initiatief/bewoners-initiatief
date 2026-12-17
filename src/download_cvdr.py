"""Download a small subset of local regulations from overheid.nl.

The government search service (SRU) returns a list of matching regulations.
Each hit contains a link to the regulation text as XML. This script asks for
that list, then saves a few of those XML files.
"""

import csv
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SEARCH_URL = "https://zoekservice.overheid.nl/sru/Search"
# Without this header the server answers 406 and sends no results.
HEADERS = {
    "Accept": "application/xml",
    "User-Agent": "marit-romano-research/0.1",
}
NS = {
    "sru": "http://docs.oasis-open.org/ns/search-ws/sruResponse",
    "gzd": "http://standaarden.overheid.nl/sru",
    "dc": "http://purl.org/dc/terms/",
}
# Same title words as the project outline. Singular "burgerinitiatief"
# is left out: that search also returns the formal right to submit a proposal.
QUERIES = (
    "bewonersinitiatieven",
    "burgerinitiatieven",
    "burgercollectieven",
)
PER_QUERY = 2
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "raw"


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def search(term: str) -> list[dict[str, str]]:
    params = {
        "x-connection": "cvdr",
        "operation": "searchRetrieve",
        "version": "2.0",
        "startRecord": "1",
        "maximumRecords": str(PER_QUERY),
        "query": f'dcterms.title any "{term}"',
    }
    url = SEARCH_URL + "?" + urllib.parse.urlencode(params)
    root = ET.fromstring(fetch(url))
    hits = []
    for record in root.findall("sru:records/sru:record", NS):
        hits.append(
            {
                "query": term,
                "identifier": text(record, ".//dc:identifier"),
                "title": text(record, ".//dc:title"),
                "creator": text(record, ".//dc:creator"),
                "issued": text(record, ".//dc:issued"),
                "type": text(record, ".//dc:type"),
                "organisatietype": text(record, ".//gzd:organisatietype"),
                "page_url": text(record, ".//gzd:preferred_url"),
                "xml_url": text(record, ".//gzd:publicatieurl_xml"),
            }
        )
    return hits


def text(record: ET.Element, path: str) -> str:
    found = record.find(path, NS)
    return (found.text or "").strip() if found is not None else ""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for term in QUERIES:
        for hit in search(term):
            xml_path = OUT_DIR / f"{hit['identifier']}.xml"
            xml_path.write_bytes(fetch(hit["xml_url"]))
            hit["file"] = str(xml_path.relative_to(ROOT))
            rows.append(hit)
            print(f"{hit['identifier']}  {hit['creator']}  {hit['title']}")
            time.sleep(0.3)

    manifest = OUT_DIR / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n{len(rows)} regulations saved in {OUT_DIR}")


if __name__ == "__main__":
    main()
