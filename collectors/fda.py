
import os
import requests


FDA_URL = "https://api.fda.gov/drug/drugsfda.json"


def search_fda(molecule):

    search = (
        f'openfda.generic_name:"{molecule}" OR '
        f'products.active_ingredients.name:"{molecule}"'
    )

    params = {
        "search": search,
        "limit": 100
    }

    api_key = os.getenv("FDA_API_KEY")

    if api_key:
        params["api_key"] = api_key

    records = []
    skip = 0

    while True:

        params["skip"] = skip

        response = requests.get(
            FDA_URL,
            params=params,
            timeout=30
        )

        if response.status_code == 404:
            break

        response.raise_for_status()

        data = response.json()
        batch = data.get("results", [])

        records.extend(batch)

        total = data.get(
            "meta", {}
        ).get("results", {}).get("total", 0)

        skip += len(batch)

        if not batch or skip >= total:
            break

    return records


def extract_fda_events(records):

    events = []

    for record in records:

        for submission in record.get("submissions", []):

            events.append({
                "application_number": record.get(
                    "application_number"
                ),
                "sponsor": record.get("sponsor_name"),
                "submission_type": submission.get(
                    "submission_type"
                ),
                "submission_number": submission.get(
                    "submission_number"
                ),
                "status": submission.get(
                    "submission_status"
                ),
                "event_date_raw": submission.get(
                    "submission_status_date"
                ),
                "source": "Drugs@FDA",
                "source_url": (
                    "https://www.accessdata.fda.gov/"
                    "scripts/cder/daf/"
                )
            })

    return events


if __name__ == "__main__":

    data = search_fda("atorvastatin")

    print("Найдено записей:", len(data))
    print(extract_fda_events(data)[:5])
