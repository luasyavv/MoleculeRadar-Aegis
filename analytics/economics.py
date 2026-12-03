
import pandas as pd


def calculate_market(
    population,
    eligibility_rate,
    access_rate,
    market_share,
    monthly_incidence,
    discontinuation_rate,
    packs_per_month,
    net_price,
    cogs_per_pack,
    royalty_rate,
    initial_investment,
    monthly_fixed_cost,
    annual_discount_rate,
    launch_year,
    base_year=2026,
    years=5,
    ramp_months=24
):

    rates = [
        eligibility_rate,
        access_rate,
        market_share,
        discontinuation_rate,
        royalty_rate
    ]

    if any(not 0 <= rate <= 1 for rate in rates):
        raise ValueError("Rates must be between 0 and 1")

    if launch_year < base_year:
        raise ValueError("Invalid launch year")

    if ramp_months <= 0 or years <= 0:
        raise ValueError("Invalid forecast duration")

    if any(value < 0 for value in [
        population,
        monthly_incidence,
        packs_per_month,
        net_price,
        cogs_per_pack,
        initial_investment,
        monthly_fixed_cost,
        annual_discount_rate
    ]):
        raise ValueError("Negative input value")

    eligible = population * eligibility_rate
    accessible = eligible * access_rate

    active = 0
    remaining = accessible

    monthly_accessible_incidence = (
        monthly_incidence
        * eligibility_rate
        * access_rate
    )

    cumulative_cash_flow = -initial_investment
    npv = -initial_investment
    payback = None
    rows = []

    for month in range(1, years * 12 + 1):

        remaining += monthly_accessible_incidence

        continued = active * (1 - discontinuation_rate)

        discontinued = active - continued

        market_pool = (
            accessible
            + month * monthly_accessible_incidence
        )

        penetration = market_share * min(
            month / ramp_months, 1
        )

        target = market_pool * penetration

        new_patients = min(
            remaining,
            max(0, target - continued)
        )

        remaining -= new_patients

        active = continued + new_patients

        packs = active * packs_per_month
        revenue = packs * net_price

        cogs = packs * cogs_per_pack

        royalties = revenue * royalty_rate

        gross_profit = revenue - cogs

        cash_flow = (
            gross_profit
            - royalties
            - monthly_fixed_cost
        )

        cumulative_cash_flow += cash_flow

        time_from_base = (
            (launch_year - base_year) * 12 + month
        )

        discounted_cash_flow = cash_flow / (
            (1 + annual_discount_rate)
            ** (time_from_base / 12)
        )

        npv += discounted_cash_flow

        if (
            payback is None
            and cumulative_cash_flow >= 0
        ):
            payback = month

        rows.append({
            "month": month,
            "year": launch_year + (month - 1) // 12,
            "new_patients": new_patients,
            "continued_patients": continued,
            "discontinued_patients": discontinued,
            "active_patients": active,
            "packs": packs,
            "revenue": revenue,
            "cogs": cogs,
            "royalties": royalties,
            "fixed_cost": monthly_fixed_cost,
            "gross_profit": gross_profit,
            "cash_flow": cash_flow,
            "discounted_cash_flow": discounted_cash_flow,
            "cumulative_cash_flow": cumulative_cash_flow
        })

    df = pd.DataFrame(rows)

    total_revenue = df["revenue"].sum()
    total_gross_profit = df["gross_profit"].sum()

    metrics = {
        "eligible_population": eligible,
        "accessible_population": accessible,
        "unique_patients": df["new_patients"].sum(),
        "total_packs": df["packs"].sum(),
        "total_revenue": total_revenue,
        "gross_profit": total_gross_profit,
        "gross_margin": (
            total_gross_profit / total_revenue
            if total_revenue else None
        ),
        "project_cash_flow": cumulative_cash_flow,
        "npv": npv,
        "roi": (
            cumulative_cash_flow / initial_investment
            if initial_investment else None
        ),
        "payback_months": payback
    }

    return df, metrics
