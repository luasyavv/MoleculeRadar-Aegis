
import os
import hashlib

import requests

from datetime import datetime, date, timezone
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_URL = "https://api.fda.gov/drug/drugsfda.json"


def create_session():

    session = requests.Session()

    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True
    )

    session.mount(
        "https://",
        HTTPAdapter(max_retries=retry)
    )

    return session


def discover_fda_events(
    start_date,
    end_date,
    max_records=10000
):

    start = date.fromisoformat(str(start_date))
    end = date.fromisoformat(str(end_date))

    if start > end:
        raise ValueError("Начальная дата позже конечной")

    if max_records < 1:
        raise ValueError("max_records должен быть положительным")

    start_raw = start.strftime("%Y%m%d")
    end_raw = end.strftime("%Y%m%d")

    query = (
        "submissions.submission_status_date:"
        f"[{start_raw} TO {end_raw}]"
    )

    records = []
    raw_applications = []
    errors = []

    offset = 0
    total = None
    dataset_updated = None

    retrieved_at = datetime.now(
        timezone.utc
    ).isoformat()

    with create_session() as session:

        while offset < max_records:

            params = {
                "search": query,
                "limit": min(100, max_records - offset),
                "skip": offset
            }

            api_key = os.getenv("FDA_API_KEY")

            if api_key:
                params["api_key"] = api_key

            try:

                response = session.get(
                    BASE_URL,
                    params=params,
                    timeout=45
                )

                if response.status_code == 404:

                    if offset == 0:
                        total = 0

                    break

                response.raise_for_status()

                payload = response.json()

            except Exception as error:

                errors.append({
                    "offset": offset,
                    "error_type": type(error).__name__
                })

                break

            meta = payload.get("meta", {})

            dataset_updated = meta.get(
                "last_updated",
                dataset_updated
            )

            total = meta.get(
                "results", {}
            ).get("total", total)

            applications = payload.get(
                "results", []
            )

            if not applications:
                break

            raw_applications.extend(applications)

            offset += len(applications)

            for application in applications:

                application_number = application.get(
                    "application_number", ""
                )

                sponsor = application.get(
                    "sponsor_name", ""
                )

                for submission in application.get(
                    "submissions", []
                ):

                    raw_date = submission.get(
                        "submission_status_date", ""
                    )

                    if not raw_date:
                        continue

                    try:

                        event_date = datetime.strptime(
                            raw_date, "%Y%m%d"
                        ).date()

                    except ValueError:
                        continue

                    if not start <= event_date <= end:
                        continue

                    submission_type = submission.get(
                        "submission_type", ""
                    )

                    submission_number = submission.get(
                        "submission_number", ""
                    )

                    status = submission.get(
                        "submission_status", ""
                    )

                    if status == "AP":

                        if submission_type == "ORIG":
                            event_type = "marketing_approval"

                        elif submission_type == "SUPPL":
                            event_type = "supplement_approval"

                        else:
                            event_type = "submission_approval"

                    else:
                        event_type = "submission_status_updated"

                    for product in application.get(
                        "products", []
                    ):

                        ingredients = [
                            item.get("name", "").strip()
                            for item in product.get(
                                "active_ingredients", []
                            )
                            if item.get("name")
                        ]

                        ingredients = sorted(
                            set(ingredients)
                        )

                        if not ingredients:
                            continue

                        molecule = " + ".join(
                            ingredients
                        )

                        identity = "|".join([
                            application_number,
                            submission_type,
                            str(submission_number),
                            status,
                            event_date.isoformat(),
                            molecule.casefold()
                        ])

                        registry_id = hashlib.sha256(
                            identity.encode("utf-8")
                        ).hexdigest()[:20]

                        records.append({

                            "molecule": molecule,

                            "registry": "Drugs@FDA",

                            "registry_id": registry_id,

                            "application_number":
                                application_number,

                            "country": "United States",

                            "country_role":
                                "regulatory_jurisdiction",

                            "indication": "",

                            "phase": "",

                            "modality": "",

                            "verification":
                                "official_regulatory_api",

                            "source_url": (
                                "https://www.accessdata.fda.gov/"
                                "scripts/cder/daf/"
                            ),

                            "event_date":
                                event_date.isoformat(),

                            "event_date_precision": "day",

                            "event_type": event_type,

                            "submission_type":
                                submission_type,

                            "submission_number":
                                submission_number,

                            "submission_status": status,

                            "sponsor": sponsor,

                            "brand_name": product.get(
                                "brand_name", ""
                            ),

                            "combination_product":
                                len(ingredients) > 1,

                            "collection_method":
                                "REST API",

                            "retrieved_at": retrieved_at
                        })

            if total is not None and offset >= total:
                break

    unique_records = {
        row["registry_id"]: row
        for row in records
    }

    complete = (
        not errors
        and total is not None
        and offset >= total
    )

    return {

        "source": "Drugs@FDA",

        "source_url": BASE_URL,

        "start_date": start.isoformat(),

        "end_date": end.isoformat(),

        "retrieved_at": retrieved_at,

        "dataset_updated": dataset_updated,

        "complete": complete,

        "application_count": offset,

        "total_applications": total,

        "records": list(unique_records.values()),

        "raw_applications": raw_applications,

        "errors": errors
    }


if __name__ == "__main__":

    result = discover_fda_events(
        "2025-11-01",
        "2025-11-30"
    )

    print("Applications:", result["application_count"])
    print("Events:", len(result["records"]))
    print("Complete:", result["complete"])
    print("Errors:", result["errors"])

    for row in result["records"][:10]:

        print(
            row["molecule"],
            row["event_type"],
            row["event_date"]
        )
