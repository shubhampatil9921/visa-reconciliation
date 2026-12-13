
from pathlib import Path
import pandas as pd

from app.database.persistence import save_ttum_proposals


BASE_DIR = Path(__file__).resolve().parents[2]
PROPOSALS_PATH = BASE_DIR / "data" / "output" / "ttum_proposals.csv"


def main():
    if not PROPOSALS_PATH.exists():
        raise FileNotFoundError(
            f"TTUM proposals file not found: {PROPOSALS_PATH}"
        )

    proposals = pd.read_csv(PROPOSALS_PATH)

    print(f"Proposals read from CSV: {len(proposals)}")

    save_ttum_proposals(proposals)


if __name__ == "__main__":
    main()
