import json
from pathlib import Path

from axplm.main import app


def main() -> None:
    output = Path(__file__).resolve().parents[3] / "docs" / "contracts" / "openapi.json"
    output.write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"exported {output}")


if __name__ == "__main__":
    main()
