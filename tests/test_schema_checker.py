"""Additional schema checker tests for DataDriftMonitor."""

import pytest

from services.schema_checker import SchemaChecker


class TestSchemaCheckerEdgeCases:
    """Edge case tests for SchemaChecker."""

    def test_empty_schemas(self):
        checker = SchemaChecker()
        changes = checker.detect_changes([], [])
        assert len(changes) == 0

    def test_all_columns_added(self):
        checker = SchemaChecker()
        ref = []
        cur = [
            {"name": "a", "dtype": "float64"},
            {"name": "b", "dtype": "int64"},
        ]
        changes = checker.detect_changes(ref, cur)
        assert len(changes) == 2
        assert all(c["change_type"] == "added" for c in changes)

    def test_all_columns_removed(self):
        checker = SchemaChecker()
        ref = [
            {"name": "a", "dtype": "float64"},
            {"name": "b", "dtype": "int64"},
        ]
        cur = []
        changes = checker.detect_changes(ref, cur)
        assert len(changes) == 2
        assert all(c["change_type"] == "removed" for c in changes)

    def test_multiple_change_types(self):
        checker = SchemaChecker()
        ref = [
            {"name": "a", "dtype": "float64", "nullable": True},
            {"name": "b", "dtype": "int64"},
            {"name": "d", "dtype": "object"},
        ]
        cur = [
            {"name": "a", "dtype": "int64", "nullable": False},
            {"name": "c", "dtype": "float64"},
            {"name": "d", "dtype": "object"},
        ]
        changes = checker.detect_changes(ref, cur)
        types = [c["change_type"] for c in changes]
        assert "type_changed" in types
        assert "nullability_changed" in types
        assert "removed" in types
        assert "added" in types

    def test_summarize_empty(self):
        checker = SchemaChecker()
        summary = checker.summarize_changes([])
        assert "No schema changes" in summary

    def test_compatibility_fully_different(self):
        checker = SchemaChecker()
        ref = [{"name": "a", "dtype": "float64"}]
        cur = [{"name": "b", "dtype": "int64"}]
        score = checker.get_compatibility_score(ref, cur)
        assert score < 0.5
