"""Shared test setup.

Importing `app.db.base` registers every model with SQLAlchemy's mapper
registry. Without it, a test that builds a real ORM object (rather than a mock)
triggers mapper configuration against a half-populated registry and fails with
"expression 'User' failed to locate a name" — the relationship is fine, the
class just has not been imported yet.
"""

from __future__ import annotations

import app.db.base  # noqa: F401  (imported for its side effect: model registration)
