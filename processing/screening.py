
import pandas as pd


def screen_candidates(
    candidates,
    evidence,
    max_candidates=15
):

    screened = []
    excluded = []

    if candidates.empty or evidence.empty:

        return pd.DataFrame(), pd.DataFrame()

    for candidate in candidates.to_dict(
        "records"
    ):

        key = candidate["candidate_key"]

        name = str(
            candidate["molecule"]
        ).strip()

        records = evidence[
            evidence["candidate_key"] == key
        ]

        if records.empty:
            continue

        normalized = name.casefold()

        # Исключаем только очевидные
        # нелекарственные записи.

        if normalized in {
            "",
            "placebo",
            "saline",
            "normal saline",
            "standard of care",
            "no intervention",
            "observation",
            "usual care",
            "vehicle"
        }:

            excluded.append({

                "candidate_key": key,

                "molecule": name,

                "reason":
                    "Нелекарственная или контрольная запись"
            })

            continue

        roles = set(
            records.get(
                "role",
                pd.Series(dtype=str)
            ).dropna().astype(str)
        )

        if roles and roles.issubset({
            "comparator",
            "active_comparator",
            "background_therapy"
        }):

            excluded.append({

                "candidate_key": key,

                "molecule": name,

                "reason":
                    "Только контрольная или фоновая терапия"
            })

            continue

        priority = 0

        reasons = []

        if "experimental" in roles:

            priority += 4

            reasons.append(
                "Экспериментальная интервенция"
            )

        event_types = set(
            records.get(
                "event_type",
                pd.Series(dtype=str)
            ).dropna().astype(str)
        )

        if event_types.intersection({

            "results_published",
            "marketing_approval",
            "conditional_approval",
            "priority_review",
            "application_submitted"

        }):

            priority += 3

            reasons.append(
                "Потенциально значимое событие"
            )

        registries = records["registry"].nunique()

        if registries > 1:

            priority += 2

            reasons.append(
                "Записи из нескольких источников"
            )

        candidate["screening_priority"] = priority

        candidate["screening_reasons"] = reasons

        screened.append(candidate)

    screened_df = pd.DataFrame(screened)

    excluded_df = pd.DataFrame(excluded)

    if not screened_df.empty:

        screened_df = screened_df.sort_values(

            [
                "screening_priority",
                "candidate_key"
            ],

            ascending=[False, True]

        ).reset_index(drop=True)

        screened_df["selected_for_ai"] = False

        selected_index = screened_df.head(
            max_candidates
        ).index

        screened_df.loc[
            selected_index,
            "selected_for_ai"
        ] = True

    return screened_df, excluded_df
