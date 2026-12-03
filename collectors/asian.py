
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASIAN_FILE = (
    PROJECT_ROOT / "data" / "expert" / "asian_trials.csv"
)


def load_asian_trials():

    if not ASIAN_FILE.exists():
        return pd.DataFrame()

    df = pd.read_csv(
        ASIAN_FILE,
        encoding="utf-8-sig",
        dtype=str,
        keep_default_na=False
    )

    required = {
        "molecule",
        "registry",
        "registry_id",
        "country",
        "indication",
        "phase",
        "modality",
        "verification",
        "source_url"
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    df["collection_method"] = "manual_import"

    df["candidate_key"] = (
        df["molecule"]
        .str.strip()
        .str.lower()
    )

    return df.drop_duplicates(
        subset=[
            "registry",
            "registry_id",
            "candidate_key"
        ]
    )


if __name__ == "__main__":

    df = load_asian_trials()

    print("Получено записей:", len(df))

    if not df.empty:
        print("Молекул:", df["candidate_key"].nunique())
        print(df.groupby("country").size())
        print(df.to_string(index=False))
