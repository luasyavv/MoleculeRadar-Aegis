
NOVEL_STATUSES = {

    "novel_candidate",

    "recent_innovative_product"
}


EXCLUDED_STATUSES = {

    "existing_product",

    "known_combination",

    "repurposing_candidate"
}


def screening_decision(
    assessment,
    score_result
):

    novelty = assessment.get(
        "novelty_status", "unknown"
    )

    score = score_result.get("score")

    coverage = score_result.get(
        "coverage", 0
    )

    if novelty in EXCLUDED_STATUSES:

        return {

            "status": "excluded",

            "recommendation": "отклонить",

            "reason": (
                "Не соответствует критерию "
                "финального отбора нового продукта."
            )
        }

    if novelty not in NOVEL_STATUSES:

        return {

            "status": "needs_review",

            "recommendation": "наблюдать",

            "reason": (
                "Новизна продукта "
                "требует подтверждения."
            )
        }

    clinical_score = assessment.get(
        "clinical_evidence", {}
    ).get("score")

    novelty_score = assessment.get(
        "novelty", {}
    ).get("score")

    if (
        score is None
        or coverage < 60
        or clinical_score is None
        or novelty_score is None
    ):

        return {

            "status": "needs_review",

            "recommendation": "наблюдать",

            "reason": (
                "Недостаточная полнота "
                "доказательной базы."
            )
        }

    if score >= 65:

        return {

            "status": "shortlist",

            "recommendation": "наблюдать",

            "reason": (
                "Рекомендовано углубленное досье. "
                "Необходима патентная, технологическая "
                "и экономическая экспертиза."
            )
        }

    return {

        "status": "low_priority",

        "recommendation": "наблюдать",

        "reason": (
            "Недостаточная подтвержденная "
            "привлекательность для "
            "приоритетного досье."
        )
    }


def final_decision(expert):

    """
    Финальное правило применяется только
    к явно подтвержденным экспертным оценкам.

    Неизвестные значения не трактуются как False.
    """

    if expert.get("novelty_confirmed") is False:

        return {

            "category": "отклонить",

            "reason":
                "Не выполнен критерий новизны.",

            "next_step":
                "Исключить из финального отбора."
        }

    if expert.get("fatal_risk") is True:

        return {

            "category": "отклонить",

            "reason":
                "Выявлен подтвержденный критический риск.",

            "next_step":
                "Документировать основания исключения."
        }

    required = [

        "novelty_confirmed",

        "clinical_potential_confirmed",

        "patent_access_confirmed",

        "economic_potential_confirmed"
    ]

    ready = all(
        expert.get(field) is True
        for field in required
    )

    if ready:

        if expert.get(
            "own_development_feasible"
        ) is True:

            return {

                "category": "разрабатывать",

                "reason":
                    "Основные экспертные критерии выполнены.",

                "next_step":
                    "Подготовить план разработки и инвестиций."
            }

        if expert.get(
            "licensing_feasible"
        ) is True:

            return {

                "category": "лицензировать",

                "reason":
                    "Подтверждена возможность лицензирования.",

                "next_step":
                    "Уточнить условия сделки и трансфера."
            }

    return {

        "category": "наблюдать",

        "reason":
            "Недостаточно подтвержденных сведений "
            "для инвестиционного решения.",

        "next_step":
            "Заполнить пробелы экспертной оценки."
    }
