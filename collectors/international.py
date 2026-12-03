
import json
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

from collectors.fda_events import discover_fda_events
from collectors.pmda import discover_pmda_events
from collectors.external_events import load_external_events


ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"

SOURCES = {
    "Drugs@FDA": discover_fda_events,
    "PMDA": discover_pmda_events,
    "External registries": load_external_events
}


def run_international_monitoring(
    start_date,
    end_date,
    sources=None
):

    if sources is None:
        sources = list(SOURCES)

    unknown = set(sources) - set(SOURCES)

    if unknown:
        raise ValueError(
            f"Неизвестные источники: {unknown}"
        )

    started_at = datetime.now(
        timezone.utc
    ).isoformat()

    def collect(name):

        try:

            result = SOURCES[name](
                start_date,
                end_date
            )

            return name, result

        except Exception as error:

            return name, {
                "source": name,
                "complete": False,
                "records": [],
                "failed": True,
                "errors": [{
                    "error_type": type(error).__name__
                }]
            }

    with ThreadPoolExecutor(
        max_workers=3
    ) as executor:

        results = list(
            executor.map(collect, sources)
        )

    records = []
    audit = []
    raw_results = {}

    for name, result in results:

        source_records = result.get(
            "records", []
        )

        records.extend(source_records)

        errors = result.get("errors", [])

        if result.get("failed"):

            status = "error"

        elif errors:

            status = "partial_or_error"

        elif result.get("complete"):

            status = "complete"

        elif source_records:

            status = "limited_coverage"

        else:

            status = "empty_or_not_imported"

        audit.append({

            "source": name,

            "status": status,

            "records": len(source_records),

            "complete": result.get("complete", False),

            "errors": json.dumps(
                errors,
                ensure_ascii=False
            )
        })

        raw_results[name] = result

    df = pd.DataFrame(records)

    if not df.empty:

        df["candidate_key"] = (
            df["molecule"]
            .astype(str)
            .str.strip()
            .str.casefold()
        )

        df = df.drop_duplicates(
            subset=[
                "registry",
                "registry_id",
                "candidate_key",
                "event_date",
                "event_type"
            ]
        )

    snapshot = {

        "schema_version": "1.0",

        "started_at": started_at,

        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "start_date": str(start_date),

        "end_date": str(end_date),

        "requested_sources": list(sources),

        "record_count": len(df),

        "audit": audit,

        "records": json.loads(
            df.to_json(
                orient="records",
                force_ascii=False
            )
        ),

        "raw_results": raw_results
    }

    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    filepath = (
        RAW_DIR
        / f"international_snapshot_{timestamp}.json"
    )

    with open(
        filepath,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            snapshot,
            file,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        )

    snapshot["snapshot_file"] = str(filepath)

    return df, pd.DataFrame(audit), snapshot


if __name__ == "__main__":

    records, audit, snapshot = (
        run_international_monitoring(
            "2025-01-01",
            "2025-12-31"
        )
    )

    print(audit.to_string(index=False))

    print("Records:", len(records))

    print(snapshot["snapshot_file"])

    if not records.empty:

        print(
            records[[
                "molecule",
                "registry",
                "country",
                "event_date",
                "event_type"
            ]].head(15).to_string(index=False)
        )
