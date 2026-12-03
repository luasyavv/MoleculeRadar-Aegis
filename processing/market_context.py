

import json

import pandas as pd

from analytics.cohorts import load_epidemiology

from collectors.russian_market import (
    search_russian_prices
)

from processing.cohort_pipeline import (
    load_candidate_cohort_report
)
from collectors.russian_market import (
    get_market_benchmarks
)

RUSSIAN_NAMES = {
    "россия",
    "рф",
    "russia",
    "russian federation",
    "российская федерация",
    "rus"
}


def records(df):

    return json.loads(
        df.to_json(
            orient="records",
            force_ascii=False
        )
    )


def build_market_context(molecule):

    report = load_candidate_cohort_report(
        molecule
    ) or {}

    analysis = report.get("analysis") or {}

    warnings = []

    # ==========================================
    # ЭПИДЕМИОЛОГИЯ
    # ==========================================

    try:

        epidemiology = load_epidemiology()

        russian = epidemiology[
            epidemiology["country"]
            .astype(str)
            .str.strip()
            .str.casefold()
            .isin(RUSSIAN_NAMES)
        ].copy()

    except Exception as error:

        russian = pd.DataFrame()

        warnings.append(
            f"Эпидемиология: {type(error).__name__}"
        )

    # ==========================================
    # РЫНОЧНЫЕ ДАННЫЕ
    # ==========================================

    try:

        prices = search_russian_prices(
            molecule=molecule
        )

        competitor_prices = []

        for competitor in analysis.get(
            "competitors", []
        ):

            if not isinstance(competitor, str):
                continue

            found = search_russian_prices(
                molecule=competitor
            )

            if not found.empty:

                competitor_prices.extend(
                    records(found)
                )

    except Exception as error:

        prices = pd.DataFrame()

        competitor_prices = []

        warnings.append(
            f"Рыночные данные: {type(error).__name__}"
        )
    benchmarks = get_market_benchmarks(
        molecule,
        analysis.get("competitors", [])
    )
    # ==========================================
    # СВОДНЫЙ КОНТЕКСТ
    # ==========================================
    return {

        "market": "Russia",

        "molecule": molecule,

        "disease": report.get("disease"),

        "cohort_analysis": analysis or None,

        "cohort_sources": [

            {
                "source_id": row.get("source_id"),

                "title": row.get("title"),

                "source_url": row.get("source_url"),

                "year": row.get("year")
            }

            for row in report.get("sources", [])
        ],

        "russian_epidemiology": records(russian),

        "russian_prices": records(prices),

        "competitor_prices": competitor_prices,

        "data_availability": {

            "cohort_analysis":
                bool(analysis),

            "epidemiology_records":
                len(russian),

            "price_records":
                len(prices),

            "competitor_price_records":
                len(competitor_prices)
        },

        "warnings": warnings,
        "market_benchmarks": records(benchmarks),

        "limitations": [

            "Эпидемиология требует проверки "
            "соответствия конкретной когорте.",

            "Иностранные данные нельзя напрямую "
            "экстраполировать на Россию.",

            "Закупочная цена не равна "
            "чистой выручке производителя.",

            "Отсутствие рыночных записей "
            "не означает отсутствие препарата "
            "на российском рынке.",

            "Данные о конкурентах требуют "
            "подтверждения клинической сопоставимости."
        ]
    }


if __name__ == "__main__":

    result = build_market_context(
        "Baxdrostat"
    )

    print(
        json.dumps(
            result["data_availability"],
            ensure_ascii=False,
            indent=2
        )
    )

    print("Warnings:", result["warnings"])

    print("OK")
