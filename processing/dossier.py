
import json
import re
import pandas as pd

from processing.market_context import (
    build_market_context
)

from processing.market_context import (
    build_market_context
)

from analytics.economic_storage import (
    load_economic_model
)
from pathlib import Path
from datetime import datetime, timezone

from processing.enrichment import enrich_molecule

from collectors.trial_details import get_trial_details

from analytics.economic_storage import (
    load_economic_model
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DOSSIER_DIR = PROJECT_ROOT / "data" / "dossiers"
EXPERT_DIR = PROJECT_ROOT / "data" / "expert"
ENRICHED_DIR = PROJECT_ROOT / "data" / "enriched"


def safe_name(name):

    return re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        name
    ).strip("_").lower()


def load_expert_data(candidate_key):

    filepath = EXPERT_DIR / "candidate_assessments.json"

    if not filepath.exists():
        return {}

    with open(filepath, encoding="utf-8") as file:

        data = json.load(file)

    return data.get(candidate_key, {})


def load_saved_enrichment(name):

    if not ENRICHED_DIR.exists():
        return None

    for filepath in sorted(
        ENRICHED_DIR.glob("*.json"),
        reverse=True
    ):

        try:

            with open(filepath, encoding="utf-8") as file:

                data = json.load(file)

            if (
                data.get("molecule", "").strip().casefold()
                == name.strip().casefold()
            ):
                return data

        except (OSError, ValueError):
            continue

    return None


def build_dossier(
    candidate,
    evidence,
    enrichment=None
):

    name = candidate["molecule"]
    key = candidate["candidate_key"]

    if enrichment is None:
        enrichment = enrich_molecule(name)

        from processing.enrichment import save_enrichment

        save_enrichment(enrichment)

    expert = load_expert_data(key)

    sources = []
    source_counter = 0

    def add_source(
        source_type,
        source_url,
        content
    ):

        nonlocal source_counter

        source_counter += 1

        source_id = f"S{source_counter:03d}"

        sources.append({
            "source_id": source_id,
            "source_type": source_type,
            "source_url": source_url,
            "content": content
        })

        return source_id

    selected = evidence[
        evidence["candidate_key"] == key
    ]

    records = selected.to_dict("records")

    clinical_records = []


    clinical_records = []

    details_count = 0

    for record in records:

        record = record.copy()

        if (
            record.get("registry") == "ClinicalTrials.gov"
            and details_count < 10
        ):

            nct_id = record.get("registry_id")

            if nct_id:

                try:

                    record["trial_details"] = (
                        get_trial_details(nct_id)
                    )

                    details_count += 1

                except Exception as error:

                    record["details_error"] = (
                        str(error)
                    )

        record["source_id"] = add_source(
            record.get("registry", "Unknown"),
            record.get("source_url", ""),
            record.copy()
        )

        clinical_records.append(record)

    chemistry = enrichment.get("chemistry", {})

    for source_name, result in chemistry.items():

        data = result.get("data")

        if data:

            add_source(
                source_name,
                data.get("source_url", ""),
                data
            )

    publications = []

    for article in enrichment.get(
        "publications", []
    )[:20]:

        item = article.copy()

        item["abstract"] = str(
            item.get("abstract") or ""
        )[:8000]

        item["source_id"] = add_source(
            item.get("source", "Publication"),
            item.get("source_url", ""),
            item.copy()
        )

        publications.append(item)

    regulatory = enrichment.get(
        "regulatory", {}
    )

    for source_name, result in regulatory.items():

        for record in (
            result.get("data") or []
        ):

            add_source(
                source_name,
                "https://www.accessdata.fda.gov/"
                "scripts/cder/daf/",
                record
            )

    for item in expert.get("sources", []):

        if item.get("source_url"):

            add_source(
                item.get("source_type", "Expert"),
                item["source_url"],
                item.get("content", "")
            )

    dossier = {
        "schema_version": "1.0",

        "candidate_key": key,

        "molecule": name,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "passport": {
            "modality": enrichment.get(
                "modality", "unknown"
            ),
            "countries": candidate.get(
                "countries", []
            ),
            "conditions": candidate.get(
                "conditions", []
            ),
            "phases": candidate.get(
                "phases", []
            ),
            "registries": candidate.get(
                "registries", []
            )
        },

        "registry_records": clinical_records,

        "chemistry": chemistry,

        "regulatory": regulatory,

        "publications": publications,

        "patents": expert.get("patents"),

        "manufacturing": expert.get(
            "manufacturing"
        ),

        "economics": expert.get("economics"),

        "recommendation": expert.get(
            "recommendation"
        ),

        "sources": sources,

        "ai_analysis": None
    }

    saved_economics = load_economic_model(
        dossier["candidate_key"]
    )

    if saved_economics is not None:

        dossier["economics"] = saved_economics
        dossier["market_context"] = build_market_context(
            dossier["molecule"]
        )

        saved_economics = load_economic_model(
            dossier["candidate_key"]
        )

        if saved_economics is not None:
            dossier["economics"] = saved_economics
    return dossier


def save_dossier(dossier):

    DOSSIER_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    key = safe_name(
        dossier["candidate_key"]
    )

    timestamp = datetime.now(timezone.utc)

    filepath = DOSSIER_DIR / (
        f"{key}_"
        f"{timestamp.strftime('%Y%m%d_%H%M%S_%f')}Z.json"
    )

    with open(filepath, "x", encoding="utf-8") as file:

        json.dump(
            dossier,
            file,
            ensure_ascii=False,
            indent=2,
            default=str
        )

    return filepath


def load_dossiers():

    if not DOSSIER_DIR.exists():
        return []

    dossiers = []

    for filepath in sorted(
        DOSSIER_DIR.glob("*.json"),
        reverse=True
    ):

        try:

            with open(filepath, encoding="utf-8") as file:

                dossier = json.load(file)

            dossiers.append(dossier)

        except (OSError, ValueError):

            continue

    return dossiers
