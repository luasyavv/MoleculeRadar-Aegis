
import json
import re

from datetime import datetime, timezone

from pathlib import Path


PROJECT_ROOT = Path(
    __file__
).resolve().parents[1]


ECONOMIC_DIR = (

    PROJECT_ROOT

    / "data"

    / "economic_models"
)


def save_economic_model(

    candidate_key,

    model
):

    ECONOMIC_DIR.mkdir(

        parents=True,

        exist_ok=True
    )

    safe_key = re.sub(

        r"[^a-zA-Z0-9_-]+",

        "_",

        str(candidate_key)
    )

    timestamp = datetime.now(
        timezone.utc
    )

    payload = {

        **model,

        "candidate_key":
            candidate_key,

        "saved_at":
            timestamp.isoformat()
    }

    filepath = ECONOMIC_DIR / (

        safe_key

        + "_"

        + timestamp.strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        + ".json"
    )

    with open(

        filepath,

        "x",

        encoding="utf-8"

    ) as file:

        json.dump(

            payload,

            file,

            ensure_ascii=False,

            indent=2,

            default=str,

            allow_nan=False
        )

    return filepath


def load_economic_model(candidate_key):

    files = sorted(

        ECONOMIC_DIR.glob("*.json"),

        key=lambda path: path.stat().st_mtime,

        reverse=True
    )

    for filepath in files:

        try:

            with open(

                filepath,

                encoding="utf-8"

            ) as file:

                model = json.load(file)

            if model.get(
                "candidate_key"
            ) == candidate_key:

                return model

        except (OSError, ValueError):

            continue

    return None
