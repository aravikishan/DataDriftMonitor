"""Service-level tests for DataDriftMonitor."""

import json

import pytest

from models.database import Dataset, DriftJob, FeatureDrift, DriftAlert
from services.drift_detector import DriftDetector
from services.schema_checker import SchemaChecker


class TestSchemaChecker:
    """Tests for the SchemaChecker service."""

    def test_no_changes(self):
        checker = SchemaChecker()
        cols = [{"name": "a", "dtype": "float64", "nullable": True}]
        changes = checker.detect_changes(cols, cols)
        assert len(changes) == 0

    def test_detect_added_column(self):
        checker = SchemaChecker()
        ref = [{"name": "a", "dtype": "float64"}]
        cur = [{"name": "a", "dtype": "float64"}, {"name": "b", "dtype": "int64"}]
        changes = checker.detect_changes(ref, cur)
        assert len(changes) == 1
        assert changes[0]["change_type"] == "added"
        assert changes[0]["column_name"] == "b"

    def test_detect_removed_column(self):
        checker = SchemaChecker()
        ref = [{"name": "a", "dtype": "float64"}, {"name": "b", "dtype": "int64"}]
        cur = [{"name": "a", "dtype": "float64"}]
        changes = checker.detect_changes(ref, cur)
        assert len(changes) == 1
        assert changes[0]["change_type"] == "removed"

    def test_detect_type_change(self):
        checker = SchemaChecker()
        ref = [{"name": "a", "dtype": "float64"}]
        cur = [{"name": "a", "dtype": "int64"}]
        changes = checker.detect_changes(ref, cur)
        assert len(changes) == 1
        assert changes[0]["change_type"] == "type_changed"

    def test_detect_nullability_change(self):
        checker = SchemaChecker()
        ref = [{"name": "a", "dtype": "float64", "nullable": True}]
        cur = [{"name": "a", "dtype": "float64", "nullable": False}]
        changes = checker.detect_changes(ref, cur)
        assert len(changes) == 1
        assert changes[0]["change_type"] == "nullability_changed"

    def test_summarize_changes(self):
        checker = SchemaChecker()
        ref = [{"name": "a", "dtype": "float64"}, {"name": "b", "dtype": "int64"}]
        cur = [{"name": "a", "dtype": "int64"}, {"name": "c", "dtype": "object"}]
        changes = checker.detect_changes(ref, cur)
        summary = checker.summarize_changes(changes)
        assert "Added" in summary or "Removed" in summary or "Type" in summary

    def test_compatibility_score_identical(self):
        checker = SchemaChecker()
        cols = [{"name": "a"}, {"name": "b"}]
        assert checker.get_compatibility_score(cols, cols) == 1.0

    def test_compatibility_score_with_changes(self):
        checker = SchemaChecker()
        ref = [{"name": "a", "dtype": "float64"}, {"name": "b", "dtype": "int64"}]
        cur = [{"name": "a", "dtype": "float64"}]
        score = checker.get_compatibility_score(ref, cur)
        assert 0.0 <= score < 1.0
