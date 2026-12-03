
from pathlib import Path
from datetime import date, datetime, timezone

import calendar
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_PATH = (
    ROOT / "data" / "registries" / "external_events.csv"
)

COLUMNS = [
    "molecule",
    "registry",
    "registry_id",
    "country",
    "country_role",
    "indication",
    "phase",
    "modality",
    "event_date",
    "event_type",
    "sponsor",
    "source_url",
    "verification"
]


def date_bounds(value):

    if len(value) == 7:

        first = date.fromisoformat(value + "-01")

        last = first.replace(
            day=calendar.monthrange(
                first.year, first.month
            )[1]
        )

        return first, last, "month"

    day = date.fromisoformat(value)

    return day, day, "day"


def load_external_events(
    start_date,
    end_date,
    filepath=DEFAULT_PATH
):

    start = date.fromisoformat(str(start_date))
    end = date.fromisoformat(str(end_date))

    if start > end:
        raise ValueError("Некорректный диапазон дат")

    filepath = Path(filepath)

    retrieved_at = datetime.now(
        timezone.utc
    ).isoformat()

    result = {
        "source": "External registries",
        "retrieved_at": retrieved_at,
        "complete": False,
        "records": [],
        "errors": []
    }

    if not filepath.exists():

        result["errors"].append({
            "reason": "file_not_found"
        })

        return result

    df = pd.read_csv(
        filepath,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig"
    )

    missing = set(COLUMNS) - set(df.columns)

    if missing:
        raise ValueError(
            "Отсутствуют колонки: "
            + ", ".join(sorted(missing))
        )

    records = []

    for i, row in enumerate(df.to_dict("records")):

        row = {
            k: v.strip()
            for k, v in row.items()
        }

        required = [
            "molecule",
            "registry",
            "registry_id",
            "country",
            "event_date",
            "event_type",
            "source_url"
        ]

        if any(not row.get(k) for k in required):

            result["errors"].append({
                "row": i + 2,
                "reason": "required_field_missing"
            })

            continue

        try:

            first, last, precision = date_bounds(
                row["event_date"]
            )

        except ValueError:

            result["errors"].append({
                "row": i + 2,
                "reason": "invalid_date"
            })

            continue

        if last < start or first > end:
            continue

        if not row["source_url"].startswith(
            ("https://", "http://")
        ):

            result["errors"].append({
                "row": i + 2,
                "reason": "invalid_source_url"
            })

            continue

        row["event_date_precision"] = precision

        row["collection_method"] = "Manual import"

        row["retrieved_at"] = retrieved_at

        records.append(row)

    unique = {
        (
            row["registry"],
            row["registry_id"],
            row["event_date"],
            row["event_type"],
            row["molecule"].casefold()
        ): row
        for row in records
    }

    result["records"] = list(unique.values())

    result["imported_count"] = len(unique)

    return result
