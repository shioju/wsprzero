"""Build a self-contained Python zipapp on the laptop."""

from pathlib import Path
import shutil
import tempfile
import zipapp


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist" / "wsprzero.pyz"


def main() -> None:
    OUTPUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wsprzero-build-") as directory:
        package = Path(directory)
        shutil.copytree(ROOT / "wsprzero", package / "wsprzero", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        zipapp.create_archive(
            package,
            target=OUTPUT,
            interpreter="/usr/bin/env python3",
            main="wsprzero.__main__:main",
        )
    print(OUTPUT)


if __name__ == "__main__":
    main()
