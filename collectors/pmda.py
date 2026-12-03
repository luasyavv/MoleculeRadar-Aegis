
import hashlib
import re
import calendar

from datetime import datetime, date, timezone
from urllib.parse import urljoin

import requests

from bs4 import BeautifulSoup


PMDA_URL = (
    "https://www.pmda.go.jp/english/"
    "review-services/reviews/"
    "approved-information/drugs/0001.html"
)


def discover_pmda_events(start_date, end_date):

    start = date.fromisoformat(str(start_date))
    end = date.fromisoformat(str(end_date))

    if start > end:
        raise ValueError("Некорректный диапазон дат")

    retrieved_at = datetime.now(
        timezone.utc
    ).isoformat()

    response = requests.get(
        PMDA_URL,
        timeout=45
    )

    response.raise_for_status()

    soup = BeautifulSoup(
        response.content,
        "html.parser"
    )

    records = []
    raw_records = []
    errors = []

    matched_tables = 0

    for table in soup.find_all("table"):

        header = " ".join(
            table.get_text(" ", strip=True)
            .casefold()
            .split()
        )

        if not (
            "brand name" in header
            and "non-proprietary name" in header
            and "approved in" in header
        ):
            continue

        matched_tables += 1

        for tr in table.find_all("tr"):

            cells = tr.find_all("td")

            if len(cells) < 3:
                continue

            brand = cells[0].get_text(
                " ", strip=True
            )

            molecule = cells[1].get_text(
                " ", strip=True
            )

            approved = cells[2].get_text(
                " ", strip=True
            )

            molecule = " ".join(molecule.split())

            if not molecule or molecule in {"-", "—"}:
                continue

            raw_records.append({
                "brand": brand,
                "molecule": molecule,
                "approved_in": approved
            })

            match = re.search(
                r"([A-Za-z]+)\s+(\d{4})",
                approved
            )

            if not match:

                errors.append({
                    "brand": brand,
                    "reason": "unparsed_date",
                    "value": approved
                })

                continue

            try:

                month_date = datetime.strptime(
                    match.group(0),
                    "%B %Y"
                ).date()

            except ValueError:

                errors.append({
                    "brand": brand,
                    "reason": "invalid_date"
                })

                continue

            month_end = month_date.replace(
                day=calendar.monthrange(
                    month_date.year,
                    month_date.month
                )[1]
            )

            if month_end < start or month_date > end:
                continue

            links = []

            for cell in cells[3:]:

                for link in cell.find_all("a", href=True):

                    links.append(
                        urljoin(PMDA_URL, link["href"])
                    )

            if "partial change" in brand.casefold():

                event_type = "supplement_approval"

            elif "initial approval" in brand.casefold():

                event_type = "marketing_approval"

            else:

                event_type = "approval_reported"

            identity = "|".join([
                molecule.casefold(),
                brand.casefold(),
                month_date.strftime("%Y-%m"),
                event_type
            ])

            registry_id = hashlib.sha256(
                identity.encode("utf-8")
            ).hexdigest()[:20]

            records.append({

                "molecule": molecule,

                "registry": "PMDA",

                "registry_id": registry_id,

                "country": "Japan",

                "country_role":
                    "regulatory_jurisdiction",

                "indication": "",

                "phase": "",

                "modality": "",

                "verification":
                    "official_regulatory_table",

                "source_url":
                    links[0] if links else PMDA_URL,

                "document_urls": links,

                "event_date":
                    month_date.strftime("%Y-%m"),

                "event_date_precision": "month",

                "event_type": event_type,

                "brand_name": brand,

                "sponsor": "",

                "collection_method":
                    "Public HTML table",

                "retrieved_at": retrieved_at
            })

    unique = {
        row["registry_id"]: row
        for row in records
    }

    if matched_tables == 0:

        errors.append({
            "reason": "expected_table_not_found"
        })

    return {

        "source": "PMDA",

        "source_url": PMDA_URL,

        "start_date": start.isoformat(),

        "end_date": end.isoformat(),

        "retrieved_at": retrieved_at,

        "records": list(unique.values()),

        "raw_records": raw_records,

        "complete": False,

        "table_parsed": matched_tables > 0,

        "coverage_note": (
            "Published PMDA review reports; "
            "not a complete approval registry"
        ),

        "errors": errors
    }


if __name__ == "__main__":

    result = discover_pmda_events(
        "2025-01-01",
        "2025-12-31"
    )

    print("Parsed:", result["table_parsed"])
    print("Events:", len(result["records"]))
    print("Errors:", result["errors"])

    for row in result["records"][:10]:

        print(
            row["molecule"],
            row["event_date"],
            row["event_type"]
        )
