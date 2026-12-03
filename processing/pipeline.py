
import json
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone

from processing.screening import (
    screen_candidates
)

from processing.dossier import (
    build_dossier,
    save_dossier,
    load_expert_data
)

from analytics.scoring import (
    calculate_score,
    WEIGHTS
)

from analytics.decision import (
    screening_decision,
    final_decision
)

from llm.ranking import assess_candidate

from llm.deepseek import analyze_dossier


PROJECT_ROOT = Path(
    __file__
).resolve().parents[1]

RANKING_DIR = (
    PROJECT_ROOT
    / "data"
    / "rankings"
)


def save_ranking(result):

    RANKING_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(timezone.utc)

    filepath = RANKING_DIR / (

        "ranking_"

        + timestamp.strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        + "Z.json"
    )

    with open(
        filepath,
        "x",
        encoding="utf-8"
    ) as file:

        json.dump(

            result,

            file,

            ensure_ascii=False,

            indent=2,

            default=str
        )

    return filepath


def run_intelligent_pipeline(

    candidates,

    evidence,

    max_candidates=10,

    shortlist_size=5,

    dossier_count=3,

    generate_full_analysis=True,

    monitoring_period=None,

    progress_callback=None
):

    started_at = datetime.now(
        timezone.utc
    ).isoformat()

    screened, excluded = screen_candidates(

        candidates,

        evidence,

        max_candidates=max_candidates
    )

    result = {

        "started_at": started_at,

        "monitoring_period":
            monitoring_period,

        "weights": WEIGHTS,

        "settings": {

            "max_candidates":
                max_candidates,

            "shortlist_size":
                shortlist_size,

            "dossier_count":
                dossier_count,

            "generate_full_analysis":
                generate_full_analysis
        },

        "total_candidates":
            len(candidates),

        "passed_screening":
            len(screened),

        "excluded":
            excluded.to_dict("records"),

        "assessments": [],

        "shortlist": [],

        "dossiers": [],

        "errors": []
    }

    if screened.empty:

        result["completed_at"] = (
            datetime.now(timezone.utc).isoformat()
        )

        save_ranking(result)

        return result

    selected = screened[
        screened["selected_for_ai"]
    ]

    result["selected_for_ai"] = len(selected)

    result["not_assessed"] = screened[
        ~screened["selected_for_ai"]
    ]["candidate_key"].tolist()

    dossiers = {}

    assessments = []

    total_steps = (
        len(selected) + dossier_count
    )

    for index, candidate in enumerate(
        selected.to_dict("records")
    ):

        name = candidate["molecule"]

        key = candidate["candidate_key"]

        if progress_callback:

            progress_callback(

                index / max(total_steps, 1),

                f"Оценка продукта: {name}"
            )

        try:

            # Формируем доказательную базу.

            dossier = build_dossier(

                candidate,

                evidence
            )

            dossier["monitoring_period"] = (
                monitoring_period
            )

            # DeepSeek оценивает кандидата.

            assessment = assess_candidate(
                dossier
            )

            # Python рассчитывает рейтинг.

            scoring = calculate_score(
                assessment
            )

            decision = screening_decision(

                assessment,

                scoring
            )

            row = {

                "candidate_key": key,

                "molecule": name,

                "modality": dossier[
                    "passport"
                ].get("modality", "unknown"),

                "novelty_status":
                    assessment["novelty_status"],

                "score":
                    scoring["score"],

                "coverage":
                    scoring["coverage"],

                "lower_bound":
                    scoring["lower_bound"],

                "upper_bound":
                    scoring["upper_bound"],

                "status":
                    decision["status"],

                "recommendation":
                    decision["recommendation"],

                "summary":
                    assessment["summary"],

                "reason":
                    decision["reason"],

                "assessment":
                    assessment,

                "score_details":
                    scoring["criteria"],

                "sources":
                    dossier["sources"]
            }

            assessments.append(row)

            dossier["screening_assessment"] = row

            dossiers[key] = dossier

            result["assessments"] = assessments

        except Exception as error:

            result["errors"].append({

                "candidate_key": key,

                "molecule": name,

                "stage": "screening",

                "error": str(error)
            })

    # Сортировка учитывает неопределенность.
    # Сначала нижняя граница оценки,
    # затем средний балл и полнота данных.

    assessments.sort(

        key=lambda row: (

            row["status"] == "shortlist",

            row["lower_bound"],

            row["score"]
            if row["score"] is not None
            else -1,

            row["coverage"]
        ),

        reverse=True
    )

    result["assessments"] = assessments

    shortlist = [

        row

        for row in assessments

        if row["status"] == "shortlist"

    ][:shortlist_size]

    result["shortlist"] = shortlist

    # Формируем углубленные досье
    # только по подходящим продуктам.

    for index, row in enumerate(
        shortlist[:dossier_count]
    ):

        key = row["candidate_key"]

        dossier = dossiers[key]

        if progress_callback:

            progress_callback(

                (
                    len(selected) + index
                ) / max(total_steps, 1),

                "Формирование досье: "
                + row["molecule"]
            )

        # Экспертные сведения
        # для окончательной рекомендации.

        expert = load_expert_data(key)

        if not dossier.get("recommendation"):

            dossier["recommendation"] = (
                final_decision(
                    expert.get("decision_inputs", {})
                )
            )

        # Сохраняем исходное досье,
        # даже если следующий AI-запрос не удастся.

        filepath = save_dossier(dossier)

        if generate_full_analysis:

            try:

                dossier["ai_analysis"] = (
                    analyze_dossier(dossier)
                )

                filepath = save_dossier(
                    dossier
                )

            except Exception as error:

                result["errors"].append({

                    "candidate_key": key,

                    "molecule":
                        row["molecule"],

                    "stage": "full_dossier",

                    "error": str(error)
                })

        result["dossiers"].append({

            "candidate_key": key,

            "molecule": row["molecule"],

            "filepath": str(filepath),

            "ai_completed": bool(
                dossier.get("ai_analysis")
            )
        })

    result["completed_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    filepath = save_ranking(result)

    result["ranking_file"] = str(filepath)

    if progress_callback:

        progress_callback(
            1.0,
            "Интеллектуальный анализ завершен."
        )

    return result


def load_latest_ranking():

    files = sorted(

        RANKING_DIR.glob(
            "ranking_*.json"
        ),

        reverse=True
    )

    for filepath in files:

        try:

            with open(
                filepath,
                encoding="utf-8"
            ) as file:

                result = json.load(file)

            if (
                isinstance(result, dict)
                and "shortlist" in result
                and "assessments" in result
            ):

                result["ranking_file"] = str(
                    filepath
                )

                return result

        except (OSError, ValueError):

            continue

    return {}
