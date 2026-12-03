
import pandas as pd

from analytics.economics import calculate_market


SCENARIOS = {

    "Пессимистичный": {

        "net_price": 0.80,

        "market_share": 0.60,

        "cogs_per_pack": 1.20,

        "initial_investment": 1.20,

        "discontinuation_rate": 1.25
    },

    "Базовый": {

        "net_price": 1.00,

        "market_share": 1.00,

        "cogs_per_pack": 1.00,

        "initial_investment": 1.00,

        "discontinuation_rate": 1.00
    },

    "Оптимистичный": {

        "net_price": 1.15,

        "market_share": 1.40,

        "cogs_per_pack": 0.90,

        "initial_investment": 0.90,

        "discontinuation_rate": 0.80
    }
}


def calculate_scenarios(

    base_parameters,

    scenarios=None
):

    if scenarios is None:

        scenarios = SCENARIOS

    summary = []

    forecasts = []

    scenario_parameters = {}

    for name, multipliers in scenarios.items():

        params = base_parameters.copy()

        for parameter, multiplier in (
            multipliers.items()
        ):

            if parameter in params:

                params[parameter] *= multiplier

        params["market_share"] = min(

            1,

            max(0, params["market_share"])
        )

        params["discontinuation_rate"] = min(

            1,

            max(
                0,
                params["discontinuation_rate"]
            )
        )

        df, metrics = calculate_market(
            **params
        )

        df = df.copy()

        df["scenario"] = name

        forecasts.append(df)

        scenario_parameters[name] = params

        summary.append({

            "scenario": name,

            "revenue":
                metrics["total_revenue"],

            "npv":
                metrics["npv"],

            "roi":
                metrics["roi"],

            "payback_months":
                metrics["payback_months"],

            "total_packs":
                metrics["total_packs"],

            "net_price":
                params["net_price"],

            "market_share":
                params["market_share"]
        })

    return {

        "summary":
            pd.DataFrame(summary),

        "forecasts":
            pd.concat(
                forecasts,
                ignore_index=True
            ),

        "parameters":
            scenario_parameters
    }
