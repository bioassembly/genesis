"""Check the subset of schema constraints used by the GENESIS data files."""

import re

TYPES = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "boolean": (bool,),
    "number": (float, int),
    "integer": (int,),
}


def schema_errors(value, schema, name):
    kind = schema.get("type")
    if kind and type(value) not in TYPES[kind]:
        yield f"{name}: expected {kind}"
        return
    if "enum" in schema and value not in schema["enum"]:
        yield f"{name}: invalid value"
    if "pattern" in schema and not re.search(schema["pattern"], value):
        yield f"{name}: invalid format"
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for key in schema.get("required", ()):
            if key not in value:
                yield f"{name}: missing {key}"
        for key, item in value.items():
            if key in properties:
                yield from schema_errors(item, properties[key], f"{name}.{key}")
            elif schema.get("additionalProperties") is False:
                yield f"{name}: unexpected {key}"
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            yield from schema_errors(item, schema["items"], f"{name}[{i}]")
