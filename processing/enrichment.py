
import json

from pathlib import Path
from datetime import datetime, timezone

from collectors.chemistry import (
    get_pubchem_data,
    get_chembl_data,
    classify_modality
)

from collectors.fda import search_fda
from collectors.pubmed import search_publications
from collectors.europepmc import search_europepmc


PROJECT_ROOT = Path(__file__).resolve().parents[1]

ENRICHED_DIR = (
    PROJECT_ROOT / "data" / "enriched"
)


def safe_call(source, function, *args, **kwargs):

    try:

        data = function(*args, **kwargs)

        return {
            "source": source,
            "status": "ok" if data else "not_found",
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "data": data,
            "error": None
        }

    except Exception as error:

        return {
            "source": source,
            "status": "error",
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "data": None,
            "error": str(error)
        }


def deduplicate_publications(articles):

    unique = {}

    for article in articles:

        pmid = article.get("pmid")

        doi = str(
            article.get("doi") or ""
        ).lower().strip()

        title = " ".join(
            str(article.get("title") or "")
            .lower().split()
        )

        key = (
            f"pmid:{pmid}" if pmid
            else f"doi:{doi}" if doi
            else f"title:{title}"
        )

        if key not in unique:
            unique[key] = article.copy()

        else:

            existing = unique[key]

            for field, value in article.items():

                if not existing.get(field) and value:
                    existing[field] = value

    return list(unique.values())


def enrich_molecule(name, include_literature=True):

    chemistry = {
        "pubchem": safe_call(
            "PubChem",
            get_pubchem_data,
            name
        ),
        "chembl": safe_call(
            "ChEMBL",
            get_chembl_data,
            name
        )
    }

    chembl = chemistry["chembl"]["data"]

    modality = classify_modality(chembl)

    fda = safe_call(
        "Drugs@FDA",
        search_fda,
        name
    )

    publications = []
    literature = {}

    if include_literature:

        literature["pubmed"] = safe_call(
            "PubMed",
            search_publications,
            name
        )

        literature["europepmc"] = safe_call(
            "Europe PMC",
            search_europepmc,
            name
        )

        for result in literature.values():

            publications.extend(
                result["data"] or []
            )

    return {
        "molecule": name,
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "modality": modality,
        "chemistry": chemistry,
        "regulatory": {
            "fda": fda
        },
        "literature": literature,
        "publications": deduplicate_publications(
            publications
        )
    }


def save_enrichment(result):

    ENRICHED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    name = "".join(
        char if char.isalnum() else "_"
        for char in result["molecule"]
    )

    timestamp = datetime.now(timezone.utc)

    filepath = ENRICHED_DIR / (
        f"{name}_"
        f"{timestamp.strftime('%Y%m%d_%H%M%S_%f')}Z.json"
    )

    with open(filepath, "x", encoding="utf-8") as file:

        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2
        )

    return filepath


if __name__ == "__main__":

    result = enrich_molecule("baxdrostat")

    print("Молекула:", result["molecule"])
    print("Модальность:", result["modality"])

    print(
        "Публикации:",
        len(result["publications"])
    )

    print(
        "Файл:",
        save_enrichment(result)
    )
