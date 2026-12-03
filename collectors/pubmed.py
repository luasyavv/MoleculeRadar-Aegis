

import os
import time
import requests
import xml.etree.ElementTree as ET

from pathlib import Path
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")

BASE_URL = (
    "https://eutils.ncbi.nlm.nih.gov/"
    "entrez/eutils"
)


def get_common_params():

    params = {
        "db": "pubmed",
        "tool": "MoleculeRadar"
    }

    email = os.getenv("NCBI_EMAIL")
    api_key = os.getenv("NCBI_API_KEY")

    if email:
        params["email"] = email

    if api_key:
        params["api_key"] = api_key

    return params


def node_text(node):

    if node is None:
        return ""

    return "".join(node.itertext()).strip()


def search_publications(
    molecule,
    indication="",
    limit=30
):

    query = f'"{molecule}"[Title/Abstract]'

    if indication:

        query += (
            f' AND "{indication}"[Title/Abstract]'
        )

    params = get_common_params()

    search = requests.get(
        f"{BASE_URL}/esearch.fcgi",
        params={
            **params,
            "term": query,
            "retmax": limit,
            "retmode": "json",
            "sort": "relevance"
        },
        timeout=40
    )

    search.raise_for_status()

    ids = search.json().get(
        "esearchresult", {}
    ).get("idlist", [])

    if not ids:
        return []

    time.sleep(0.4)

    response = requests.get(
        f"{BASE_URL}/efetch.fcgi",
        params={
            **params,
            "id": ",".join(ids),
            "retmode": "xml"
        },
        timeout=60
    )

    response.raise_for_status()

    root = ET.fromstring(response.content)

    articles = []

    for record in root.findall(".//PubmedArticle"):

        citation = record.find("MedlineCitation")

        if citation is None:
            continue

        pmid = citation.findtext("PMID", "")

        article = citation.find("Article")

        if article is None:
            continue

        title = node_text(
            article.find("ArticleTitle")
        )

        abstract_parts = []

        for section in article.findall(
            "./Abstract/AbstractText"
        ):

            label = section.get("Label", "")
            text = node_text(section)

            if label:
                text = f"{label}: {text}"

            if text:
                abstract_parts.append(text)

        abstract = "\n\n".join(abstract_parts)

        pub_date = article.find(
            "./Journal/JournalIssue/PubDate"
        )

        publication_date = ""

        if pub_date is not None:

            publication_date = " ".join(
                filter(None, [
                    pub_date.findtext("Year"),
                    pub_date.findtext("Month"),
                    pub_date.findtext("Day")
                ])
            )

            if not publication_date:

                publication_date = (
                    pub_date.findtext(
                        "MedlineDate", ""
                    )
                )

        publication_types = [
            node_text(item)
            for item in article.findall(
                "./PublicationTypeList/"
                "PublicationType"
            )
        ]

        identifiers = {}

        for item in record.findall(
            "./PubmedData/ArticleIdList/ArticleId"
        ):

            identifiers[item.get("IdType")] = (
                node_text(item)
            )

        articles.append({
            "pmid": pmid,

            "doi": identifiers.get("doi"),

            "pmcid": identifiers.get("pmc"),

            "title": title,

            "abstract": abstract,

            "has_abstract": bool(abstract),

            "publication_date": publication_date,

            "journal": article.findtext(
                "./Journal/Title", ""
            ),

            "publication_types": publication_types,

            "source": "PubMed",

            "source_url": (
                f"https://pubmed.ncbi.nlm.nih.gov/"
                f"{pmid}/"
            )
        })

    return articles


if __name__ == "__main__":

    articles = search_publications(
        "baxdrostat",
        limit=10
    )

    print("Публикаций:", len(articles))

    print(
        "С аннотациями:",
        sum(
            article["has_abstract"]
            for article in articles
        )
    )

    for article in articles[:2]:

        print("\n", article["title"])

        print(article["abstract"][:1500])
