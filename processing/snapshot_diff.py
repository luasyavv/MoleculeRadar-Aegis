
import json
import pandas as pd

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"


COMPARE_FIELDS = [
    "phase",
    "phases",
    "status",
    "event_type",
    "event_date",
    "indication",
    "conditions",
    "countries",
    "sponsor",
    "submission_status",
    "has_results",
    "modality"
]


def list_snapshots():

    return sorted(
        RAW_DIR.glob("radar_snapshot_*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True
    )


def read_snapshot(path):

    with open(path, encoding="utf-8") as file:

        return json.load(file)


def canonical(value):

    if isinstance(value, list):

        value = sorted(
            value,
            key=lambda x: str(x)
        )

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False
    )


def record_key(record):

    return (
        str(record.get("registry") or ""),
        str(record.get("registry_id") or ""),
        str(record.get("molecule") or "")
        .strip()
        .casefold()
    )


def compare_snapshots(old, new):

    old_sources = set(
        old.get("requested_sources", [])
    )

    new_sources = set(
        new.get("requested_sources", [])
    )

    common_sources = old_sources & new_sources

    def include_record(row):

        return (
            row.get("registry") in common_sources
            or (
                "External registries" in common_sources
                and row.get("collection_method")
                == "Manual import"
            )
        )

    old_records = {
        record_key(row): row
        for row in old.get("records", [])
        if include_record(row)
    }

    new_records = {
        record_key(row): row
        for row in new.get("records", [])
        if include_record(row)
    }

    changes = []

    for key in sorted(
        old_records.keys() | new_records.keys()
    ):

        before = old_records.get(key)

        after = new_records.get(key)

        if before is None:

            changes.append({
                "molecule": after.get("molecule"),
                "registry": after.get("registry"),
                "registry_id": after.get("registry_id"),
                "change_type": "Новая запись в срезе",
                "field": "",
                "old_value": "",
                "new_value": after.get("event_type"),
                "event_date": after.get("event_date"),
                "source_url": after.get("source_url")
            })

            continue

        if after is None:

            changes.append({
                "molecule": before.get("molecule"),
                "registry": before.get("registry"),
                "registry_id": before.get("registry_id"),
                "change_type":
                    "Отсутствует в новом срезе",
                "field": "",
                "old_value": before.get("event_type"),
                "new_value": "",
                "event_date": before.get("event_date"),
                "source_url": before.get("source_url")
            })

            continue

        for field in COMPARE_FIELDS:

            a = before.get(field)
            b = after.get(field)

            if canonical(a) != canonical(b):

                changes.append({
                    "molecule": after.get("molecule"),
                    "registry": after.get("registry"),
                    "registry_id": after.get("registry_id"),
                    "change_type": "Изменение записи",
                    "field": field,
                    "old_value": canonical(a),
                    "new_value": canonical(b),
                    "event_date": after.get("event_date"),
                    "source_url": after.get("source_url")
                })

    comparable_period = (
        bool(old.get("start_date"))
        and bool(old.get("end_date"))
        and old.get("start_date") == new.get("start_date")
        and old.get("end_date") == new.get("end_date")
    )

    comparable_sources = (
        old_sources == new_sources
    )

    coverage_warning = any(
        not snapshot.get("audit")
        or any(
            not row.get("complete", False)
            for row in snapshot["audit"]
        )
        for snapshot in [old, new]
    )

    columns = [
        "molecule",
        "registry",
        "registry_id",
        "change_type",
        "field",
        "old_value",
        "new_value",
        "event_date",
        "source_url"
    ]

    return {
        "changes": pd.DataFrame(
            changes,
            columns=columns
        ),

        "metadata": {
            "old_retrieved_at":
                old.get("retrieved_at"),

            "new_retrieved_at":
                new.get("retrieved_at"),

            "comparable_period":
                comparable_period,

            "comparable_sources":
                comparable_sources,

            "common_sources":
                sorted(common_sources),

            "coverage_warning":
                coverage_warning,

            "old_records":
                len(old_records),

            "new_records":
                len(new_records)
        }
    }


if __name__ == "__main__":

    snapshots = list_snapshots()

    print("Сохраненных срезов:", len(snapshots))

    for path in snapshots:

        print(path.name)

    if len(snapshots) >= 2:

        result = compare_snapshots(
            read_snapshot(snapshots[1]),
            read_snapshot(snapshots[0])
        )

        print(result["metadata"])

        print(
            result["changes"].to_string(index=False)
        )

    print("OK")
