"""PubMed dataset ingestion via NCBI Entrez API."""

import argparse
import json
import os
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
from tqdm import tqdm

ENTREZ_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

DEFAULT_QUERIES = [
    "internal medicine[MeSH]",
    "pharmacology[MeSH]",
    "emergency medicine[MeSH]",
    "radiology[MeSH]",
    "oncology[MeSH]",
    "cardiology[MeSH]",
    "neurology[MeSH]",
    "psychiatry[MeSH]",
    "pediatrics[MeSH]",
    "surgery[MeSH]",
    "pathology[MeSH]",
    "infectious diseases[MeSH]",
    "endocrinology[MeSH]",
    "gastroenterology[MeSH]",
    "pulmonary medicine[MeSH]",
    "nephrology[MeSH]",
    "rheumatology[MeSH]",
    "hematology[MeSH]",
    "dermatology[MeSH]",
    "ophthalmology[MeSH]",
    "obstetrics[MeSH]",
    "geriatrics[MeSH]",
    "critical care[MeSH]",
    "anesthesiology[MeSH]",
    "immunology[MeSH]",
]


def search_pubmed(query: str, max_results: int, api_key: str) -> list[str]:
    """Search PubMed and return list of PMIDs."""
    params = {
        "db": "pubmed",
        "term": query,
        "retmax": max_results,
        "retmode": "json",
        "sort": "relevance",
    }
    if api_key:
        params["api_key"] = api_key

    with httpx.Client(timeout=30.0) as client:
        resp = client.get(f"{ENTREZ_BASE}/esearch.fcgi", params=params)
        resp.raise_for_status()
        data = resp.json()
        return data.get("esearchresult", {}).get("idlist", [])


def fetch_articles(pmids: list[str], api_key: str, batch_size: int = 200) -> list[dict]:
    """Fetch article details in batches."""
    articles = []
    with httpx.Client(timeout=60.0) as client:
        for i in range(0, len(pmids), batch_size):
            batch = pmids[i : i + batch_size]
            params = {
                "db": "pubmed",
                "id": ",".join(batch),
                "retmode": "xml",
                "rettype": "abstract",
            }
            if api_key:
                params["api_key"] = api_key

            resp = client.get(f"{ENTREZ_BASE}/efetch.fcgi", params=params)
            resp.raise_for_status()

            root = ET.fromstring(resp.text)
            for article_elem in root.findall(".//PubmedArticle"):
                article = parse_article(article_elem)
                if article:
                    articles.append(article)

            # Rate limiting: 10 req/sec with API key, 3/sec without
            time.sleep(0.15 if api_key else 0.4)

    return articles


def parse_article(elem: ET.Element) -> dict | None:
    """Parse a PubmedArticle XML element into a structured record."""
    medline = elem.find(".//MedlineCitation")
    if medline is None:
        return None

    pmid_elem = medline.find("PMID")
    pmid = pmid_elem.text if pmid_elem is not None else ""

    article = medline.find("Article")
    if article is None:
        return None

    title_elem = article.find("ArticleTitle")
    title = title_elem.text if title_elem is not None else ""

    abstract_parts = []
    abstract_elem = article.find("Abstract")
    if abstract_elem is not None:
        for text in abstract_elem.findall("AbstractText"):
            label = text.get("Label", "")
            content = text.text or ""
            if label:
                abstract_parts.append(f"{label}: {content}")
            else:
                abstract_parts.append(content)

    abstract = " ".join(abstract_parts)
    if not abstract:
        return None

    mesh_terms = []
    for mesh in medline.findall(".//MeshHeading/DescriptorName"):
        if mesh.text:
            mesh_terms.append(mesh.text)

    pub_types = []
    for pt in article.findall(".//PublicationType"):
        if pt.text:
            pub_types.append(pt.text)

    return {
        "pmid": pmid,
        "title": title,
        "abstract": abstract,
        "mesh_terms": mesh_terms,
        "publication_types": pub_types,
        "source": "pubmed",
    }


def load_existing_pmids(output_dir: Path) -> set[str]:
    """Load already-downloaded PMIDs for resume support."""
    existing = set()
    output_file = output_dir / "pubmed.jsonl"
    if output_file.exists():
        with open(output_file) as f:
            for line in f:
                try:
                    record = json.loads(line)
                    existing.add(record.get("pmid", ""))
                except json.JSONDecodeError:
                    continue
    return existing


def main():
    parser = argparse.ArgumentParser(description="Ingest PubMed articles")
    parser.add_argument("--queries", nargs="+", default=DEFAULT_QUERIES, help="MeSH search queries")
    parser.add_argument("--max-per-query", type=int, default=50000, help="Max articles per query")
    parser.add_argument("--output-dir", type=str, default="data/raw", help="Output directory")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "pubmed.jsonl"

    api_key = os.environ.get("NCBI_API_KEY", "")
    existing_pmids = load_existing_pmids(output_dir)
    print(f"Found {len(existing_pmids)} existing records")

    total_new = 0
    with open(output_file, "a") as f:
        for query in args.queries:
            print(f"\nSearching: {query}")
            pmids = search_pubmed(query, args.max_per_query, api_key)
            new_pmids = [p for p in pmids if p not in existing_pmids]
            print(f"  Found {len(pmids)} results, {len(new_pmids)} new")

            if not new_pmids:
                continue

            articles = fetch_articles(new_pmids, api_key)
            for article in tqdm(articles, desc=f"  Writing"):
                f.write(json.dumps(article) + "\n")
                existing_pmids.add(article["pmid"])
                total_new += 1

    print(f"\nTotal new articles saved: {total_new}")
    print(f"Output: {output_file}")


if __name__ == "__main__":
    main()
