
import re
import html
import requests

from datetime import datetime, timezone

from concurrent.futures import ThreadPoolExecutor


BASE_URL = (
    "https://www.ebi.ac.uk/"
    "europepmc/webservices/rest/search"
)


def clean_text(text):

    text = re.sub(
        r"<[^>]+>",
        " ",
        text or ""
    )

    return " ".join(
        html.unescape(text).split()
    )


def search_articles(query, limit=8):

    response = requests.get(

        BASE_URL,

        params={

            "query": query,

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

    for row in records:

        pmid = row.get("pmid")

        pmcid = row.get("pmcid")

        doi = row.get("doi")

        if pmid:

            url = (
                f"https://pubmed.ncbi.nlm.nih.gov/"
                f"{pmid}/"
            )

        elif pmcid:

            url = (
                "https://pmc.ncbi.nlm.nih.gov/"
                f"articles/{pmcid}/"
            )

        elif doi:

            url = f"https://doi.org/{doi}"

        else:

            url = (
                "https://europepmc.org/article/"
                f"{row.get('source')}/{row.get('id')}"
            )

        articles.append({

            "pmid": pmid,

            "pmcid": pmcid,

            "doi": doi,

            "title": row.get("title", ""),

            "abstract": clean_text(
                row.get("abstractText")
            ),

            "year": row.get("pubYear"),

            "journal": row.get("journalTitle"),

            "publication_type":
                row.get("pubType"),

            "source": "Europe PMC",

            "source_url": url,

            "search_query": query,

            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat()
        })

    return articles


def build_queries(disease, molecule=""):

    disease = clean_text(disease).replace('"', "")

    molecule = clean_text(molecule).replace('"', "")

    condition = f'TITLE_ABS:"{disease}"'

    russia = (
        '(TITLE_ABS:Russia OR '
        'TITLE_ABS:Russian)'
    )

    queries = {

        "russian_epidemiology": (

            f"{condition} AND {russia} AND "

            "(prevalence OR incidence OR epidemiology)"
        ),

        "russian_cohorts": (

            f"{condition} AND {russia} AND "

            "(registry OR cohort OR population)"
        ),

        "unmet_need": (

            f"{condition} AND "

            '("unmet need" OR "treatment gap" OR '
            '"disease control" OR "residual risk")'
        ),

        "real_world_evidence": (

            f"{condition} AND "

            '(registry OR "real world") AND '

            "(outcomes OR adherence OR mortality)"
        ),

        "russian_economics": (

            f"{condition} AND {russia} AND "

            '("economic burden" OR costs OR '
            '"cost effectiveness" OR budget)'
        ),

        "standard_of_care": (

            f"{condition} AND "

            "(guideline OR consensus OR "
            '"standard of care")'
        )
    }

    if molecule:

        drug = f'TITLE_ABS:"{molecule}"'

        queries["candidate_trials"] = (

            f"{drug} AND "

            '(trial OR randomized OR placebo)'
        )

        queries["candidate_safety"] = (

            f"{drug} AND "

            '("adverse events" OR safety OR '
            'tolerability)'
        )

    return queries


def collect_cohort_evidence(

    disease,

    molecule="",

    limit_per_query=6
):

    queries = build_queries(
        disease,
        molecule
    )

    sources = []

    audit = []

    seen = set()

    def run_query(item):

        category, query = item

        try:

            articles = search_articles(
                query,
                limit=limit_per_query
            )

            return category, articles, None

        except Exception as error:

            return category, [], str(error)

    # Ограниченное число параллельных
    # запросов к поисковому API.

    with ThreadPoolExecutor(
        max_workers=3
    ) as executor:

        results = list(
            executor.map(
                run_query,
                queries.items()
            )
        )

    for category, articles, error in results:

        audit.append({

            "category": category,

            "query": queries[category],

            "count": len(articles),

            "status":
                "error" if error else "ok",

            "error": error
        })

        for article in articles:

            identity = (

                article.get("pmid")

                or article.get("doi")

                or article["source_url"]
            )

            if identity in seen:
                continue

            seen.add(identity)

            article["category"] = category

            article["source_id"] = (
                f"C{len(sources) + 1:03d}"
            )

            sources.append(article)

    return {

        "disease": disease,

        "molecule": molecule,

        "sources": sources,

        "audit": audit
    }


if __name__ == "__main__":

    result = collect_cohort_evidence(

        disease="Hypertension",

        molecule="Baxdrostat",

        limit_per_query=3
    )

    print(
        "Найдено публикаций:",
        len(result["sources"])
    )

    for item in result["audit"]:

        print(item)

    for item in result["sources"][:5]:

        print(
            item["source_id"],
            item["title"]
        )
