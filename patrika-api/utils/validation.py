"""
Response schema validation

A small, dependency-free structural validator. A schema is a plain dict mapping a
field name to its expected Python type (or a nested schema dict, or a
`[schema]`/`[type]` one-element list for arrays). It is deliberately not full
JSON Schema — the goal is a readable, greppable contract for the handful of
fields the tests and the app actually depend on, checked without pulling in
another dependency.

    ARTICLE = {
        "id": str,
        "title": str,
        "publishedAt": str,
        "author": {"name": str},          # nested object
        "tags": [str],                     # array of scalars
        "related": [{"id": str}],          # array of objects
    }
    validate_schema(payload, ARTICLE)

Use `Optional(type)` to allow a key to be null or absent.
"""

from typing import Any, Dict


class SchemaError(AssertionError):
    """Raised when a payload does not match its expected schema."""


class Optional:
    """Marks a schema field as nullable / not required."""

    def __init__(self, expected: Any):
        self.expected = expected


def validate_schema(payload: Any, schema: Any, path: str = "$") -> None:
    """
    Assert that `payload` matches `schema`, raising SchemaError with the exact
    path to the first mismatch.

    Args:
        payload: The decoded JSON value under test
        schema: A type, a nested schema dict, or a one-element list
        path: Internal — the JSON path accumulated so far, for error messages

    Raises:
        SchemaError: On the first structural or type mismatch
    """
    # Nullable wrapper.
    if isinstance(schema, Optional):
        if payload is None:
            return
        return validate_schema(payload, schema.expected, path)

    # Object.
    if isinstance(schema, dict):
        if not isinstance(payload, dict):
            raise SchemaError(f"{path}: expected object, got {type(payload).__name__}")
        for key, expected in schema.items():
            child_path = f"{path}.{key}"
            required = not isinstance(expected, Optional)
            if key not in payload:
                if required:
                    raise SchemaError(f"{child_path}: missing required key")
                continue
            validate_schema(payload[key], expected, child_path)
        return

    # Array — schema is a one-element list describing every item.
    if isinstance(schema, list):
        if not isinstance(payload, list):
            raise SchemaError(f"{path}: expected array, got {type(payload).__name__}")
        item_schema = schema[0]
        for index, item in enumerate(payload):
            validate_schema(item, item_schema, f"{path}[{index}]")
        return

    # Scalar type. bool is excluded from int on purpose (True == 1 in Python).
    if schema is int and isinstance(payload, bool):
        raise SchemaError(f"{path}: expected int, got bool")
    if not isinstance(payload, schema):
        raise SchemaError(
            f"{path}: expected {schema.__name__}, got {type(payload).__name__}"
        )


__all__ = ["SchemaError", "Optional", "validate_schema"]
