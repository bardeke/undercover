"""Print the backend's OpenAPI schema, from which the dashboard's types are made."""

import json

from backend.main import app


def main() -> None:
    print(json.dumps(app.openapi()))


if __name__ == "__main__":
    main()
