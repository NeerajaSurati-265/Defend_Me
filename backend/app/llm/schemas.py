"""Turn a Pydantic model into the strict JSON schema that providers accept."""

from typing import Any

from pydantic import BaseModel

_KEEP = {"type", "properties", "items", "enum", "description", "anyOf", "const"}


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    raw = model.model_json_schema()
    definitions = raw.get("$defs", {})

    def clean(node: dict[str, Any]) -> dict[str, Any]:
        if "$ref" in node:
            return clean(definitions[node["$ref"].rsplit("/", 1)[1]])
        result = {key: value for key, value in node.items() if key in _KEEP}
        if "properties" in result:
            result["properties"] = {name: clean(child) for name, child in result["properties"].items()}
            result["required"] = list(result["properties"])
            result["additionalProperties"] = False
        if "items" in result:
            result["items"] = clean(result["items"])
        if "anyOf" in result:
            result["anyOf"] = [clean(child) for child in result["anyOf"]]
        return result

    return clean(raw)
