
import pandas as pd


def calculate_budget_impact(

    population,

    standard_annual_cost,

    new_annual_cost,

    initial_share=0.05,

    target_share=0.30,

    annual_population_growth=0.0,

    years=5
):

    if population < 0:

        raise ValueError(
            "Некорректная популяция"
        )

    if standard_annual_cost < 0 or new_annual_cost < 0:

        raise ValueError(
            "Затраты не могут быть отрицательными"
        )

    if not (

        0 <= initial_share <= 1

        and 0 <= target_share <= 1
    ):

        raise ValueError(
            "Доля внедрения должна быть от 0 до 1"
        )

    if annual_population_growth <= -1:

        raise ValueError(
            "Некорректный рост популяции"
        )

    if years < 1:

        raise ValueError(
            "Горизонт должен быть не менее года"
        )

    rows = []

    for year in range(1, years + 1):

        current_population = population * (

            1 + annual_population_growth

        ) ** (year - 1)

        progress = (

            (year - 1) / (years - 1)

            if years > 1

            else 0
        )

        share = (

            initial_share

            + (target_share - initial_share)

            * progress
        )

        new_patients = (

            current_population * share
        )

        standard_patients = (

            current_population

            - new_patients
        )

        baseline_budget = (

            current_population

            * standard_annual_cost
        )

        new_budget = (

            standard_patients

            * standard_annual_cost

            + new_patients

            * new_annual_cost
        )

        budget_impact = (

            new_budget

            - baseline_budget
        )

        rows.append({

            "year": year,

            "population": current_population,

            "market_share": share,

            "new_therapy_patients":
                new_patients,

            "standard_therapy_patients":
                standard_patients,

            "baseline_budget":
                baseline_budget,

            "new_budget":
                new_budget,

            "budget_impact":
                budget_impact
        })

    df = pd.DataFrame(rows)

    df["cumulative_budget_impact"] = (

        df["budget_impact"].cumsum()
    )

    metrics = {

        "baseline_budget":

            float(
                df["baseline_budget"].sum()
            ),

        "new_budget":

            float(
                df["new_budget"].sum()
            ),

        "total_budget_impact":

            float(
                df["budget_impact"].sum()
            )
    }

    return df, metrics


if __name__ == "__main__":

    df, metrics = calculate_budget_impact(

        population=100000,

        standard_annual_cost=30000,

        new_annual_cost=25000,

        initial_share=0.10,

        target_share=0.50,

        years=5
    )

    print(df)

    print(metrics)
