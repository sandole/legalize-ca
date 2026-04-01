#!/usr/bin/env python3
"""Clone or pull the justicecanada/laws-lois-xml repository into data/xml/."""

import subprocess
import sys
from pathlib import Path

REPO_URL = "https://github.com/justicecanada/laws-lois-xml.git"
DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "xml"


def main():
    if (DATA_DIR / ".git").exists():
        print(f"Updating existing clone in {DATA_DIR} ...")
        subprocess.run(["git", "-C", str(DATA_DIR), "pull", "--ff-only"],
                        check=True)
    else:
        print(f"Cloning {REPO_URL} into {DATA_DIR} ...")
        DATA_DIR.parent.mkdir(parents=True, exist_ok=True)
        # Shallow clone to save bandwidth (~600 MB full clone)
        subprocess.run(["git", "clone", "--depth", "1", REPO_URL, str(DATA_DIR)],
                        check=True)

    print("Done.")


if __name__ == "__main__":
    main()
