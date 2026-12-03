
import math


def classify_cost_effectiveness(
    delta_cost,
    delta_effect
):

    if delta_effect > 0 and delta_cost <= 0:
        return "Новая терапия доминирует"

    if delta_effect < 0 and delta_cost >= 0:
        return "Новая терапия доминируется"

    if delta_effect > 0 and delta_cost > 0:
        return "Выше эффективность и затраты"

    if delta_effect < 0 and delta_cost < 0:
        return "Ниже эффективность и затраты"

    if delta_effect == 0:

        if delta_cost < 0:
            return "Экономия при одинаковом эффекте"

        if delta_cost > 0:
            return "Дополнительные затраты без прироста эффекта"

        return "Одинаковые затраты и эффект"

    return "Требуется интерпретация"


def calculate_pharmacoeconomics(

    standard_drug_cost,

    new_drug_cost,

    standard_monitoring_cost=0,

    new_monitoring_cost=0,

    standard_other_cost=0,

    new_other_cost=0,

    standard_event_risk=None,

    new_event_risk=None,

    event_cost=None,

    standard_qaly=None,

    new_qaly=None

):

    costs = [

        standard_drug_cost,

        new_drug_cost,

        standard_monitoring_cost,

        new_monitoring_cost,

        standard_other_cost,

        new_other_cost
    ]

    if any(
        not math.isfinite(x) or x < 0
        for x in costs
    ):

        raise ValueError(
            "Затраты должны быть неотрицательными "
            "конечными числами."
        )

    standard_total = (

        standard_drug_cost

        + standard_monitoring_cost

        + standard_other_cost
    )

    new_total = (

        new_drug_cost

        + new_monitoring_cost

        + new_other_cost
    )

    arr = None

    rrr = None

    nnt = None

    nnh = None

    icer = None

    icur = None

    event_savings = None

    event_classification = None

    qaly_classification = None

    delta_qaly = None

    event_data_available = (

        standard_event_risk is not None

        and new_event_risk is not None
    )

    if event_data_available:

        if not (

            0 <= standard_event_risk <= 1

            and 0 <= new_event_risk <= 1
        ):

            raise ValueError(
                "Риски должны быть от 0 до 1."
            )

        arr = standard_event_risk - new_event_risk

        if standard_event_risk > 0:

            rrr = arr / standard_event_risk

        if arr > 0:

            nnt = math.ceil(1 / arr)

        elif arr < 0:

            nnh = math.ceil(1 / abs(arr))

        if event_cost is not None:

            if event_cost < 0:

                raise ValueError(
                    "Стоимость события не может быть отрицательной."
                )

            standard_total += (

                standard_event_risk * event_cost
            )

            new_total += (

                new_event_risk * event_cost
            )

            event_savings = arr * event_cost

    delta_cost = new_total - standard_total

    if arr is not None:

        if abs(arr) > 1e-12:

            icer = delta_cost / arr

        event_classification = (
            classify_cost_effectiveness(
                delta_cost,
                arr
            )
        )

    if (

        standard_qaly is not None

        and new_qaly is not None
    ):

        delta_qaly = new_qaly - standard_qaly

        if abs(delta_qaly) > 1e-12:

            icur = delta_cost / delta_qaly

        qaly_classification = (
            classify_cost_effectiveness(
                delta_cost,
                delta_qaly
            )
        )

    return {

        "standard_total_cost":
            standard_total,

        "new_total_cost":
            new_total,

        "delta_cost":
            delta_cost,

        "arr":
            arr,

        "rrr":
            rrr,

        "nnt":
            nnt,

        "nnh":
            nnh,

        "icer":
            icer,

        "icur":
            icur,

        "delta_qaly":
            delta_qaly,

        "event_savings":
            event_savings,

        "event_classification":
            event_classification,

        "qaly_classification":
            qaly_classification
    }


if __name__ == "__main__":

    result = calculate_pharmacoeconomics(

        standard_drug_cost=30000,

        new_drug_cost=55000,

        standard_event_risk=0.12,

        new_event_risk=0.09,

        event_cost=100000,

        standard_qaly=0.78,

        new_qaly=0.83
    )

    print(result)
