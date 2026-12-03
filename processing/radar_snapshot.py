
import json
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"


def to_records(data):

    if data is None:
        return []

    if isinstance(data, pd.DataFrame):

        return json.loads(
            data.to_json(
                orient="records",
                force_ascii=False,
                date_format="iso"
            )
        )

    if isinstance(data, list):
        return data

    raise TypeError("Unsupported data format")


def save_radar_snapshot(
    candidates,
    evidence,
    metadata=None
):

    candidate_records = to_records(candidates)

    evidence_records = to_records(evidence)

    registries = sorted({
        str(row["registry"])
        for row in evidence_records
        if row.get("registry")
    })

    now = datetime.now(timezone.utc)

    snapshot = {
        "schema_version": "2.0",
        "snapshot_type": "unified_radar",
        "retrieved_at": now.isoformat(),
        "requested_sources": registries,
        "candidate_count": len(candidate_records),
        "record_count": len(evidence_records),
        "candidates": candidate_records,
        "records": evidence_records,
        "metadata": metadata or {},
        "audit": []
    }

    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    path = RAW_DIR / (
        "radar_snapshot_"
        + now.strftime("%Y%m%d_%H%M%S_%f")
        + ".json"
    )

    with path.open(
        "w", encoding="utf-8"
    ) as file:

        json.dump(
            snapshot,
            file,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        )

    return path


def list_radar_snapshots():

    return sorted(
        RAW_DIR.glob("radar_snapshot_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )
