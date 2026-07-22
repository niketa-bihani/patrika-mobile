"""
Scaffolding tests — no network required.

These prove the layer's own machinery (schema validator, token-path digging)
before any endpoint exists, so a bare `pytest` here is never entirely skips and
the helpers the endpoint tests lean on are known-good.
"""

import pytest

from client.auth import _dig
from utils.validation import Optional, SchemaError, validate_schema


@pytest.mark.smoke
class TestSchemaValidator:
    """The dependency-free response validator."""

    def test_accepts_a_matching_object(self):
        schema = {"id": str, "views": int, "author": {"name": str}, "tags": [str]}
        payload = {"id": "a1", "views": 10, "author": {"name": "Desk"}, "tags": ["x", "y"]}
        validate_schema(payload, schema)  # must not raise

    def test_rejects_a_wrong_type_with_a_path(self):
        with pytest.raises(SchemaError) as exc:
            validate_schema({"id": 1}, {"id": str})
        assert "$.id" in str(exc.value)

    def test_rejects_a_missing_required_key(self):
        with pytest.raises(SchemaError) as exc:
            validate_schema({}, {"id": str})
        assert "missing required key" in str(exc.value)

    def test_optional_key_may_be_absent_or_null(self):
        validate_schema({}, {"slug": Optional(str)})
        validate_schema({"slug": None}, {"slug": Optional(str)})
        validate_schema({"slug": "hi"}, {"slug": Optional(str)})

    def test_bool_is_not_accepted_as_int(self):
        # Guards against Python's True == 1 masking a type mismatch.
        with pytest.raises(SchemaError):
            validate_schema({"n": True}, {"n": int})

    def test_array_items_are_each_validated(self):
        with pytest.raises(SchemaError) as exc:
            validate_schema({"tags": ["ok", 2]}, {"tags": [str]})
        assert "$.tags[1]" in str(exc.value)


@pytest.mark.smoke
class TestTokenPath:
    """Dotted-path extraction used to read tokens out of a login response."""

    def test_reads_a_top_level_field(self):
        assert _dig({"accessToken": "t"}, "accessToken") == "t"

    def test_reads_a_nested_field(self):
        assert _dig({"data": {"tokens": {"access": "t"}}}, "data.tokens.access") == "t"

    def test_missing_path_returns_none(self):
        assert _dig({"data": {}}, "data.tokens.access") is None
