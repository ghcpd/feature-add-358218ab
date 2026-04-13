"""Synthetic tests for verifying Dict field error reporting when both
key and value validation fail during deserialization.

When a Dict field has both key and value field types specified, and an entry
fails both key and value validation, the error report should include errors
for BOTH the key and the value — not just the key.
"""

import decimal

import pytest

from marshmallow import ValidationError, fields, validate


class TestDictKeyValueErrorReporting:
    """Verify that Dict fields report all validation errors for each entry,
    even when the key is invalid."""

    def test_both_key_and_value_errors_reported_for_invalid_entry(self):
        """When both key type and value type are invalid, both errors
        must appear in the ValidationError for that entry."""
        field = fields.Dict(
            keys=fields.Str(),
            values=fields.Decimal(),
        )
        with pytest.raises(ValidationError) as exc_info:
            field.deserialize({1: "not-a-number"})

        errors = exc_info.value.args[0]
        # The entry with key=1 should have BOTH key and value errors
        assert 1 in errors
        assert "key" in errors[1], (
            "Expected 'key' error for invalid key type, got: " + str(errors[1])
        )
        assert "value" in errors[1], (
            "Expected 'value' error for invalid value type, got: " + str(errors[1])
        )

    def test_key_validation_error_with_value_error_when_validators_fail(self):
        """When key passes type check but fails validators, and value also
        fails validation, both errors should be reported."""
        field = fields.Dict(
            keys=fields.Str(validate=validate.Email()),
            values=fields.Decimal(),
        )
        with pytest.raises(ValidationError) as exc_info:
            field.deserialize({"not-an-email": "not-a-number"})

        errors = exc_info.value.args[0]
        assert "not-an-email" in errors
        assert "key" in errors["not-an-email"], (
            "Expected 'key' validation error, got: " + str(errors["not-an-email"])
        )
        assert "value" in errors["not-an-email"], (
            "Expected 'value' validation error, got: " + str(errors["not-an-email"])
        )

    def test_mixed_entries_with_key_and_value_errors(self):
        """A dict with multiple entries where some have key errors, some have
        value errors, and some have both — all should be reported correctly."""
        field = fields.Dict(
            keys=fields.Str(
                validate=[validate.Email(), validate.Regexp(r".*@test\.com$")]
            ),
            values=fields.Decimal(),
        )

        data = {
            "valid@test.com": 42,       # Both valid → no error
            1: "bar",                    # Invalid key type + invalid value
            "foo": "baz",               # Invalid key (not email) + invalid value
        }

        with pytest.raises(ValidationError) as exc_info:
            field.deserialize(data)

        errors = exc_info.value.args[0]

        # Key 1: should have both key and value errors
        assert 1 in errors
        assert "key" in errors[1]
        assert "value" in errors[1]

        # Key "foo": should have both key and value errors
        assert "foo" in errors
        assert "key" in errors["foo"]
        assert "value" in errors["foo"]

        # Valid entry should not appear in errors
        assert "valid@test.com" not in errors

    def test_value_still_validated_when_key_type_wrong(self):
        """Even when a key's type is wrong (e.g., int instead of str),
        the corresponding value should still be validated and its error reported."""
        field = fields.Dict(
            keys=fields.Str(),
            values=fields.Integer(strict=True),
        )
        with pytest.raises(ValidationError) as exc_info:
            field.deserialize({123: "not-an-int"})

        errors = exc_info.value.args[0]
        assert 123 in errors
        # Must report both key and value errors
        assert "key" in errors[123]
        assert "value" in errors[123]

    def test_error_count_matches_all_invalid_dimensions(self):
        """The total number of error dimensions (key/value) per entry should
        reflect all failures, not just the first one encountered."""
        field = fields.Dict(
            keys=fields.Str(validate=validate.Regexp(r"^[a-z]+$")),
            values=fields.Float(),
        )
        with pytest.raises(ValidationError) as exc_info:
            field.deserialize({"UPPER": "not-float"})

        errors = exc_info.value.args[0]
        assert "UPPER" in errors
        # Should have exactly 2 error dimensions: key + value
        assert len(errors["UPPER"]) == 2
        assert "key" in errors["UPPER"]
        assert "value" in errors["UPPER"]
