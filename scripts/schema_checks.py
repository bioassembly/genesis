"""Check the subset of schema constraints used by the GENESIS data files."""

import re

TYPES = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "boolean": (bool,),
    "number": (float, int),
    "integer": (int,),
    "null": (type(None),),
}


def _json_key(value):
    # Distinguish bool from int/float (Python treats True == 1) and normalize containers.
    if type(value) is bool:
        return ("bool", value)
    if value is None:
        return ("null", None)
    if type(value) in (int, float):
        return ("number", value)
    if isinstance(value, str):
        return ("string", value)
    if isinstance(value, list):
        return ("array", tuple(_json_key(item) for item in value))
    if isinstance(value, dict):
        return ("object", tuple(sorted((k, _json_key(v)) for k, v in value.items())))
    return ("other", type(value), value)


def schema_errors(value, schema, name):
    kind = schema.get("type")
    if kind is not None:
        allowed = (kind,) if isinstance(kind, str) else tuple(kind)
        if not any(type(value) in TYPES[item] for item in allowed):
            yield f"{name}: expected {' or '.join(allowed)}"
            return
    if "const" in schema and _json_key(value) != _json_key(schema["const"]):
        yield f"{name}: expected {schema['const']!r}"
    if "enum" in schema and not any(_json_key(value) == _json_key(opt) for opt in schema["enum"]):
        yield f"{name}: invalid value"
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            yield f"{name}: length must be at least {schema['minLength']}"
        if "pattern" in schema and not re.search(schema["pattern"], value):
            yield f"{name}: invalid format"
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for key in schema.get("required", ()):
            if key not in value:
                yield f"{name}: missing {key}"
        additional = schema.get("additionalProperties", True)
        for key, item in value.items():
            if key in properties:
                yield from schema_errors(item, properties[key], f"{name}.{key}")
            elif additional is False:
                yield f"{name}: unexpected {key}"
            elif isinstance(additional, dict):
                yield from schema_errors(item, additional, f"{name}.{key}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            minimum = schema["minItems"]
            noun = "item" if minimum == 1 else "items"
            yield f"{name}: requires at least {minimum} {noun}"
        if schema.get("uniqueItems") is True:
            seen = set()
            for i, item in enumerate(value):
                key = _json_key(item)
                if key in seen:
                    yield f"{name}[{i}]: duplicate item"
                else:
                    seen.add(key)
        if "items" in schema:
            for i, item in enumerate(value):
                yield from schema_errors(item, schema["items"], f"{name}[{i}]")
