
import os
import json
import requests
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone

from collectors.clinicaltrials import create_session


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
EXPERT_DIR = PROJECT_ROOT / "data" / "expert"

FDA_URL = "https://api.fda.gov/drug/drugsfda.json"

CHEMBL_URL = (
    "https://www.ebi.ac.uk/chembl/api/data/molecule.json"
)


COLUMNS = [
    "molecule",
    "registry",
    "registry_id",
    "country",
    "indication",
    "phase",
    "modality",
    "verification",
    "source_url",
    "event_date",
    "event_type",
    "sponsor",
    "collection_method"
]


def make_record(
    molecule,
    registry,
    registry_id,
    source_url,
    **kwargs
):

    record = dict.fromkeys(COLUMNS, "")

    record.update({
        "molecule": molecule,
        "registry": registry,
        "registry_id": registry_id,
        "source_url": source_url
    })

    record.update(kwargs)

    return record


def save_source_snapshot(source, data):

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc)

    filepath = RAW_DIR / (
        f"{source}_"
        f"{timestamp.strftime('%Y%m%d_%H%M%S_%f')}Z.json"
    )

    payload = {
        "source": source,
        "retrieved_at": timestamp.isoformat(),
        "data": data
    }

    with open(filepath, "x", encoding="utf-8") as file:

        json.dump(
            payload,
            file,
            ensure_ascii=False,
            indent=2
        )

    return filepath


def discover_fda(start_date, end_date):

    start = start_date.replace("-", "")
    end = end_date.replace("-", "")

    params = {
        "search": (
            "submissions.submission_status_date:"
            f"[{start} TO {end}]"
        ),
        "limit": 100
    }

    api_key = os.getenv("FDA_API_KEY")

    if api_key:
        params["api_key"] = api_key

    records = []
    raw_pages = []
    skip = 0

    with create_session() as session:

        while True:

            params["skip"] = skip

            response = session.get(
                FDA_URL,
                params=params,
                timeout=60
            )

            if response.status_code == 404:

                if skip == 0:
                    break

                response.raise_for_status()

            response.raise_for_status()

            data = response.json()
            raw_pages.append(data)

            batch = data.get("results", [])

            for application in batch:

                app_number = application.get(
                    "application_number", ""
                )

                sponsor = application.get(
                    "sponsor_name", ""
                )

                ingredients = set()

                for product in application.get(
                    "products", []
                ):

                    for ingredient in product.get(
                        "active_ingredients", []
                    ):

                        name = ingredient.get("name")

                        if name:
                            ingredients.add(name)

                for submission in application.get(
                    "submissions", []
                ):

                    event_date = submission.get(
                        "submission_status_date", ""
                    ) or ""

                    if not start <= event_date <= end:
                        continue

                    submission_id = (
                        f"{app_number}-"
                        f"{submission.get('submission_type', '')}-"
                        f"{submission.get('submission_number', '')}"
                    )

                    for molecule in sorted(ingredients):

                        records.append(make_record(
                            molecule=molecule,
                            registry="Drugs@FDA",
                            registry_id=submission_id,
                            country="United States",
                            modality="unknown",
                            verification="registry_api",
                            event_date=event_date,
                            event_type=(
                                "submission_status:"
                                + str(submission.get(
                                    "submission_status", ""
                                ))
                            ),
                            sponsor=sponsor,
                            collection_method="REST API",
                            source_url=(
                                "https://www.accessdata.fda.gov/"
                                "scripts/cder/daf/"
                            )
                        ))

            total = data.get(
                "meta", {}
            ).get("results", {}).get("total", 0)

            skip += len(batch)

            if not batch or skip >= total:
                break

    save_source_snapshot("fda_discovery", {
        "start_date": start_date,
        "end_date": end_date,
        "pages": raw_pages
    })

    return pd.DataFrame(records, columns=COLUMNS)


def discover_chembl(
    phases=(1, 2, 3),
    max_records=300
):

    records = []
    raw_pages = []

    params = {
        "max_phase__in": ",".join(
            str(phase) for phase in phases
        ),
        "limit": 100,
        "offset": 0,
        "order_by": "molecule_chembl_id"
    }

    downloaded = 0

    with create_session() as session:

        while downloaded < max_records:

            params["limit"] = min(
                100,
                max_records - downloaded
            )

            response = session.get(
                CHEMBL_URL,
                params=params,
                timeout=60
            )

            response.raise_for_status()

            data = response.json()
            raw_pages.append(data)

            batch = data.get("molecules", [])

            if not batch:
                break

            for molecule in batch:

                chembl_id = molecule.get(
                    "molecule_chembl_id"
                )

                name = molecule.get(
                    "pref_name"
                ) or chembl_id

                records.append(make_record(
                    molecule=name,
                    registry="ChEMBL",
                    registry_id=chembl_id,
                    phase=str(
                        molecule.get("max_phase") or ""
                    ),
                    modality=(
                        molecule.get("molecule_type")
                        or "unknown"
                    ),
                    verification="database_api",
                    event_type="development_database_record",
                    collection_method="REST API",
                    source_url=(
                        "https://www.ebi.ac.uk/chembl/"
                        f"explore/compound/{chembl_id}"
                    )
                ))

            downloaded += len(batch)

            if not data.get(
                "page_meta", {}
            ).get("next"):
                break

            params["offset"] += len(batch)

    save_source_snapshot("chembl_discovery", {
        "phases": list(phases),
        "max_records": max_records,
        "pages": raw_pages
    })

    return pd.DataFrame(records, columns=COLUMNS)


def load_purple_book():

    filepath = EXPERT_DIR / "purple_book.csv"

    if not filepath.exists():
        return pd.DataFrame(columns=COLUMNS)

    df = pd.read_csv(
        filepath,
        dtype=str,
        encoding="utf-8-sig",
        keep_default_na=False
    )

    df.columns = [
        str(column).strip().lower()
        for column in df.columns
    ]

    required = {
        "proper name",
        "approval date",
        "bla number"
    }

    missing = required - set(df.columns)

    if missing:

        raise ValueError(
            f"Purple Book: отсутствуют поля {missing}. "
            f"Доступные поля: {list(df.columns)}"
        )

    records = []

    for row in df.to_dict("records"):

        name = row.get("proper name", "").strip()

        if not name:
            continue

        records.append(make_record(
            molecule=name,
            registry="FDA Purple Book",
            registry_id=row.get("bla number", ""),
            country="United States",
            modality="biological",
            verification="official_download",
            event_date=row.get("approval date", ""),
            event_type="biological_product_approval",
            sponsor=row.get("applicant", ""),
            collection_method="official_csv",
            source_url=(
                "https://purplebooksearch.fda.gov/"
            )
        ))

    return pd.DataFrame(records, columns=COLUMNS)


def load_external_registry():

    filepath = EXPERT_DIR / "external_registry.csv"

    if not filepath.exists():
        return pd.DataFrame(columns=COLUMNS)

    df = pd.read_csv(
        filepath,
        encoding="utf-8-sig",
        dtype=str,
        keep_default_na=False
    )

    required = {
        "molecule",
        "registry",
        "registry_id",
        "source_url",
        "verification"
    }

    missing = required - set(df.columns)

    if missing:

        raise ValueError(
            f"Отсутствуют обязательные поля: {missing}"
        )

    for column in COLUMNS:

        if column not in df.columns:
            df[column] = ""

    df["collection_method"] = "manual_import"

    df = df[
        df["molecule"].str.strip().ne("")
        &
        df["source_url"].str.startswith(
            ("https://", "http://")
        )
    ]

    return df[COLUMNS]


def run_discovery(
    start_date,
    end_date,
    sources
):

    results = []
    audit = []

    functions = {
        "Drugs@FDA": lambda: discover_fda(
            start_date,
            end_date
        ),

        "ChEMBL": lambda: discover_chembl(),

        "FDA Purple Book": load_purple_book,

        "External registries": load_external_registry
    }

    for source in sources:

        try:

            df = functions[source]()

            results.append(df)

            audit.append({
                "source": source,
                "status": "ok" if not df.empty
                else "empty_or_not_imported",
                "records": len(df),
                "error": ""
            })

        except Exception as error:

            audit.append({
                "source": source,
                "status": "error",
                "records": None,
                "error": str(error)
            })

    combined = (
        pd.concat(results, ignore_index=True)
        if results
        else pd.DataFrame(columns=COLUMNS)
    )

    combined = combined.drop_duplicates(
        subset=[
            "registry",
            "registry_id",
            "molecule",
            "event_date"
        ]
    )

    save_source_snapshot("multi_source_discovery", {
        "parameters": {
            "start_date": start_date,
            "end_date": end_date,
            "sources": sources
        },
        "records": combined.to_dict("records"),
        "audit": audit
    })

    return combined, pd.DataFrame(audit)
