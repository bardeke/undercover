import json

from backend import openapi
from backend.main import app


def operations():
    for path, methods in app.openapi()["paths"].items():
        for method, operation in methods.items():
            yield f"{method.upper()} {path}", operation


def schema(reference):
    return app.openapi()["components"]["schemas"][reference.split("/")[-1]]


def test_every_operation_has_an_id_and_a_one_line_docstring():
    for name, operation in operations():
        assert operation.get("operationId"), name
        description = operation.get("description", "")
        assert description, name
        assert "\n" not in description, name


def test_no_operation_has_optional_inputs():
    for name, operation in operations():
        for parameter in operation.get("parameters", []):
            assert parameter["required"], f"{name} {parameter['name']}"
        body = operation.get("requestBody")
        if body:
            assert body["required"], name
            content = schema(body["content"]["application/json"]["schema"]["$ref"])
            assert set(content["required"]) == set(content["properties"]), name


def test_prints_the_schema_the_dashboard_types_are_made_from(capsys):
    openapi.main()
    schema = json.loads(capsys.readouterr().out)
    assert schema == app.openapi()
