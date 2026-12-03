
import requests


BASE_URL = (
    "https://www.ebi.ac.uk/europepmc/"
    "webservices/rest/search"
)


def search_europepmc(molecule, limit=20):

    response = requests.get(
        BASE_URL,
        params={
            "query": f'TITLE_ABS:"{molecule}"',
            "format": "json",
            "resultType": "core",
            "pageSize": limit
        },
        timeout=30
    )

    response.raise_for_status()

    records = response.json().get(
        "resultList", {}
    ).get("result", [])

    articles = []

    for record in records:

        source = record.get("source")
        article_id = record.get("id")

        articles.append({
            "article_id": article_id,
            "pmid": record.get("pmid"),
            "pmcid": record.get("pmcid"),
            "doi": record.get("doi"),
            "title": record.get("title"),
            "abstract": record.get("abstractText"),
            "journal": record.get("journalTitle"),
            "publication_date": record.get(
                "firstPublicationDate"
            ),
            "source": "Europe PMC",
            "source_url": (
                f"https://europepmc.org/article/"
                f"{source}/{article_id}"
            )
        })

    return articles


if __name__ == "__main__":

    articles = search_europepmc("baxdrostat")

    print("Найдено публикаций:", len(articles))

    for article in articles[:5]:
        print(article["title"])
