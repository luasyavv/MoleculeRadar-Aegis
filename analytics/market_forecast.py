
import math
import pandas as pd


def calculate_irr(cashflows):

    nonzero = [x for x in cashflows if x != 0]

    changes = sum(
        a * b < 0
        for a, b in zip(nonzero, nonzero[1:])
    )

    # При нескольких сменах знака IRR
    # может иметь несколько решений.

    if changes != 1 or nonzero[0] >= 0:
        return None

    def npv(rate):
        return sum(
            cf / (1 + rate) ** i
            for i, cf in enumerate(cashflows)
        )

    low, high = -0.5, 1.0

    if npv(low) * npv(high) > 0:
        return None

    for _ in range(100):

        mid = (low + high) / 2

        if npv(mid) > 0:
            low = mid
        else:
            high = mid

    monthly_irr = (low + high) / 2

    return (1 + monthly_irr) ** 12 - 1


def calculate_ltv(
    packs_per_month,
    net_price,
    discontinuation_rate,
    course_months=0
):

    d = discontinuation_rate

    if course_months > 0:

        duration = sum(
            (1 - d) ** k
            for k in range(course_months)
        )

    elif d > 0:

        duration = 1 / d

    else:

        return None

    return duration * packs_per_month * net_price


def calculate_forecast(

    population,
    annual_incidence,
    incidence_growth,
    access_rate,
    peak_share,

    packs_per_month,
    discontinuation_rate,
    course_months,

    channels,

    cogs_per_pack,
    royalty_rate,
    initial_investment,
    monthly_fixed_cost,
    annual_discount_rate,

    launch_year=2029,
    base_year=2026,
    years=10,

    ramp_months=36,
    plateau_years=5,
    annual_decline=0.06
):

    rates = [
        access_rate,
        peak_share,
        discontinuation_rate,
        royalty_rate,
        annual_decline
    ]

    if any(not 0 <= x <= 1 for x in rates):
        raise ValueError("Доли должны быть от 0 до 1")

    numbers = [
        population,
        annual_incidence,
        packs_per_month,
        cogs_per_pack,
        initial_investment,
        monthly_fixed_cost,
        annual_discount_rate
    ]

    if any(
        not math.isfinite(x) or x < 0
        for x in numbers
    ):
        raise ValueError("Некорректные численные параметры")

    if incidence_growth <= -1:
        raise ValueError("Некорректный темп заболеваемости")

    if launch_year < base_year:
        raise ValueError("Дата запуска раньше даты оценки")

    if years < 1 or ramp_months < 1:
        raise ValueError("Некорректный горизонт прогноза")

    if course_months < 0 or plateau_years < 0:
        raise ValueError("Некорректная длительность")

    if not channels:
        raise ValueError("Не заданы каналы реализации")

    for channel in channels:

        if not 0 <= channel["share"] <= 1:
            raise ValueError("Некорректная доля канала")

        if channel["net_price"] < 0:
            raise ValueError("Отрицательная чистая цена")

    channel_total = sum(
        item["share"] for item in channels
    )

    if abs(channel_total - 1) > 1e-6:
        raise ValueError(
            "Сумма долей каналов должна быть 100%"
        )

    net_price = sum(
        item["share"] * item["net_price"]
        for item in channels
    )

    rows = []

    # Независимые когорты стартов.
    cohorts = {
        "medical": [],
        "accessible": [],
        "commercial": []
    }

    launch_delay = (
        launch_year - base_year
    ) * 12

    monthly_discount = (
        (1 + annual_discount_rate) ** (1 / 12) - 1
    )

    cumulative_cash_flow = -initial_investment

    discounted_cash_flow = -initial_investment

    cashflows = (
        [-initial_investment]
        + [0.0] * launch_delay
    )

    discounted_packs = 0.0

    discounted_expenses = initial_investment

    payback_months = (
        0 if initial_investment == 0 else None
    )

    def update_cohorts(group, starts):

        active = []

        discontinued = 0.0
        completed = 0.0

        for patients, age in cohorts[group]:

            if course_months and age >= course_months:

                completed += patients
                continue

            surviving = patients * (
                1 - discontinuation_rate
            )

            discontinued += patients - surviving

            if surviving > 0:
                active.append(
                    (surviving, age + 1)
                )

        continuing = sum(
            patients for patients, age in active
        )

        active.append((starts, 1))

        cohorts[group] = active

        return (
            continuing + starts,
            continuing,
            discontinued,
            completed
        )

    for month in range(1, years * 12 + 1):

        year = launch_year + (month - 1) // 12

        # Прогноз новых клинически подходящих
        # пациентов, а не всех новых диагнозов.

        new_cases = (
            annual_incidence / 12
            * (1 + incidence_growth)
            ** ((month - 1) // 12)
        )

        # Исходный накопленный контингент
        # постепенно входит в лечение.

        backlog_starts = (
            population / ramp_months
            if month <= ramp_months
            else 0
        )

        medical_starts = (
            backlog_starts + new_cases
        )

        accessible_starts = (
            medical_starts * access_rate
        )

        # Жизненный цикл доли новых назначений.

        if month <= ramp_months:

            share = (
                peak_share * month / ramp_months
            )

        elif month <= (
            ramp_months + plateau_years * 12
        ):

            share = peak_share

        else:

            decline_months = (
                month
                - ramp_months
                - plateau_years * 12
            )

            share = (
                peak_share
                * (1 - annual_decline)
                ** (decline_months / 12)
            )

        commercial_starts = (
            accessible_starts * share
        )

        medical_active, _, _, _ = update_cohorts(
            "medical", medical_starts
        )

        accessible_active, _, _, _ = update_cohorts(
            "accessible", accessible_starts
        )

        (
            active,
            continuing,
            discontinued,
            completed
        ) = update_cohorts(
            "commercial", commercial_starts
        )

        medical_packs = (
            medical_active * packs_per_month
        )

        accessible_packs = (
            accessible_active * packs_per_month
        )

        packs = active * packs_per_month

        revenue = packs * net_price

        cogs = packs * cogs_per_pack

        royalties = revenue * royalty_rate

        gross_profit = revenue - cogs

        cash_flow = (
            revenue
            - cogs
            - royalties
            - monthly_fixed_cost
        )

        cumulative_cash_flow += cash_flow

        elapsed = launch_delay + month

        factor = (
            1 + monthly_discount
        ) ** elapsed

        discounted = cash_flow / factor

        discounted_cash_flow += discounted

        discounted_packs += packs / factor

        discounted_expenses += (
            cogs + monthly_fixed_cost
        ) / factor

        cashflows.append(cash_flow)

        if (
            payback_months is None
            and cumulative_cash_flow >= 0
        ):
            payback_months = elapsed

        rows.append({

            "month": month,
            "year": year,
            "calendar_month": (month - 1) % 12 + 1,

            "new_eligible_cases": new_cases,
            "medical_patients": medical_active,
            "accessible_patients": accessible_active,

            "market_share": share,

            "new_patients": commercial_starts,
            "continued_patients": continuing,
            "discontinued_patients": discontinued,
            "completed_patients": completed,
            "active_patients": active,

            "medical_packs": medical_packs,
            "accessible_packs": accessible_packs,
            "packs": packs,

            "net_price": net_price,

            "revenue": revenue,
            "cogs": cogs,
            "royalties": royalties,
            "fixed_cost": monthly_fixed_cost,
            "gross_profit": gross_profit,

            "cash_flow": cash_flow,
            "discounted_cash_flow": discounted,
            "cumulative_cash_flow": cumulative_cash_flow
        })

    monthly = pd.DataFrame(rows)

    annual = monthly.groupby(
        "year", as_index=False
    ).agg({

        "new_eligible_cases": "sum",
        "new_patients": "sum",
        "active_patients": "mean",

        "medical_packs": "sum",
        "accessible_packs": "sum",
        "packs": "sum",

        "revenue": "sum",
        "cogs": "sum",
        "royalties": "sum",
        "fixed_cost": "sum",
        "gross_profit": "sum",
        "cash_flow": "sum",
        "discounted_cash_flow": "sum",
        "cumulative_cash_flow": "last"
    })

    annual = annual.rename(columns={
        "active_patients": "average_active_patients"
    })

    peak = annual.loc[
        annual["revenue"].idxmax()
    ]

    total_revenue = float(
        monthly["revenue"].sum()
    )

    total_cost = float(
        monthly["cogs"].sum()
        + monthly["royalties"].sum()
        + monthly["fixed_cost"].sum()
        + initial_investment
    )

    total_cash = (
        total_revenue - total_cost
    )

    contribution = discounted_packs * (
        1 - royalty_rate
    )

    break_even_price = (
        discounted_expenses / contribution
        if contribution > 0
        else None
    )

    metrics = {

        "eligible_population": population,

        "accessible_population":
            population * access_rate,

        "unique_patients":
            float(monthly["new_patients"].sum()),

        "annual_medical_need":
            float(annual.iloc[0]["medical_packs"]),

        "annual_accessible_need":
            float(annual.iloc[0]["accessible_packs"]),

        "first_year_packs":
            float(annual.iloc[0]["packs"]),

        "total_packs":
            float(monthly["packs"].sum()),

        "total_revenue": total_revenue,

        "gross_profit":
            float(monthly["gross_profit"].sum()),

        "project_cash_flow": total_cash,

        "npv": discounted_cash_flow,

        "roi": (
            total_cash / total_cost
            if total_cost > 0
            else None
        ),

        "irr": calculate_irr(cashflows),

        "payback_months": payback_months,

        "peak_year": int(peak["year"]),

        "peak_sales": float(peak["revenue"]),

        "peak_packs": float(peak["packs"]),

        "weighted_net_price": net_price,

        "break_even_net_price": break_even_price,

        "patient_ltv": calculate_ltv(
            packs_per_month,
            net_price,
            discontinuation_rate,
            course_months
        )
    }

    channel_results = []

    for channel in channels:

        volume = (
            metrics["total_packs"]
            * channel["share"]
        )

        channel_results.append({

            "channel": channel["name"],

            "share": channel["share"],

            "net_price": channel["net_price"],

            "packs": volume,

            "revenue":
                volume * channel["net_price"]
        })

    return {

        "monthly": monthly,

        "annual": annual,

        "metrics": metrics,

        "channels": pd.DataFrame(
            channel_results
        )
    }

from copy import deepcopy


def calculate_market_scenarios(base):

    adjustments = {

        "Пессимистичный": {
            "price": 0.8,
            "share": 0.6,
            "cogs": 1.2,
            "dropout": 1.25,
            "investment": 1.2
        },

        "Базовый": {
            "price": 1.0,
            "share": 1.0,
            "cogs": 1.0,
            "dropout": 1.0,
            "investment": 1.0
        },

        "Оптимистичный": {
            "price": 1.15,
            "share": 1.4,
            "cogs": 0.9,
            "dropout": 0.8,
            "investment": 0.9
        }
    }

    summary = []
    forecasts = []
    annual_forecasts = []
    parameters = {}
    results = {}

    for name, changes in adjustments.items():

        params = deepcopy(base)

        params["peak_share"] = min(
            1,
            params["peak_share"] * changes["share"]
        )

        params["discontinuation_rate"] = min(
            1,
            params["discontinuation_rate"]
            * changes["dropout"]
        )

        params["cogs_per_pack"] *= changes["cogs"]

        params["initial_investment"] *= (
            changes["investment"]
        )

        for channel in params["channels"]:

            channel["net_price"] *= changes["price"]

        result = calculate_forecast(**params)

        summary.append({

            "scenario": name,

            **result["metrics"]
        })

        forecasts.append(
            result["monthly"].assign(scenario=name)
        )

        annual_forecasts.append(
            result["annual"].assign(scenario=name)
        )

        parameters[name] = params

        results[name] = result

    return {

        "summary": pd.DataFrame(summary),

        "forecasts": pd.concat(
            forecasts, ignore_index=True
        ),

        "annual_forecasts": pd.concat(
            annual_forecasts, ignore_index=True
        ),

        "parameters": parameters,

        "results": results
    }


if __name__ == "__main__":

    params = {

        "population": 100,

        "annual_incidence": 0,

        "incidence_growth": 0,

        "access_rate": 1,

        "peak_share": 1,

        "packs_per_month": 1,

        "discontinuation_rate": 0.2,

        "course_months": 3,

        "channels": [{
            "name": "Тест",
            "share": 1,
            "net_price": 1000
        }],

        "cogs_per_pack": 0,

        "royalty_rate": 0,

        "initial_investment": 0,

        "monthly_fixed_cost": 0,

        "annual_discount_rate": 0,

        "launch_year": 2026,

        "base_year": 2026,

        "years": 1,

        "ramp_months": 1
    }

    result = calculate_forecast(**params)

    assert math.isclose(
        result["metrics"]["total_packs"],
        244
    )

    assert math.isclose(
        result["metrics"]["total_revenue"],
        244000
    )

    assert math.isclose(
        result["metrics"]["patient_ltv"],
        2440
    )

    assert math.isclose(
        result["metrics"]["npv"],
        244000
    )

    print(result["metrics"])

    print("ALL TESTS PASSED")

