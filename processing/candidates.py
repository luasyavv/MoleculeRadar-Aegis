
import re
import pandas as pd


def normalize_name(name):
    name = re.sub(
        r"^(drug|biological):\s*", "", name,
        flags=re.IGNORECASE
    )
    return " ".join(name.lower().split())


def extract_candidates(studies):

    rows = []

    for study in studies:

        protocol = study.get("protocolSection", {})
        identification = protocol.get("identificationModule", {})
        design = protocol.get("designModule", {})
        status = protocol.get("statusModule", {})
        arms = protocol.get("armsInterventionsModule", {})
        locations = protocol.get("contactsLocationsModule", {})
        conditions = protocol.get("conditionsModule", {})
        sponsors = protocol.get("sponsorCollaboratorsModule", {})

        nct_id = identification.get("nctId")

        groups = {
            group["label"]: group.get("type", "UNKNOWN")
            for group in arms.get("armGroups", [])
            if "label" in group
        }

        countries = sorted({
            loc["country"]
            for loc in locations.get("locations", [])
            if loc.get("country")
        })

        for intervention in arms.get("interventions", []):

            intervention_type = intervention.get(
                "type", "UNKNOWN"
            )

            if intervention_type not in {
                "DRUG",
                "BIOLOGICAL",
                "GENETIC",
                "COMBINATION_PRODUCT",
                "OTHER"
            }:
                continue

            name = intervention.get("name", "").strip()

            if not name or "placebo" in name.lower():
                continue

            roles = {
                groups.get(label, "UNKNOWN")
                for label in intervention.get("armGroupLabels", [])
            }

            if roles and roles.issubset({
                "ACTIVE_COMPARATOR",
                "PLACEBO_COMPARATOR",
                "SHAM_COMPARATOR",
                "NO_INTERVENTION"
            }):
                continue

            role = (
                "experimental"
                if "EXPERIMENTAL" in roles
                else "needs_review"
            )

            if "EXPERIMENTAL" in roles and "ACTIVE_COMPARATOR" in roles:
                role = "needs_review"

            rows.append({
                "candidate_key": normalize_name(name),
                "molecule": name,
                "aliases": intervention.get("otherNames", []),
                "nct_id": nct_id,
                "title": identification.get("briefTitle"),
                "conditions": conditions.get("conditions", []),
                "phases": design.get("phases", []),
                "countries": countries,
                "role": role,
                "modality": "unknown",
                "status": status.get("overallStatus"),
                "sponsor": sponsors.get(
                    "leadSponsor", {}
                ).get("name"),
                "last_update": status.get(
                    "lastUpdatePostDateStruct", {}
                ).get("date"),
                "has_results": study.get("hasResults", False),
                "source": "ClinicalTrials.gov",
                "source_url": (
                    f"https://clinicaltrials.gov/study/{nct_id}"
                )
            })

    return pd.DataFrame(rows)


def aggregate_candidates(interventions):

    if interventions.empty:
        return pd.DataFrame()

    interventions = interventions.drop_duplicates(
        subset=["candidate_key", "nct_id"]
    )

    candidates = []

    for key, group in interventions.groupby("candidate_key"):

        candidates.append({
            "candidate_key": key,
            "molecule": group.iloc[0]["molecule"],
            "trial_count": group["nct_id"].nunique(),
            "trial_ids": sorted(
                set(group["nct_id"].dropna())
            ),
            "countries": sorted({
                country
                for countries in group["countries"]
                for country in countries
            }),
            "conditions": sorted({
                condition
                for conditions in group["conditions"]
                for condition in conditions
            }),
            "phases": sorted({
                phase
                for phases in group["phases"]
                for phase in phases
            }),
            "studies_with_results": int(
                group["has_results"].sum()
            ),
            "modality": "unknown"
        })

    return pd.DataFrame(candidates).sort_values(
        "trial_count", ascending=False
    )
