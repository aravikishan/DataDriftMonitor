"""Drift detector service tests for DataDriftMonitor."""

import json

import pytest

from models.database import Dataset, DriftJob, FeatureDrift, DriftAlert
from services.drift_detector import DriftDetector


class TestPSIComputation:
    """Tests for PSI computation."""

    def test_identical_distributions(self):
        dist = [0.1, 0.2, 0.3, 0.25, 0.15]
        psi = DriftDetector._compute_psi(dist, dist)
        assert psi < 0.01  # Should be near zero

    def test_different_distributions(self):
        ref = [0.3, 0.3, 0.2, 0.1, 0.1]
        cur = [0.1, 0.1, 0.2, 0.3, 0.3]
        psi = DriftDetector._compute_psi(ref, cur)
        assert psi > 0.1  # Should show drift

    def test_empty_distributions(self):
        assert DriftDetector._compute_psi([], []) == 0.0
        assert DriftDetector._compute_psi([0.5, 0.5], []) == 0.0


class TestKSSimulation:
    """Tests for KS test simulation."""

    def test_identical_returns_low_stat(self):
        dist = [0.2, 0.2, 0.2, 0.2, 0.2]
        stat, p = DriftDetector._simulate_ks_test(dist, dist, "test_col")
        assert stat < 0.05
        assert p > 0.5

    def test_different_returns_higher_stat(self):
        ref = [0.5, 0.3, 0.1, 0.05, 0.05]
        cur = [0.05, 0.05, 0.1, 0.3, 0.5]
        stat, p = DriftDetector._simulate_ks_test(ref, cur, "shifted_col")
        assert stat > 0.1

    def test_empty_returns_zero(self):
        stat, p = DriftDetector._simulate_ks_test([], [], "empty")
        assert stat == 0.0
        assert p == 1.0

    def test_deterministic_with_same_name(self):
        ref = [0.3, 0.3, 0.2, 0.1, 0.1]
        cur = [0.1, 0.15, 0.25, 0.25, 0.25]
        s1, p1 = DriftDetector._simulate_ks_test(ref, cur, "col_x")
        s2, p2 = DriftDetector._simulate_ks_test(ref, cur, "col_x")
        assert s1 == s2
        assert p1 == p2


class TestSeverityClassification:
    """Tests for severity classification."""

    def test_none_severity(self):
        assert DriftDetector._classify_severity(0.05) == "none"

    def test_low_severity(self):
        assert DriftDetector._classify_severity(0.15) == "low"

    def test_medium_severity(self):
        assert DriftDetector._classify_severity(0.35) == "medium"

    def test_high_severity(self):
        assert DriftDetector._classify_severity(0.65) == "high"

    def test_boundary_none_low(self):
        assert DriftDetector._classify_severity(0.1) == "low"

    def test_boundary_low_medium(self):
        assert DriftDetector._classify_severity(0.2) == "medium"

    def test_boundary_medium_high(self):
        assert DriftDetector._classify_severity(0.5) == "high"


class TestDriftDetectorIntegration:
    """Integration tests for drift detection."""

    def test_run_comparison(self, db_session):
        ref = Dataset(
            name="ref_ds",
            dataset_type="reference",
            row_count=1000,
            column_count=2,
            columns_json=json.dumps([
                {"name": "age", "dtype": "float64", "nullable": False},
                {"name": "income", "dtype": "float64", "nullable": False},
            ]),
            statistics_json=json.dumps({
                "age": {
                    "mean": 35.0, "std": 10.0, "min_val": 18.0, "max_val": 80.0,
                    "distribution": [0.1, 0.15, 0.2, 0.2, 0.15, 0.1, 0.05, 0.03, 0.01, 0.01],
                },
                "income": {
                    "mean": 50000.0, "std": 15000.0, "min_val": 20000.0, "max_val": 150000.0,
                    "distribution": [0.05, 0.1, 0.15, 0.2, 0.2, 0.15, 0.08, 0.04, 0.02, 0.01],
                },
            }),
        )
        cur = Dataset(
            name="cur_ds",
            dataset_type="current",
            row_count=900,
            column_count=2,
            columns_json=json.dumps([
                {"name": "age", "dtype": "float64", "nullable": False},
                {"name": "income", "dtype": "float64", "nullable": False},
            ]),
            statistics_json=json.dumps({
                "age": {
                    "mean": 40.0, "std": 12.0, "min_val": 20.0, "max_val": 85.0,
                    "distribution": [0.05, 0.1, 0.15, 0.2, 0.2, 0.12, 0.08, 0.05, 0.03, 0.02],
                },
                "income": {
                    "mean": 60000.0, "std": 18000.0, "min_val": 25000.0, "max_val": 180000.0,
                    "distribution": [0.03, 0.06, 0.1, 0.15, 0.2, 0.18, 0.12, 0.08, 0.05, 0.03],
                },
            }),
        )
        db_session.add_all([ref, cur])
        db_session.flush()

        detector = DriftDetector(db_session)
        job = detector.run_comparison(ref.id, cur.id, threshold=0.2)

        assert job.status == "completed"
        assert job.total_feature_count == 2
        assert job.overall_drift_score >= 0.0
        assert job.drift_severity in ("none", "low", "medium", "high")

    def test_comparison_nonexistent_dataset(self, db_session):
        detector = DriftDetector(db_session)
        with pytest.raises(ValueError):
            detector.run_comparison(999, 998)
