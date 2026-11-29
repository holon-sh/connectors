import json
import sys
from pathlib import Path


def parameter(name, source):
    schema = {"type": source["type"]}
    if "enum" in source:
        schema["enum"] = source["enum"]
    for bound in ("minimum", "maximum"):
        if bound in source:
            schema[bound] = int(source[bound])
    result = {
        "name": name,
        "in": source["location"],
        "description": source.get("description", ""),
        "required": source.get("required", False) or source.get("description", "").startswith("Required."),
        "schema": schema,
    }
    if source.get("repeated"):
        result.update(schema={"type": "array", "items": schema}, explode=False)
    return result


def response_schema(source, definitions, schemas):
    if "$ref" in source:
        name = source["$ref"]
        if name not in schemas:
            schemas[name] = {}
            schemas[name] = response_schema(definitions[name], definitions, schemas)
        return {"$ref": "#/components/schemas/" + name}
    result = {k: source[k] for k in ("type", "description", "enum") if k in source}
    if "properties" in source:
        result["properties"] = {
            k: response_schema(v, definitions, schemas) for k, v in source["properties"].items()
        }
    for key in ("items", "additionalProperties"):
        if key in source:
            result[key] = response_schema(source[key], definitions, schemas)
    return result


def document(discovery, app):
    scope = "https://www.googleapis.com/auth/" + app["scope"]
    if not scope.endswith((".readonly", ".read_only")):
        raise ValueError(f"Expected a read-only scope for {discovery['title']}")
    paths = {}
    schemas = {}
    for name, selector in app["methods"].items():
        resource, method = selector.split(".")
        source = discovery["resources"][resource]["methods"][method]
        if scope not in source["scopes"] or source["httpMethod"] != "GET":
            raise ValueError(f"{selector} does not support GET with {scope}")
        parameters = {**source.get("parameters", {}), "fields": discovery["parameters"]["fields"]}
        response = response_schema(source["response"], discovery["schemas"], schemas)
        paths["/" + source["path"]] = {"get": {
            "operationId": name,
            "description": " ".join(filter(None, (source["description"], app.get("usage", {}).get(name)))),
            "parameters": [parameter(k, v) for k, v in parameters.items()],
            "responses": {"200": {
                "description": source["response"]["$ref"],
                "content": {"application/json": {"schema": response}},
            }},
        }}
    return {
        "openapi": "3.0.3",
        "info": {"title": discovery["title"], "version": discovery["version"]},
        "servers": [{"url": discovery["baseUrl"].rstrip("/")}],
        "security": [{"google": [scope]}],
        "components": {"schemas": schemas, "securitySchemes": {"google": {
            "type": "openIdConnect",
            "openIdConnectUrl": "https://accounts.google.com/.well-known/openid-configuration",
        }}},
        "paths": paths,
    }


apps = json.loads(Path(__file__).with_name("apps.json").read_text())
for name, app in apps.items():
    discovery = json.loads((Path(sys.argv[1]) / (app["discovery"] + ".json")).read_text())
    (Path(sys.argv[2]) / (name + ".json")).write_text(json.dumps(document(discovery, app), indent=2) + "\n")
