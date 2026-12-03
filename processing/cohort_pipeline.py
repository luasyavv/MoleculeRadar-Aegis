
import json
import hashlib

from pathlib import Path

from datetime import datetime, timezone

from collectors.cohort_search import (
    collect_cohort_evidence
)

from llm.cohort_analysis import (
    analyze_cohort
)
from collectors.rwe import collect_rwe


PROJECT_ROOT = Path(
    __file__
).resolve().parents[1]


REPORT_DIR = (

    PROJECT_ROOT

    / "data"

    / "cohort_reports"
)


CACHE_HOURS = 24


def report_path(disease, molecule, limit):

    identity = (

        "v1|"

        + disease.casefold().strip()

        + "|"

        + molecule.casefold().strip()

        + "|"

        + str(limit)
    )

    key = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()[:20]

    return REPORT_DIR / f"{key}.json"


def load_cached_report(filepath):

    if not filepath.exists():
        return None

    try:

        with open(

            filepath,

            encoding="utf-8"

        ) as file:

            result = json.load(file)

        created = datetime.fromisoformat(
            result["created_at"]
        )

        age_hours = (

            datetime.now(timezone.utc)

            - created

        ).total_seconds() / 3600

        if 0 <= age_hours < CACHE_HOURS:

            result["from_cache"] = True

            return result

    except (

        OSError,

        ValueError,

        KeyError,

        TypeError
    ):

        pass

    return None


def run_cohort_pipeline(

    disease,

    molecule="",

    force_refresh=False,

    limit_per_query=6
):

    REPORT_DIR.mkdir(

        parents=True,

        exist_ok=True
    )

    filepath = report_path(

        disease,

        molecule,

        limit_per_query
    )

    if not force_refresh:

        cached = load_cached_report(
            filepath
        )

        if cached:

            return cached

    evidence = collect_cohort_evidence(

        disease=disease,

        molecule=molecule,

        limit_per_query=limit_per_query
    )


    rwe = collect_rwe(
        disease=disease,
        limit_per_registry=2,
        max_registries=6
    )

    combined_sources = []
    seen = set()

    for item in evidence["sources"] + rwe["sources"]:

        identity = (
            item.get("pmid")
            or item.get("doi")
            or item.get("source_url")
        )

        if identity in seen:
            continue

        seen.add(identity)

        combined_sources.append(item)

    analysis = analyze_cohort(
        disease=disease,
        molecule=molecule,
        sources=combined_sources
    )


    result = {

        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "from_cache": False,

        "disease": disease,

        "molecule": molecule,

        "market": "Russia",

        "analysis": analysis,

        "sources": combined_sources,
        "rwe_audit": rwe["audit"],
        "rwe_registries": rwe["registries"],

        "audit": evidence["audit"]
    }

    # Сохраняем историческую версию.

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    archive_path = (

        REPORT_DIR

        / f"{filepath.stem}_{timestamp}.json"
    )

    for path in [filepath, archive_path]:

        with open(

            path,

            "w",

            encoding="utf-8"

        ) as file:

            json.dump(

                result,

                file,

                ensure_ascii=False,

                indent=2,

                allow_nan=False
            )

    return result

def load_candidate_cohort_report(molecule):

    target = molecule.strip().casefold()

    if not target:
        return {}

    files = sorted(
        REPORT_DIR.glob("*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True
    )

    for filepath in files:

        try:

            with open(
                filepath,
                encoding="utf-8"
            ) as file:

                report = json.load(file)

            name = str(
                report.get("molecule") or ""
            ).strip().casefold()

            if name == target and report.get("analysis"):

                return report

        except (OSError, ValueError, TypeError):

            continue

    return {}