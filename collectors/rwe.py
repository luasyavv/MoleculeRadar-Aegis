
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from collectors.cohort_search import search_articles


ROOT = Path(__file__).resolve().parents[1]

REGISTRY_FILE = (
    ROOT / "data" / "expert"
    / "clinical_registries.csv"
)


RELATED = {
    "hypertension": {
        "hypertension",
        "cardiovascular diseases"
    },
    "heart failure": {
        "heart failure",
        "cardiovascular diseases"
    },
    "dyslipidemia": {
        "coronary artery disease",
        "cardiovascular diseases"
    },
    "atrial fibrillation": {
        "atrial fibrillation",
        "arrhythmia",
        "cardiovascular diseases"
    },
    "coronary artery disease": {
        "coronary artery disease",
        "myocardial infarction",
        "cardiovascular diseases"
    }
}


def load_registry_catalog():

    return pd.read_csv(
        REGISTRY_FILE,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig"
    )


def select_registries(disease, countries=None):

    df = load_registry_catalog()

    disease = disease.strip().casefold()

    conditions = RELATED.get(
        disease, {disease}
    )

    df = df[
        df["condition"].str.casefold()
        .isin(conditions)
    ]

    if countries:

        df = df[
            df["country"].isin(countries)
        ]

    return df.reset_index(drop=True)


def collect_rwe(
    disease,
    countries=None,
    limit_per_registry=2,
    max_registries=6
):

    selected = select_registries(
        disease, countries
    )

    # Сначала узкоспециализированные
    # регистры, затем общие.

    selected = selected.assign(
        priority=(
            selected["condition"].str.casefold()
            == disease.strip().casefold()
        ).astype(int)
    ).sort_values(
        "priority", ascending=False
    )

    # По возможности сохраняем
    # представительство разных стран.

    selected = selected.assign(
        country_rank=selected.groupby(
            "country"
        ).cumcount()
    ).sort_values(
        ["country_rank", "priority"],
        ascending=[True, False]
    ).head(max_registries)

    def collect(row):

        term = row["search_term"].replace('"', "")

        query = (
            f'"{term}" AND '
            '(outcomes OR prevalence OR treatment '
            'OR mortality OR adherence OR safety)'
        )

        try:

            articles = search_articles(
                query,
                limit=limit_per_registry
            )

            for article in articles:

                article["registry"] = row["registry"]

                article["registry_country"] = (
                    row["country"]
                )

                article["category"] = (
                    "real_world_evidence"
                )

            return articles, {
                "registry": row["registry"],
                "status": "ok",
                "count": len(articles)
            }

        except Exception as error:

            return [], {
                "registry": row["registry"],
                "status": "error",
                "count": 0,
                "error": type(error).__name__
            }

    sources = []
    audit = []
    seen = set()

    with ThreadPoolExecutor(
        max_workers=3
    ) as executor:

        results = executor.map(
            collect,
            selected.to_dict("records")
        )

        for articles, status in results:

            audit.append(status)

            for article in articles:

                identity = (
                    article.get("pmid")
                    or article.get("doi")
                    or article.get("source_url")
                )

                if identity in seen:
                    continue

                seen.add(identity)

                article["source_id"] = (
                    f"RWE{len(sources) + 1:03d}"
                )

                sources.append(article)

    return {
        "disease": disease,
        "registries": selected.to_dict("records"),
        "sources": sources,
        "audit": audit
    }


if __name__ == "__main__":

    result = collect_rwe("Heart Failure")

    print("Registries:", len(result["registries"]))
    print("Publications:", len(result["sources"]))

    for row in result["audit"]:
        print(row)

    for row in result["sources"]:
        print(
            row["source_id"],
            row["registry"],
            row["title"]
        )
