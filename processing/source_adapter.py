
import pandas as pd


EXTERNAL_COLUMNS = [
    "molecule",
    "registry",
    "registry_id",
    "country",
    "country_role",
    "indication",
    "phase",
    "modality",
    "verification",
    "source_url",
    "event_date",
    "event_date_precision",
    "event_type",
    "sponsor",
    "collection_method",
    "secondary_id",
    "combination_product"
]


def normalize_external_records(*frames):

    prepared = []

    for frame in frames:

        if frame is None:
            continue

        if isinstance(frame, list):
            frame = pd.DataFrame(frame)

        if not isinstance(frame, pd.DataFrame):
            continue

        if frame.empty:
            continue

        frame = frame.copy()

        for column in EXTERNAL_COLUMNS:

            if column not in frame.columns:
                frame[column] = ""

        frame = frame.fillna("")

        for column in EXTERNAL_COLUMNS:

            if column != "combination_product":

                frame[column] = (
                    frame[column]
                    .astype(str)
                    .str.strip()
                )

        frame["candidate_key"] = (
            frame["molecule"]
            .str.casefold()
            .str.replace(
                r"\s+", " ", regex=True
            )
            .str.strip()
        )

        frame = frame[
            (frame["candidate_key"] != "")
            & (frame["registry"] != "")
            & (frame["registry_id"] != "")
        ]

        prepared.append(frame)

    if not prepared:

        return pd.DataFrame(
            columns=EXTERNAL_COLUMNS
            + ["candidate_key"]
        )

    combined = pd.concat(
        prepared,
        ignore_index=True
    ).fillna("")

    combined = combined.drop_duplicates(
        subset=[
            "candidate_key",
            "registry",
            "registry_id",
            "event_date",
            "event_type"
        ]
    )

    return combined.reset_index(drop=True)
