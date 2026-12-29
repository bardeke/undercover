"""A tool's result as the model reads it: its record, written as JSON."""

import json

from pydantic_core import to_jsonable_python


def as_json(record: object) -> str:
    """Write a record, or a list of them, as JSON, as LangChain writes a result."""
    return json.dumps(to_jsonable_python(record), ensure_ascii=False)
