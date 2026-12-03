

import json
import requests

from pathlib import Path
from datetime import datetime, timezone, date, timedelta
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_URL = "https://clinicaltrials.gov/api/v2/studies"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"


COUNTRIES = [
    "United States",
    "China",
    "Japan"
]

INDICATIONS = [
    "hypertension",
    "resistant hypertension",
    "dyslipidemia",
    "hypercholesterolemia",
    "heart failure",
    "atherosclerosis",
    "coronary artery disease",
    "atrial fibrillation",
    "cardiomyopathy",
    "pulmonary arterial hypertension",
    "thromboembolism"
]

PHASES = [
    "PHASE1",
    "PHASE2"
]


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


def fetch_studies(
    condition,
    countries,
    phases,
    start_date,
    end_date,
    page_size=100,
    max_pages=None
):

    country_filter = " OR ".join(
        f'"{country}"'
        for country in countries
    )

    phase_filter = " OR ".join(phases)

    advanced_filter = (
        "AREA[StudyType]INTERVENTIONAL "
        f"AND AREA[Phase]({phase_filter}) "
        f"AND AREA[LocationCountry]({country_filter}) "
        "AND AREA[LastUpdatePostDate]"
        f"RANGE[{start_date},{end_date}]"
    )

    params = {
        "filter.advanced": advanced_filter,
        "pageSize": page_size,
        "countTotal": "true",
        "format": "json",
        "sort": "LastUpdatePostDate:desc"
    }
    if condition:
        params["query.cond"] = condition

    original_params = params.copy()

    all_studies = []
    raw_pages = []

    page_number = 0
    total_count = None
    next_token = None
    error_message = None

    with create_session() as session:

        while True:

            try:

                response = session.get(
                    BASE_URL,
                    params=params,
                    timeout=60
                )

                response.raise_for_status()

                data = response.json()

            except requests.RequestException as error:

                error_message = str(error)

                if error.response is not None:

                    error_message += (
                        "\nОтвет API: "
                        + error.response.text[:1000]
                    )

                print("Ошибка запроса:", error_message)

                break

            raw_pages.append(data)

            if total_count is None:
                total_count = data.get("totalCount")

            studies = data.get("studies", [])

            all_studies.extend(studies)

            page_number += 1

            print(
                f"{condition} | "
                f"Страница {page_number} | "
                f"Получено: {len(all_studies)} | "
                f"Всего: {total_count}"
            )

            next_token = data.get("nextPageToken")

            if not next_token:
                break

            if (
                max_pages is not None
                and page_number >= max_pages
            ):
                break

            params["pageToken"] = next_token

    return {
        "condition": condition,
        "request_parameters": original_params,
        "total_count": total_count,
        "retrieved_count": len(all_studies),
        "page_count": page_number,
        "complete": (
            error_message is None
            and not bool(next_token)
        ),
        "error": error_message,
        "studies": all_studies,
        "raw_pages": raw_pages
    }


def save_snapshot(snapshot):

    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(timezone.utc)

    filename = (
        "clinicaltrials_snapshot_"
        f"{timestamp.strftime('%Y%m%d_%H%M%S_%f')}Z.json"
    )

    filepath = RAW_DIR / filename

    with open(filepath, "x", encoding="utf-8") as file:

        json.dump(
            snapshot,
            file,
            ensure_ascii=False,
            indent=2
        )

    return filepath


def collect_snapshot(
    indications,
    countries,
    phases,
    start_date,
    end_date
):

    if not indications:
        raise ValueError("Не выбраны заболевания.")

    if not countries:
        raise ValueError("Не выбраны страны.")

    if not phases:
        raise ValueError("Не выбраны клинические фазы.")

    if date.fromisoformat(start_date) > date.fromisoformat(end_date):
        raise ValueError("Некорректный диапазон дат.")

    started_at = datetime.now(timezone.utc)

    unique_studies = {}
    queries = []
    errors = []

    for condition in indications:

        print("\n" + "=" * 50)
        print("Поиск:", condition)

        result = fetch_studies(
            condition=condition,
            countries=countries,
            phases=phases,
            start_date=start_date,
            end_date=end_date
        )

        queries.append(result)

        if result["error"]:

            errors.append({
                "condition": condition,
                "error": result["error"]
            })

        for study in result["studies"]:

            protocol = study.get(
                "protocolSection", {}
            )

            identification = protocol.get(
                "identificationModule", {}
            )

            nct_id = identification.get("nctId")

            if nct_id:
                unique_studies[nct_id] = study

    snapshot = {
        "source": "ClinicalTrials.gov",
        "source_url": BASE_URL,
        "collection_method": "REST API",
        "started_at": started_at.isoformat(),
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "parameters": {
            "indications": indications,
            "countries": countries,
            "phases": phases,
            "start_date": start_date,
            "end_date": end_date
        },

        "complete": (
            not errors
            and all(
                query["complete"]
                for query in queries
            )
        ),

        "study_count": len(unique_studies),

        "queries": queries,
        "errors": errors,

        "studies": list(
            unique_studies.values()
        )
    }

    filepath = save_snapshot(snapshot)

    print("\n" + "=" * 50)
    print("СБОР ДАННЫХ ЗАВЕРШЁН")
    print("Уникальных исследований:", len(unique_studies))
    print("Ошибок:", len(errors))
    print("Полная выгрузка:", snapshot["complete"])
    print("Файл:", filepath)

    return snapshot


if __name__ == "__main__":

    end_date = date.today()

    start_date = end_date - timedelta(
        days=180
    )

    snapshot = collect_snapshot(
        indications=INDICATIONS,
        countries=COUNTRIES,
        phases=PHASES,
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat()
    )

    print("\nПервые 5 исследований:\n")

    for study in snapshot["studies"][:5]:

        identification = study.get(
            "protocolSection", {}
        ).get(
            "identificationModule", {}
        )

        print(
            identification.get("nctId"),
            identification.get("briefTitle")
        )
