
import math


CLINICAL_WEIGHTS = {
    "clinical_evidence": 30,
    "unmet_need": 25,
    "competitive_advantage": 20,
    "novelty": 15,
    "safety": 10
}

COMMERCIAL_WEIGHTS = {
    "commercial_potential": 30,
    "patent_access": 25,
    "manufacturing_feasibility": 20,
    "competition": 15,
    "regulatory_feasibility": 10
}

LABELS = {
    "clinical_evidence": "Доказательность",
    "unmet_need": "Медицинская потребность",
    "competitive_advantage": "Клиническое преимущество",
    "novelty": "Новизна",
    "safety": "Безопасность",
    "commercial_potential": "Рыночный потенциал",
    "patent_access": "Патентная доступность",
    "manufacturing_feasibility": "Производство",
    "competition": "Конкурентное окружение",
    "regulatory_feasibility": "Регуляторная реализуемость"
}


def calculate_dimension(criteria, weights):

    weighted_sum = 0.0
    known_weight = 0.0

    details = []

    for name, weight in weights.items():

        item = criteria.get(name) or {}

        score = item.get("score")

        references = item.get("source_ids") or []

        known = (
            isinstance(score, (int, float))
            and not isinstance(score, bool)
            and math.isfinite(score)
            and 0 <= score <= 100
            and bool(references)
        )

        if known:

            weighted_sum += score * weight
            known_weight += weight

        details.append({
            "criterion": name,
            "label": LABELS[name],
            "weight": weight,
            "score": score if known else None,
            "source_ids": references if known else [],
            "rationale": item.get("rationale", ""),
            "assessed": known
        })

    total_weight = sum(weights.values())

    score = (
        weighted_sum / known_weight
        if known_weight else None
    )

    return {
        "score": score,
        "coverage": (
            known_weight / total_weight * 100
        ),
        "lower_bound": (
            weighted_sum / total_weight
        ),
        "upper_bound": (
            (
                weighted_sum
                + (total_weight - known_weight) * 100
            ) / total_weight
        ),
        "details": details
    }


def evaluate_portfolio(
    criteria,
    gates=None
):

    gates = gates or {}

    clinical = calculate_dimension(
        criteria,
        CLINICAL_WEIGHTS
    )

    commercial = calculate_dimension(
        criteria,
        COMMERCIAL_WEIGHTS
    )

    clinical_score = clinical["score"]
    commercial_score = commercial["score"]

    critical_checks = [
        "novelty_confirmed",
        "clinical_potential_confirmed",
        "patent_access_confirmed",
        "economic_potential_confirmed"
    ]

    unresolved = [
        item for item in critical_checks
        if gates.get(item) is not True
    ]

    if (
        gates.get("fatal_risk") is True
        or gates.get("novelty_confirmed") is False
        or gates.get("clinical_potential_confirmed") is False
    ):

        decision = "Отклонить"

        rationale = (
            "Выявлено критическое ограничение "
            "или не подтверждена пригодность кандидата."
        )

    elif (
        clinical_score is None
        or commercial_score is None
        or clinical["coverage"] < 70
        or commercial["coverage"] < 70
    ):

        decision = "Наблюдать"

        rationale = (
            "Недостаточная полнота оценки. "
            "Требуется дополнительная экспертиза."
        )

    elif unresolved or gates.get("fatal_risk") is not False:

        decision = "Наблюдать"

        rationale = (
            "Не завершены обязательные проверки "
            "клинического, патентного или "
            "экономического потенциала."
        )

    elif clinical_score >= 70 and commercial_score >= 70:

        if gates.get(
            "own_development_feasible"
        ) is True:

            decision = "Рассмотреть разработку"

            rationale = (
                "Высокая клиническая и коммерческая "
                "оценка, подтверждена предварительная "
                "производственная реализуемость."
            )

        elif gates.get(
            "licensing_feasible"
        ) is True:

            decision = "Рассмотреть лицензирование"

            rationale = (
                "Перспективный кандидат, "
                "доступен лицензионный путь."
            )

        else:

            decision = "Наблюдать"

            rationale = (
                "Требуется определить "
                "стратегию коммерциализации."
            )

    else:

        decision = "Наблюдать"

        rationale = (
            "Кандидат не достиг пороговых "
            "значений приоритета."
        )

    return {
        "clinical": clinical,
        "commercial": commercial,
        "decision": decision,
        "rationale": rationale,
        "unresolved_checks": unresolved,
        "methodology": "MCDA v2",
        "threshold": 70
    }


if __name__ == "__main__":

    test = evaluate_portfolio({
        "clinical_evidence": {
            "score": 80,
            "source_ids": ["TEST001"]
        }
    })

    assert test["clinical"]["score"] == 80
    assert test["clinical"]["coverage"] == 30
    assert test["clinical"]["lower_bound"] == 24
    assert test["clinical"]["upper_bound"] == 94
    assert test["decision"] == "Наблюдать"

    print("ALL TESTS PASSED")
