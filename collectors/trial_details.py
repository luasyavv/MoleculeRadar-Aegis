
import json
import re

from pathlib import Path

from collectors.clinicaltrials import (
    create_session
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw"

BASE_URL = "https://clinicaltrials.gov/api/v2/studies"


def find_saved_study(nct_id):

    snapshots = sorted(
        RAW_DIR.glob(
            "clinicaltrials_snapshot_*.json"
        ),
        reverse=True
    )

    for filepath in snapshots:

        try:

            with open(
                filepath,
                encoding="utf-8"
            ) as file:

                snapshot = json.load(file)

            for study in snapshot.get("studies", []):

                identification = study.get(
                    "protocolSection", {}
                ).get(
                    "identificationModule", {}
                )

                if identification.get("nctId") == nct_id:

                    return {
                        "study": study,
                        "retrieved_at": snapshot.get(
                            "retrieved_at"
                        ),
                        "snapshot_file": filepath.name
                    }

        except (OSError, ValueError):
            continue

    return None


def get_trial_details(nct_id):

    if not re.fullmatch(r"NCT\d{8}", nct_id):

        raise ValueError(
            "Некорректный NCT ID"
        )

    saved = find_saved_study(nct_id)

    if saved:

        study = saved["study"]

        retrieved_at = saved["retrieved_at"]

        snapshot_file = saved["snapshot_file"]

    else:

        from datetime import datetime, timezone

        with create_session() as session:

            response = session.get(
                f"{BASE_URL}/{nct_id}",
                timeout=40
            )

            response.raise_for_status()

            study = response.json()

        retrieved_at = datetime.now(
            timezone.utc
        ).isoformat()

        snapshot_file = None

    protocol = study.get("protocolSection", {})

    results = study.get("resultsSection", {})

    return {

        "nct_id": nct_id,

        "title": protocol.get(
            "identificationModule", {}
        ).get("briefTitle"),

        "status": protocol.get(
            "statusModule", {}
        ),

        "description": protocol.get(
            "descriptionModule", {}
        ),

        "design": protocol.get(
            "designModule", {}
        ),

        "arms_and_interventions": protocol.get(
            "armsInterventionsModule", {}
        ),

        "eligibility": protocol.get(
            "eligibilityModule", {}
        ),

        "outcomes": protocol.get(
            "outcomesModule", {}
        ),

        "has_results": bool(results),

        "participant_flow": results.get(
            "participantFlowModule"
        ),

        "baseline_characteristics": results.get(
            "baselineCharacteristicsModule"
        ),

        "outcome_results": results.get(
            "outcomeMeasuresModule"
        ),

        "adverse_events": results.get(
            "adverseEventsModule"
        ),

        "source_url": (
            f"https://clinicaltrials.gov/study/{nct_id}"
        ),

        "retrieved_at": retrieved_at,

        "snapshot_file": snapshot_file
    }


if __name__ == "__main__":

    result = get_trial_details("NCT06953960")

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        )
    )
