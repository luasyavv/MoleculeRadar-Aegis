
import pandas as pd

from processing.candidates import normalize_name


def unify_candidates(clinical, asian):

    rows = []

    for row in clinical.to_dict("records"):

        rows.append({
            "candidate_key": normalize_name(
                row["molecule"]
            ),
            "molecule": row["molecule"],
            "registry": "ClinicalTrials.gov",
            "registry_id": row["nct_id"],
            "countries": row.get("countries", []),
            "conditions": row.get("conditions", []),
            "phases": row.get("phases", []),
            "role": row.get("role", "needs_review"),
            "verification": "registry_api",
            "modality": row.get("modality", "unknown"),
            "source_url": row.get("source_url", ""),
            "event_date": row.get("last_update", ""),
            "event_type": "trial_record_updated",
            "sponsor": row.get("sponsor", ""),
            "collection_method": "REST API",
            "intervention_type": row.get(
                "intervention_type", ""
            )
        })

    for row in asian.to_dict("records"):

        rows.append({
            "candidate_key": normalize_name(
                row["molecule"]
            ),
            "molecule": row["molecule"],
            "registry": row.get("registry", ""),
            "registry_id": row.get("registry_id", ""),
            "countries": [
                row.get("country") or "Unknown"
            ],
            "conditions": [
                row["indication"]
            ] if row.get("indication") else [],
            "phases": [
                row["phase"]
            ] if row.get("phase") else [],
            "role": "needs_review",
            "verification": row.get(
                "verification", "unknown"
            ),
            "modality": row.get(
                "modality"
            ) or "unknown",
            "source_url": row.get("source_url", ""),
            "event_date": row.get("event_date", ""),
            "event_type": row.get("event_type", ""),
            "sponsor": row.get("sponsor", ""),
            "collection_method": row.get(
                "collection_method"
            ) or "manual_import",
            "intervention_type": row.get(
                "intervention_type", ""
            )
        })

    if not rows:

        return pd.DataFrame(), pd.DataFrame()

    evidence = pd.DataFrame(rows)

    evidence = evidence.drop_duplicates(
        subset=[
            "candidate_key",
            "registry",
            "registry_id",
            "event_date",
            "event_type"
        ]
    )

    candidates = []

    for key, group in evidence.groupby(
        "candidate_key"
    ):

        if not key:
            continue

        modalities = sorted({
            str(value).strip().lower()
            for value in group["modality"]
            if value and str(value).lower() != "unknown"
        })

        if len(modalities) == 1:

            modality = modalities[0]

        elif len(modalities) > 1:

            modality = "needs_review"

        else:

            modality = "unknown"

        candidates.append({

            "candidate_key": key,

            "molecule": group.iloc[0]["molecule"],

            "registry_records": len(group),

            "registries": sorted(
                set(group["registry"])
            ),

            "countries": sorted({
                country
                for countries in group["countries"]
                for country in countries
                if country
            }),

            "conditions": sorted({
                condition
                for conditions in group["conditions"]
                for condition in conditions
                if condition
            }),

            "phases": sorted({
                phase
                for phases in group["phases"]
                for phase in phases
                if phase
            }),

            "verification": sorted(
                set(group["verification"])
            ),

            "sponsors": sorted({
                sponsor
                for sponsor in group["sponsor"]
                if sponsor
            }),

            "modality": modality
        })

    candidates = pd.DataFrame(candidates)

    if not candidates.empty:

        candidates = candidates.sort_values(
            "registry_records",
            ascending=False
        ).reset_index(drop=True)

    return candidates, evidence
