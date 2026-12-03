
WEIGHTS = {
    "clinical_evidence": 25,
    "novelty": 20,
    "unmet_need": 20,
    "competitive_advantage": 15,
    "event_significance": 10,
    "commercial_potential": 10
}


CRITERION_NAMES = {
    "clinical_evidence":
        "Клиническая доказательность",

    "novelty":
        "Новизна продукта",

    "unmet_need":
        "Неудовлетворённая медицинская потребность",

    "competitive_advantage":
        "Конкурентные преимущества",

    "event_significance":
        "Значимость недавних событий",

    "commercial_potential":
        "Коммерческий потенциал"
}


def calculate_score(criteria):

    weighted_sum = 0
    known_weight = 0

    details = []

    for criterion, weight in WEIGHTS.items():

        assessment = criteria.get(
            criterion, {}
        )

        score = assessment.get("score")

        if score is not None:

            if (
                not isinstance(score, (int, float))
                or isinstance(score, bool)
                or not 0 <= score <= 100
            ):

                raise ValueError(
                    f"Некорректная оценка: {criterion}"
                )

            if not assessment.get("source_ids"):
                score = None

        if score is not None:

            weighted_sum += score * weight

            known_weight += weight

        details.append({

            "criterion": criterion,

            "name": CRITERION_NAMES[criterion],

            "weight": weight,

            "score": score,

            "reason": assessment.get(
                "reason", "Недостаточно данных"
            ),

            "source_ids": assessment.get(
                "source_ids", []
            )
        })

    score = (
        weighted_sum / known_weight
        if known_weight
        else None
    )

    lower_bound = weighted_sum / 100

    upper_bound = (
        lower_bound + 100 - known_weight
    )

    return {

        "score": (
            round(score, 2)
            if score is not None
            else None
        ),

        "coverage": known_weight,

        "lower_bound": round(
            lower_bound, 2
        ),

        "upper_bound": round(
            upper_bound, 2
        ),

        "criteria": details
    }


if __name__ == "__main__":

    test = {

        "clinical_evidence": {
            "score": 80,
            "source_ids": ["S001"]
        },

        "novelty": {
            "score": 90,
            "source_ids": ["S002"]
        },

        "unmet_need": {
            "score": 85,
            "source_ids": ["S003"]
        }
    }

    print(calculate_score(test))
