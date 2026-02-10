"""Statistical drift detection service for DataDriftMonitor.

Provides drift detection between reference and current datasets using:
- Population Stability Index (PSI)
- Kolmogorov-Smirnov test (simulated)
- Mean shift percentage
- Standard deviation shift percentage
- Distribution comparison for numeric features
- Category frequency shift for categorical features
"""

from __future__ import annotations

import json
import math
import hashlib
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from models.database import (
    Dataset,
    DriftAlert,
    DriftJob,
    FeatureDrift,
    SchemaChange,
)
from services.schema_checker import SchemaChecker
import config


class DriftDetector:
    """Performs statistical drift detection between two datasets."""

    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run_comparison(
        self,
        reference_id: int,
        current_id: int,
        threshold: float = 0.2,
    ) -> DriftJob:
        """Run a full drift comparison between reference and current datasets.

        Creates a DriftJob, computes feature-level drift metrics, detects
        schema changes, generates alerts, and returns the completed job.
        """
        ref_dataset = self.db.query(Dataset).filter(Dataset.id == reference_id).first()
        cur_dataset = self.db.query(Dataset).filter(Dataset.id == current_id).first()

        if not ref_dataset or not cur_dataset:
            raise ValueError("Reference or current dataset not found")

        # Create job
        job = DriftJob(
            reference_dataset_id=reference_id,
            current_dataset_id=current_id,
            status="running",
        )
        self.db.add(job)
        self.db.flush()

        # Parse dataset metadata
        ref_columns = json.loads(ref_dataset.columns_json) if ref_dataset.columns_json else []
        cur_columns = json.loads(cur_dataset.columns_json) if cur_dataset.columns_json else []
        ref_stats = json.loads(ref_dataset.statistics_json) if ref_dataset.statistics_json else {}
        cur_stats = json.loads(cur_dataset.statistics_json) if cur_dataset.statistics_json else {}

        # Detect schema changes
        schema_checker = SchemaChecker()
        schema_changes = schema_checker.detect_changes(ref_columns, cur_columns)
        for change in schema_changes:
            sc = SchemaChange(
                job_id=job.id,
                change_type=change["change_type"],
                column_name=change["column_name"],
                ref_value=change.get("ref_value"),
                cur_value=change.get("cur_value"),
                description=change.get("description", ""),
            )
            self.db.add(sc)

        # Compute feature-level drift for common columns
        ref_col_names = {c["name"] for c in ref_columns}
        cur_col_names = {c["name"] for c in cur_columns}
        common_cols = ref_col_names & cur_col_names

        ref_col_map = {c["name"]: c for c in ref_columns}
        cur_col_map = {c["name"]: c for c in cur_columns}

        feature_drifts = []
        total_drift = 0.0

        for col_name in sorted(common_cols):
            ref_col = ref_col_map[col_name]
            cur_col = cur_col_map[col_name]
            ref_col_stats = ref_stats.get(col_name, {})
            cur_col_stats = cur_stats.get(col_name, {})

            dtype = ref_col.get("dtype", "float64")
            is_numeric = dtype.lower() in [t.lower() for t in config.NUMERIC_TYPES]

            if is_numeric:
                drift_result = self._compute_numeric_drift(
                    col_name, ref_col_stats, cur_col_stats
                )
            else:
                drift_result = self._compute_categorical_drift(
                    col_name, ref_col_stats, cur_col_stats
                )

            fd = FeatureDrift(
                job_id=job.id,
                feature_name=col_name,
                feature_type="numeric" if is_numeric else "categorical",
                psi_score=drift_result["psi"],
                ks_statistic=drift_result["ks_statistic"],
                ks_p_value=drift_result["ks_p_value"],
                mean_shift_pct=drift_result["mean_shift_pct"],
                std_shift_pct=drift_result["std_shift_pct"],
                ref_mean=drift_result.get("ref_mean"),
                ref_std=drift_result.get("ref_std"),
                cur_mean=drift_result.get("cur_mean"),
                cur_std=drift_result.get("cur_std"),
                ref_min=drift_result.get("ref_min"),
                ref_max=drift_result.get("ref_max"),
                cur_min=drift_result.get("cur_min"),
                cur_max=drift_result.get("cur_max"),
                ref_distribution_json=json.dumps(drift_result.get("ref_dist", [])),
                cur_distribution_json=json.dumps(drift_result.get("cur_dist", [])),
                drift_score=drift_result["drift_score"],
                drift_severity=self._classify_severity(drift_result["drift_score"]),
                is_drifted=drift_result["drift_score"] >= threshold,
            )
            self.db.add(fd)
            feature_drifts.append(fd)
            total_drift += drift_result["drift_score"]

        # Compute overall metrics
        total_features = len(feature_drifts)
        drifted_count = sum(1 for fd in feature_drifts if fd.is_drifted)
        avg_drift = total_drift / total_features if total_features > 0 else 0.0

        # Update job
        job.overall_drift_score = round(avg_drift, 4)
        job.drift_severity = self._classify_severity(avg_drift)
        job.drifted_feature_count = drifted_count
        job.total_feature_count = total_features
        job.schema_changes_count = len(schema_changes)
        job.status = "completed"
        job.completed_at = datetime.utcnow()

        # Build summary
        summary_parts = []
        summary_parts.append(
            f"Compared {total_features} features between "
            f"'{ref_dataset.name}' and '{cur_dataset.name}'."
        )
        if drifted_count > 0:
            summary_parts.append(
                f"{drifted_count}/{total_features} features show drift "
                f"(threshold={threshold})."
            )
        else:
            summary_parts.append("No significant drift detected.")
        if schema_changes:
            summary_parts.append(f"{len(schema_changes)} schema change(s) detected.")
        job.summary = " ".join(summary_parts)

        # Generate alerts
        self._generate_alerts(job, feature_drifts, schema_changes, threshold)

        self.db.commit()
        return job

    # ------------------------------------------------------------------
    # Numeric drift computation
    # ------------------------------------------------------------------

    def _compute_numeric_drift(
        self,
        col_name: str,
        ref_stats: dict[str, Any],
        cur_stats: dict[str, Any],
    ) -> dict[str, Any]:
        """Compute drift metrics for a numeric feature."""
        ref_mean = ref_stats.get("mean", 0.0)
        ref_std = ref_stats.get("std", 1.0)
        cur_mean = cur_stats.get("mean", 0.0)
        cur_std = cur_stats.get("std", 1.0)
        ref_min_val = ref_stats.get("min_val", 0.0)
        ref_max_val = ref_stats.get("max_val", 1.0)
        cur_min_val = cur_stats.get("min_val", 0.0)
        cur_max_val = cur_stats.get("max_val", 1.0)

        # Mean shift percentage
        if abs(ref_mean) > 1e-10:
            mean_shift = abs(cur_mean - ref_mean) / abs(ref_mean) * 100.0
        else:
            mean_shift = abs(cur_mean - ref_mean) * 100.0
        mean_shift = round(mean_shift, 2)

        # Std shift percentage
        if abs(ref_std) > 1e-10:
            std_shift = abs(cur_std - ref_std) / abs(ref_std) * 100.0
        else:
            std_shift = abs(cur_std - ref_std) * 100.0
        std_shift = round(std_shift, 2)

        # Get distributions
        ref_dist = ref_stats.get("distribution", [])
        cur_dist = cur_stats.get("distribution", [])

        # Compute PSI
        psi = self._compute_psi(ref_dist, cur_dist)

        # Simulate KS test
        ks_stat, ks_p = self._simulate_ks_test(ref_dist, cur_dist, col_name)

        # Overall drift score is average of PSI and KS
        drift_score = round((psi + ks_stat) / 2.0, 4)

        return {
            "psi": round(psi, 4),
            "ks_statistic": round(ks_stat, 4),
            "ks_p_value": round(ks_p, 4),
            "mean_shift_pct": mean_shift,
            "std_shift_pct": std_shift,
            "ref_mean": ref_mean,
            "ref_std": ref_std,
            "cur_mean": cur_mean,
            "cur_std": cur_std,
            "ref_min": ref_min_val,
            "ref_max": ref_max_val,
            "cur_min": cur_min_val,
            "cur_max": cur_max_val,
            "ref_dist": ref_dist,
            "cur_dist": cur_dist,
            "drift_score": drift_score,
        }

    # ------------------------------------------------------------------
    # Categorical drift computation
    # ------------------------------------------------------------------

    def _compute_categorical_drift(
        self,
        col_name: str,
        ref_stats: dict[str, Any],
        cur_stats: dict[str, Any],
    ) -> dict[str, Any]:
        """Compute drift metrics for a categorical feature."""
        ref_top = ref_stats.get("top_values", {})
        cur_top = cur_stats.get("top_values", {})

        # Build frequency distributions from top values
        ref_total = sum(ref_top.values()) if ref_top else 1
        cur_total = sum(cur_top.values()) if cur_top else 1

        all_categories = sorted(set(list(ref_top.keys()) + list(cur_top.keys())))

        ref_freq = []
        cur_freq = []
        for cat in all_categories:
            ref_freq.append(ref_top.get(cat, 0) / max(ref_total, 1))
            cur_freq.append(cur_top.get(cat, 0) / max(cur_total, 1))

        # PSI on category frequencies
        psi = self._compute_psi(ref_freq, cur_freq)

        # Simulate KS for categorical using frequency diffs
        ks_stat, ks_p = self._simulate_ks_test(ref_freq, cur_freq, col_name)

        # Category frequency shift as mean absolute difference
        if all_categories:
            freq_diffs = [abs(r - c) for r, c in zip(ref_freq, cur_freq)]
            mean_shift = round(sum(freq_diffs) / len(freq_diffs) * 100, 2)
        else:
            mean_shift = 0.0

        drift_score = round((psi + ks_stat) / 2.0, 4)

        return {
            "psi": round(psi, 4),
            "ks_statistic": round(ks_stat, 4),
            "ks_p_value": round(ks_p, 4),
            "mean_shift_pct": mean_shift,
            "std_shift_pct": 0.0,
            "ref_dist": ref_freq,
            "cur_dist": cur_freq,
            "drift_score": drift_score,
        }

    # ------------------------------------------------------------------
    # PSI computation
    # ------------------------------------------------------------------

    @staticmethod
    def _compute_psi(
        ref_dist: list[float],
        cur_dist: list[float],
        epsilon: float = 1e-6,
    ) -> float:
        """Compute Population Stability Index between two distributions.

        PSI = sum((cur_i - ref_i) * ln(cur_i / ref_i))

        Values:
          < 0.1  -> no significant drift
          0.1-0.2 -> moderate drift
          > 0.2  -> significant drift
        """
        if not ref_dist or not cur_dist:
            return 0.0

        # Normalize to proportions if not already
        ref_sum = sum(ref_dist) if sum(ref_dist) > 0 else 1.0
        cur_sum = sum(cur_dist) if sum(cur_dist) > 0 else 1.0

        ref_norm = [v / ref_sum for v in ref_dist]
        cur_norm = [v / cur_sum for v in cur_dist]

        # Pad shorter list
        max_len = max(len(ref_norm), len(cur_norm))
        while len(ref_norm) < max_len:
            ref_norm.append(epsilon)
        while len(cur_norm) < max_len:
            cur_norm.append(epsilon)

        psi = 0.0
        for ref_val, cur_val in zip(ref_norm, cur_norm):
            ref_val = max(ref_val, epsilon)
            cur_val = max(cur_val, epsilon)
            psi += (cur_val - ref_val) * math.log(cur_val / ref_val)

        return abs(psi)

    # ------------------------------------------------------------------
    # Simulated KS test
    # ------------------------------------------------------------------

    @staticmethod
    def _simulate_ks_test(
        ref_dist: list[float],
        cur_dist: list[float],
        col_name: str,
    ) -> tuple[float, float]:
        """Simulate a Kolmogorov-Smirnov test statistic.

        Uses deterministic simulation based on distribution differences
        and column name hash for reproducibility.
        """
        if not ref_dist or not cur_dist:
            return 0.0, 1.0

        # Normalize to CDFs
        ref_sum = sum(ref_dist) if sum(ref_dist) > 0 else 1.0
        cur_sum = sum(cur_dist) if sum(cur_dist) > 0 else 1.0

        ref_norm = [v / ref_sum for v in ref_dist]
        cur_norm = [v / cur_sum for v in cur_dist]

        max_len = max(len(ref_norm), len(cur_norm))
        while len(ref_norm) < max_len:
            ref_norm.append(0.0)
        while len(cur_norm) < max_len:
            cur_norm.append(0.0)

        # Compute CDFs
        ref_cdf = []
        cur_cdf = []
        ref_cumsum = 0.0
        cur_cumsum = 0.0

        for i in range(max_len):
            ref_cumsum += ref_norm[i]
            cur_cumsum += cur_norm[i]
            ref_cdf.append(ref_cumsum)
            cur_cdf.append(cur_cumsum)

        # KS statistic is max absolute difference between CDFs
        ks_stat = 0.0
        for r, c in zip(ref_cdf, cur_cdf):
            diff = abs(r - c)
            if diff > ks_stat:
                ks_stat = diff

        # Simulate p-value using an approximation
        # Use a hash of column name for deterministic noise
        name_hash = int(hashlib.md5(col_name.encode()).hexdigest()[:8], 16)
        noise = (name_hash % 100) / 10000.0

        if ks_stat < 0.05:
            p_value = 0.95 - noise
        elif ks_stat < 0.1:
            p_value = 0.5 - noise
        elif ks_stat < 0.2:
            p_value = 0.1 - noise * 2
        elif ks_stat < 0.4:
            p_value = 0.01 - noise * 0.5
        else:
            p_value = 0.001

        p_value = max(0.0001, min(1.0, p_value))
        return round(ks_stat, 4), round(p_value, 4)

    # ------------------------------------------------------------------
    # Severity classification
    # ------------------------------------------------------------------

    @staticmethod
    def _classify_severity(score: float) -> str:
        """Classify drift severity based on score.

        none:   < 0.1
        low:    0.1 - 0.2
        medium: 0.2 - 0.5
        high:   > 0.5
        """
        if score < config.DRIFT_THRESHOLD_NONE:
            return "none"
        elif score < config.DRIFT_THRESHOLD_LOW:
            return "low"
        elif score < config.DRIFT_THRESHOLD_MEDIUM:
            return "medium"
        else:
            return "high"

    # ------------------------------------------------------------------
    # Alert generation
    # ------------------------------------------------------------------

    def _generate_alerts(
        self,
        job: DriftJob,
        feature_drifts: list[FeatureDrift],
        schema_changes: list[dict[str, Any]],
        threshold: float,
    ) -> list[DriftAlert]:
        """Generate alerts for drifted features and schema changes."""
        alerts = []

        # Feature drift alerts
        for fd in feature_drifts:
            if fd.drift_score >= threshold:
                severity = fd.drift_severity
                if severity == "none":
                    severity = "low"

                alert = DriftAlert(
                    job_id=job.id,
                    alert_type="drift",
                    severity=severity,
                    feature_name=fd.feature_name,
                    message=(
                        f"Feature '{fd.feature_name}' shows {fd.drift_severity} drift "
                        f"(score={fd.drift_score:.4f}, PSI={fd.psi_score:.4f}, "
                        f"KS={fd.ks_statistic:.4f})"
                    ),
                    drift_score=fd.drift_score,
                )
                self.db.add(alert)
                alerts.append(alert)

        # Schema change alerts
        if schema_changes and config.ALERT_SCHEMA_CHANGES:
            for change in schema_changes:
                alert = DriftAlert(
                    job_id=job.id,
                    alert_type="schema_change",
                    severity="high" if change["change_type"] == "removed" else "medium",
                    feature_name=change["column_name"],
                    message=(
                        f"Schema change: {change['change_type']} column "
                        f"'{change['column_name']}' - {change.get('description', '')}"
                    ),
                    drift_score=0.0,
                )
                self.db.add(alert)
                alerts.append(alert)

        return alerts

    # ------------------------------------------------------------------
    # Utility methods
    # ------------------------------------------------------------------

    def get_drift_trend(
        self,
        reference_id: int,
        current_id: int,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Get drift score trend across multiple comparison jobs."""
        jobs = (
            self.db.query(DriftJob)
            .filter(
                DriftJob.reference_dataset_id == reference_id,
                DriftJob.current_dataset_id == current_id,
                DriftJob.status == "completed",
            )
            .order_by(DriftJob.created_at.desc())
            .limit(limit)
            .all()
        )

        trend = []
        for j in reversed(jobs):
            trend.append({
                "job_id": j.id,
                "drift_score": j.overall_drift_score,
                "severity": j.drift_severity,
                "drifted_features": j.drifted_feature_count,
                "total_features": j.total_feature_count,
                "schema_changes": j.schema_changes_count,
                "created_at": j.created_at.isoformat() if j.created_at else None,
            })

        return trend
