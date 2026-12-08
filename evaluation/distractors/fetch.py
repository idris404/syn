"""One-time collection of CC BY PubMed abstracts via Europe PMC metadata."""

import html
import json
import re
import time
from pathlib import Path

import httpx

API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
TOPICS = ["insomnia", "sarcopenia", "frailty", '"walking speed"', '"hearing aid"']
QUOTA = 60
PAGE_SIZE = 100


def clean(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def sections(abstract):
    parts = re.split(r"<(?:h4|b)>(.*?)</(?:h4|b)>", abstract, flags=re.I)
    if len(parts) == 1:
        return [["abstract", clean(abstract)]]
    result = [["abstract", clean(parts[0])]] if clean(parts[0]) else []
    result += [
        [clean(label).strip(":"), clean(body)]
        for label, body in zip(parts[1::2], parts[2::2])
    ]
    return [[label, body] for label, body in result if body]


def request(client, params):
    for attempt in range(5):
        try:
            response = client.get(API, params=params, timeout=40)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError):
            if attempt == 4:
                raise
            time.sleep(2**attempt)


def collect():
    root = Path(__file__).parent
    gold = {
        doc["pmid"]
        for version in ("v1", "v2")
        for doc in json.loads((root.parent / version / "corpus.json").read_text())
    }
    seen = set(gold)
    documents = []
    with httpx.Client(follow_redirects=True) as client:
        for topic in TOPICS:
            selected = 0
            cursor = "*"
            query = f"{topic} AND SRC:MED AND OPEN_ACCESS:y AND PUB_YEAR:[2019 TO 2021]"
            while selected < QUOTA:
                data = request(
                    client,
                    {
                        "query": query,
                        "format": "json",
                        "resultType": "core",
                        "pageSize": PAGE_SIZE,
                        "cursorMark": cursor,
                    },
                )
                items = data.get("resultList", {}).get("result", [])
                if not items:
                    raise RuntimeError(f"Only {selected} eligible records for {topic}")
                for item in items:
                    pmid = item.get("pmid")
                    abstract = item.get("abstractText") or ""
                    if (
                        not pmid
                        or pmid in seen
                        or item.get("license", "").lower() != "cc by"
                        or len(clean(abstract)) < 100
                    ):
                        continue
                    documents.append(
                        {
                            "pmid": pmid,
                            "title": clean(item.get("title", "")),
                            "source": "pubmed",
                            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                            "authors": item.get("authorString", ""),
                            "doi": item.get("doi"),
                            "license": "cc by",
                            "archive": f"https://europepmc.org/articles/{item['pmcid']}"
                            if item.get("pmcid")
                            else None,
                            "year": item.get("pubYear"),
                            "topic_query": topic,
                            "sections": sections(abstract),
                        }
                    )
                    seen.add(pmid)
                    selected += 1
                    if selected == QUOTA:
                        break
                cursor = data.get("nextCursorMark")
                if not cursor:
                    raise RuntimeError(f"Cursor ended after {selected} for {topic}")
            print(topic, selected, flush=True)
    (root / "pubmed_abstracts.json").write_text(
        json.dumps(documents, ensure_ascii=False, indent=2) + "\n"
    )
    print(len(documents), "records cached", flush=True)


if __name__ == "__main__":
    collect()
