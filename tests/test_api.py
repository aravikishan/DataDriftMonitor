"""API endpoint tests for DataDriftMonitor."""

import pytest


class TestHealthEndpoint:
    """Tests for GET /api/health."""

    def test_health_returns_ok(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["app"] == "DataDriftMonitor"
        assert "database" in data

    def test_health_includes_counts(self, client):
        resp = client.get("/api/health")
        data = resp.json()
        assert "dataset_count" in data
        assert "job_count" in data
        assert "alert_count" in data


class TestDatasetEndpoints:
    """Tests for dataset CRUD endpoints."""

    def test_create_reference_dataset(self, client, sample_reference_dataset):
        resp = client.post("/api/datasets", json=sample_reference_dataset)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "train_v1"
        assert data["dataset_type"] == "reference"
        assert data["column_count"] == 4
        assert data["id"] > 0

    def test_create_current_dataset(self, client, sample_current_dataset):
        resp = client.post("/api/datasets", json=sample_current_dataset)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "prod_week42"
        assert data["dataset_type"] == "current"

    def test_create_dataset_invalid_type(self, client):
        resp = client.post("/api/datasets", json={
            "name": "bad", "dataset_type": "invalid", "columns": []
        })
        assert resp.status_code == 400

    def test_list_datasets(self, client, sample_reference_dataset, sample_current_dataset):
        client.post("/api/datasets", json=sample_reference_dataset)
        client.post("/api/datasets", json=sample_current_dataset)
        resp = client.get("/api/datasets")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert len(data["datasets"]) == 2

    def test_list_datasets_filter_by_type(self, client, sample_reference_dataset, sample_current_dataset):
        client.post("/api/datasets", json=sample_reference_dataset)
        client.post("/api/datasets", json=sample_current_dataset)
        resp = client.get("/api/datasets?dataset_type=reference")
        data = resp.json()
        assert data["total"] == 1
        assert data["datasets"][0]["dataset_type"] == "reference"

    def test_get_dataset_by_id(self, client, sample_reference_dataset):
        create_resp = client.post("/api/datasets", json=sample_reference_dataset)
        ds_id = create_resp.json()["id"]
        resp = client.get(f"/api/datasets/{ds_id}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "train_v1"

    def test_get_dataset_not_found(self, client):
        resp = client.get("/api/datasets/999")
        assert resp.status_code == 404


class TestDriftEndpoints:
    """Tests for drift comparison endpoints."""

    def _create_datasets(self, client, ref, cur):
        r1 = client.post("/api/datasets", json=ref)
        r2 = client.post("/api/datasets", json=cur)
        return r1.json()["id"], r2.json()["id"]

    def test_run_comparison(self, client, sample_reference_dataset, sample_current_dataset):
        ref_id, cur_id = self._create_datasets(
            client, sample_reference_dataset, sample_current_dataset
        )
        resp = client.post("/api/drift/compare", json={
            "reference_dataset_id": ref_id,
            "current_dataset_id": cur_id,
            "threshold": 0.2,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "completed"
        assert "overall_drift_score" in data
        assert "drift_severity" in data
        assert data["total_feature_count"] == 4

    def test_comparison_not_found_dataset(self, client):
        resp = client.post("/api/drift/compare", json={
            "reference_dataset_id": 999,
            "current_dataset_id": 998,
        })
        assert resp.status_code == 404

    def test_list_jobs(self, client, sample_reference_dataset, sample_current_dataset):
        ref_id, cur_id = self._create_datasets(
            client, sample_reference_dataset, sample_current_dataset
        )
        client.post("/api/drift/compare", json={
            "reference_dataset_id": ref_id, "current_dataset_id": cur_id
        })
        resp = client.get("/api/drift/jobs")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1

    def test_get_job_detail(self, client, sample_reference_dataset, sample_current_dataset):
        ref_id, cur_id = self._create_datasets(
            client, sample_reference_dataset, sample_current_dataset
        )
        job_resp = client.post("/api/drift/compare", json={
            "reference_dataset_id": ref_id, "current_dataset_id": cur_id
        })
        job_id = job_resp.json()["id"]
        resp = client.get(f"/api/drift/jobs/{job_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == job_id

    def test_get_job_features(self, client, sample_reference_dataset, sample_current_dataset):
        ref_id, cur_id = self._create_datasets(
            client, sample_reference_dataset, sample_current_dataset
        )
        job_resp = client.post("/api/drift/compare", json={
            "reference_dataset_id": ref_id, "current_dataset_id": cur_id
        })
        job_id = job_resp.json()["id"]
        resp = client.get(f"/api/drift/jobs/{job_id}/features")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 4
        assert "drifted_count" in data
        for feat in data["features"]:
            assert "psi_score" in feat
            assert "ks_statistic" in feat
            assert "drift_severity" in feat


class TestAlertEndpoints:
    """Tests for alert endpoints."""

    def test_list_alerts_empty(self, client):
        resp = client.get("/api/alerts")
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    def test_alerts_generated_on_drift(self, client, sample_reference_dataset, sample_current_dataset):
        r1 = client.post("/api/datasets", json=sample_reference_dataset)
        r2 = client.post("/api/datasets", json=sample_current_dataset)
        client.post("/api/drift/compare", json={
            "reference_dataset_id": r1.json()["id"],
            "current_dataset_id": r2.json()["id"],
            "threshold": 0.01,  # Low threshold to trigger alerts
        })
        resp = client.get("/api/alerts")
        assert resp.status_code == 200
        assert resp.json()["total"] > 0
