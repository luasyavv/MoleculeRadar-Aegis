
from pathlib import Path
import math
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

PRICE_FILE = (
    ROOT / "data" / "expert"
    / "russian_prices.csv"
)


REQUIRED_COLUMNS = [
    "molecule",
    "brand_name",
    "indication",
    "dosage",
    "pack_size",
    "price_rub",
    "price_type",
    "channel",
    "year",
    "source_url",
    "verification"
]


def load_russian_prices():

    if not PRICE_FILE.exists():

        return pd.DataFrame(
            columns=REQUIRED_COLUMNS
        )

    df = pd.read_csv(
        PRICE_FILE,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig"
    )

    missing = (
        set(REQUIRED_COLUMNS)
        - set(df.columns)
    )

    if missing:

        raise ValueError(
            f"Отсутствуют колонки: {sorted(missing)}"
        )

    for column in [
        "price_rub",
        "year",
        "pack_size"
    ]:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    return df[
        df["price_rub"].notna()
        & df["price_rub"].map(math.isfinite)
        & (df["price_rub"] > 0)
        & df["pack_size"].map(math.isfinite)
        & (df["pack_size"] > 0)
        & df["year"].map(math.isfinite)
        & df["source_url"].str.startswith(
            "https://"
        )
    ].copy()


def search_russian_prices(
    molecule=None,
    indication=None
):

    df = load_russian_prices()

    if df.empty:

        return df

    if molecule:

        df = df[
            df["molecule"]
            .str.strip()
            .str.casefold()
            == molecule.strip().casefold()
        ]

    if indication:

        df = df[
            df["indication"].str.contains(
                indication,
                case=False,
                regex=False,
                na=False
            )
        ]

    return df.reset_index(drop=True)


def summarize_prices(df):

    if df.empty:

        return pd.DataFrame()

    group_columns = [
        "molecule",
        "dosage",
        "pack_size",
        "price_type",
        "channel",
        "year"
    ]

    return df.groupby(
        group_columns,
        as_index=False,
        dropna=False
    ).agg(

        observations=("price_rub", "count"),

        min_price=("price_rub", "min"),

        median_price=("price_rub", "median"),

        max_price=("price_rub", "max")
    )


if __name__ == "__main__":

    df = load_russian_prices()

    print("Price records:", len(df))

    print(
        summarize_prices(df)
        .to_string(index=False)
    )

    print("OK")


MARKET_BENCHMARKS = {
    "baxdrostat": [
        "Spironolactone", "Eplerenone"
    ],
    "lorundrostat": [
        "Spironolactone", "Eplerenone"
    ],
    "ocedurenone": [
        "Spironolactone", "Eplerenone"
    ],
    "obicetrapib": [
        "Ezetimibe", "Evolocumab", "Alirocumab"
    ],
    "enlicitide": [
        "Ezetimibe", "Evolocumab", "Alirocumab"
    ],
    "enlicitide decanoate": [
        "Ezetimibe", "Evolocumab", "Alirocumab"
    ],
    "azd0780": [
        "Ezetimibe", "Evolocumab", "Alirocumab"
    ],
    "pelacarsen": [
        "Evolocumab", "Alirocumab"
    ],
    "olpasiran": [
        "Evolocumab", "Alirocumab"
    ],
    "ralinepag": [
        "Sildenafil", "Selexipag"
    ],
    "seralutinib": [
        "Sildenafil", "Selexipag"
    ],
    "asundexian": [
        "Apixaban", "Rivaroxaban"
    ],
    "milvexian": [
        "Apixaban", "Rivaroxaban"
    ]
}


def get_market_benchmarks(
    molecule,
    competitors=None
):

    names = list(
        MARKET_BENCHMARKS.get(
            molecule.strip().casefold(),
            []
        )
    )

    names.extend(
        item for item in (competitors or [])
        if isinstance(item, str)
    )

    names = list(dict.fromkeys(names))

    frames = []

    for name in names:

        df = search_russian_prices(
            molecule=name
        )

        if not df.empty:

            df = df.copy()

            df["benchmark_for"] = molecule

            df["comparison_type"] = (
                "price_reference_only"
            )

            frames.append(df)

    if not frames:
        return pd.DataFrame()

    return pd.concat(
        frames,
        ignore_index=True
    ).drop_duplicates()
