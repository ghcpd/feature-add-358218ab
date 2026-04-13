# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "marshmallow",
#     "packaging>=17.0",
# ]
# ///
import json
import sys
from pprint import pprint

from packaging import version

from marshmallow import INCLUDE, Schema, ValidationError, fields, post_load, pre_load, validate
from marshmallow.utils import camel_to_snake


class Version(fields.Field[version.Version]):
    """Version field that deserializes to a Version object."""

    def _deserialize(self, value, *args, **kwargs):
        try:
            return version.Version(value)
        except version.InvalidVersion as e:
            raise ValidationError("Not a valid version.") from e

    def _serialize(self, value, *args, **kwargs):
        return str(value)


class PersonSchema(Schema):
    """Schema for author/contributor entries in package.json.

    Supports both object form and string form (e.g. "Name <email> (url)").
    """

    name = fields.Str(required=True)
    email = fields.Email(required=False)
    url = fields.URL(required=False)

    class Meta:
        unknown = INCLUDE


class RepositorySchema(Schema):
    """Schema for the repository field in package.json."""

    type = fields.Str(required=True)
    url = fields.URL(required=True)
    directory = fields.Str(required=False)


class BugsSchema(Schema):
    """Schema for the bugs field in package.json."""

    url = fields.URL(required=False)
    email = fields.Email(required=False)


def _validate_dependency_entry(key, value):
    """Validate that dependency entries have non-empty package names and constraints."""
    if not key or not key.strip():
        raise ValidationError("Dependency package name must not be empty.")
    if key.startswith("_"):
        raise ValidationError("Dependency package name must not start with underscore.")


class PackageSchema(Schema):
    name = fields.Str(required=True)
    version = Version(required=True)
    description = fields.Str(required=True)
    main = fields.Str(required=False)
    homepage = fields.URL(required=False)
    scripts = fields.Dict(keys=fields.Str(), values=fields.Str())
    license = fields.Str(required=True)
    dependencies = fields.Dict(
        keys=fields.Str(),
        values=fields.Str(validate=validate.SemVerConstraint()),
        required=False,
        entry_validator=_validate_dependency_entry,
    )
    dev_dependencies = fields.Dict(
        keys=fields.Str(),
        values=fields.Str(validate=validate.SemVerConstraint()),
        required=False,
        data_key="devDependencies",
        entry_validator=_validate_dependency_entry,
    )
    keywords = fields.List(fields.Str(), required=False)
    files = fields.List(fields.Str(), required=False)
    author = fields.Nested(PersonSchema, required=False)
    contributors = fields.List(fields.Nested(PersonSchema), required=False)
    repository = fields.Nested(RepositorySchema, required=False)
    bugs = fields.Nested(BugsSchema, required=False)
    engines = fields.Dict(keys=fields.Str(), values=fields.Str(), required=False)
    private = fields.Boolean(required=False)

    class Meta:
        # Include unknown fields in the deserialized output
        unknown = INCLUDE

    @pre_load
    def normalize_keys(self, data, **kwargs):
        """Normalize camelCase keys to snake_case for known fields."""
        normalized = {}
        field_data_keys = {
            f.data_key for f in self.fields.values() if f.data_key is not None
        }
        for key, value in data.items():
            snake_key = camel_to_snake(key)
            # Only normalize if the snake_case version matches a declared field
            # and the key isn't already an explicit data_key mapping
            if snake_key in self.fields and key not in field_data_keys and key != snake_key:
                normalized[snake_key] = value
            else:
                normalized[key] = value
        return normalized

    @post_load
    def build_display_name(self, data, **kwargs):
        """Add a computed display_name field combining name and version."""
        name = data.get("name", "")
        ver = data.get("version")
        if ver is not None:
            data["display_name"] = f"{name}@{ver}"
        return data


if __name__ == "__main__":
    pkg = json.load(sys.stdin)
    try:
        result = PackageSchema().load(pkg)
        pprint(result)
    except ValidationError as error:
        print("ERROR: package.json is invalid")
        pprint(error.messages)
        sys.exit(1)
