"""Database model tests for DataDriftMonitor."""

import json

import pytest

from models.database import (
    Dataset,
    DriftAlert,
    DriftJob,
    FeatureDrift,
    SchemaChange,
)


class TestDatasetModel:
    """Tests for the Dataset ORM model."""

    def test_create_dataset(self, db_session):
        ds = Dataset(
            name="test_dataset",
            description="A test dataset",
            dataset_type="reference",
            row_count=1000,
            column_count=5,
            columns_json=json.dumps([{"name": "col1", "dtype": "float64"}]),
            statistics_json=json.dumps({"col1": {"mean": 1.0}}),
        )
        db_session.add(ds)
        db_session.commit()

        fetched = db_session.query(Dataset).first()
        assert fetched.name == "test_dataset"
        assert fetched.dataset_type == "reference"
        assert fetched.row_count == 1000

    def test_dataset_repr(self, db_session):
        ds = Dataset(name="repr_test", dataset_type="current")
        db_session.add(ds)
        db_session.commit()
        assert "repr_test" in repr(ds)
        assert "current" in repr(ds)


class TestDriftJobModel:
    """Tests for the DriftJob ORM model."""

    def test_create_job(self, db_session):
        ref = Dataset(name="ref", dataset_type="reference")
        cur = Dataset(name="cur", dataset_type="current")
        db_session.add_all([ref, cur])
        db_session.flush()

        job = DriftJob(
            reference_dataset_id=ref.id,
            current_dataset_id=cur.id,
            status="completed",
            overall_drift_score=0.35,
            drift_severity="medium",
        )
        db_session.add(job)
        db_session.commit()

        fetched = db_session.query(DriftJob).first()
        assert fetched.status == "completed"
        assert fetched.overall_drift_score == 0.35

    def test_job_relationships(self, db_session):
        ref = Dataset(name="ref", dataset_type="reference")
        cur = Dataset(name="cur", dataset_type="current")
        db_session.add_all([ref, cur])
        db_session.flush()

        job = DriftJob(reference_dataset_id=ref.id, current_dataset_id=cur.id)
        db_session.add(job)
        db_session.flush()

        fd = FeatureDrift(job_id=job.id, feature_name="col1", drift_score=0.5)
        alert = DriftAlert(
            job_id=job.id, alert_type="drift", message="test alert"
        )
        sc = SchemaChange(
            job_id=job.id, change_type="added", column_name="new_col"
        )
        db_session.add_all([fd, alert, sc])
        db_session.commit()

        assert len(job.feature_drifts) == 1
        assert len(job.alerts) == 1
        assert len(job.schema_changes) == 1


class TestFeatureDriftModel:
    """Tests for the FeatureDrift ORM model."""

    def test_feature_drift_fields(self, db_session):
        ref = Dataset(name="ref", dataset_type="reference")
        cur = Dataset(name="cur", dataset_type="current")
        db_session.add_all([ref, cur])
        db_session.flush()

        job = DriftJob(reference_dataset_id=ref.id, current_dataset_id=cur.id)
        db_session.add(job)
        db_session.flush()

        fd = FeatureDrift(
            job_id=job.id,
            feature_name="age",
            feature_type="numeric",
            psi_score=0.15,
            ks_statistic=0.12,
            drift_score=0.135,
            drift_severity="low",
            is_drifted=True,
        )
        db_session.add(fd)
        db_session.commit()

        fetched = db_session.query(FeatureDrift).first()
        assert fetched.feature_name == "age"
        assert fetched.psi_score == 0.15
        assert fetched.is_drifted is True
