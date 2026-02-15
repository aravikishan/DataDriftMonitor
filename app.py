"""FastAPI application entry point for DataDriftMonitor.

Data Drift Monitor - Schema and Statistical Drift Detection for ML Datasets.
Monitors schema and statistical drift between reference and current datasets
using PSI, KS test simulation, mean/std shift detection, and schema change
detection.

NOTE: This module does NOT call app.run() / uvicorn.run().
Start via: uvicorn app:app --host 0.0.0.0 --port 8038
"""

from __future__ import annotations

import json
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

import config
from models.database import init_db, SessionLocal, Dataset, DriftJob
from routes.api import router as api_router
from routes.views import router as views_router

app = FastAPI(
    title=config.APP_NAME,
    version=config.APP_VERSION,
    description=config.APP_DESCRIPTION,
)

# Mount static files
app.mount("/static", StaticFiles(directory="frontend/static"), name="static")

# Include routers
app.include_router(api_router)
app.include_router(views_router)


@app.on_event("startup")
async def startup_event():
    """Initialize database and seed data on startup."""
    init_db()
    _seed_if_empty()


def _seed_if_empty() -> None:
    """Load seed data if the database is empty."""
    db = SessionLocal()
    try:
        count = db.query(Dataset).count()
        if count > 0:
            return

        seed_path = config.SEED_DATA_PATH
        if not os.path.exists(seed_path):
            return

        with open(seed_path, "r") as fh:
            seed = json.load(fh)

        # Import datasets
        from models.database import (
            DriftAlert,
            DriftJob,
            FeatureDrift,
            SchemaChange,
        )

        dataset_id_map = {}
        for ds_data in seed.get("datasets", []):
            ds = Dataset(
                name=ds_data["name"],
                description=ds_data.get("description", ""),
                dataset_type=ds_data["dataset_type"],
                row_count=ds_data.get("row_count", 0),
                column_count=ds_data.get("column_count", 0),
                columns_json=json.dumps(ds_data.get("columns", [])),
                statistics_json=json.dumps(ds_data.get("statistics", {})),
            )
            db.add(ds)
            db.flush()
            dataset_id_map[ds_data.get("seed_id", ds_data["name"])] = ds.id

        # Import drift jobs
        for job_data in seed.get("drift_jobs", []):
            ref_key = job_data.get("reference_seed_id", "")
            cur_key = job_data.get("current_seed_id", "")
            ref_id = dataset_id_map.get(ref_key, 1)
            cur_id = dataset_id_map.get(cur_key, 2)

            job = DriftJob(
                reference_dataset_id=ref_id,
                current_dataset_id=cur_id,
                status=job_data.get("status", "completed"),
                overall_drift_score=job_data.get("overall_drift_score", 0.0),
                drift_severity=job_data.get("drift_severity", "none"),
                drifted_feature_count=job_data.get("drifted_feature_count", 0),
                total_feature_count=job_data.get("total_feature_count", 0),
                schema_changes_count=job_data.get("schema_changes_count", 0),
                summary=job_data.get("summary", ""),
            )
            db.add(job)
            db.flush()

            # Import feature drifts
            for fd_data in job_data.get("feature_drifts", []):
                fd = FeatureDrift(
                    job_id=job.id,
                    feature_name=fd_data["feature_name"],
                    feature_type=fd_data.get("feature_type", "numeric"),
                    psi_score=fd_data.get("psi_score", 0.0),
                    ks_statistic=fd_data.get("ks_statistic", 0.0),
                    ks_p_value=fd_data.get("ks_p_value", 1.0),
                    mean_shift_pct=fd_data.get("mean_shift_pct", 0.0),
                    std_shift_pct=fd_data.get("std_shift_pct", 0.0),
                    ref_mean=fd_data.get("ref_mean"),
                    ref_std=fd_data.get("ref_std"),
                    cur_mean=fd_data.get("cur_mean"),
                    cur_std=fd_data.get("cur_std"),
                    ref_min=fd_data.get("ref_min"),
                    ref_max=fd_data.get("ref_max"),
                    cur_min=fd_data.get("cur_min"),
                    cur_max=fd_data.get("cur_max"),
                    ref_distribution_json=json.dumps(fd_data.get("ref_distribution", [])),
                    cur_distribution_json=json.dumps(fd_data.get("cur_distribution", [])),
                    drift_score=fd_data.get("drift_score", 0.0),
                    drift_severity=fd_data.get("drift_severity", "none"),
                    is_drifted=fd_data.get("is_drifted", False),
                )
                db.add(fd)

            # Import schema changes
            for sc_data in job_data.get("schema_changes", []):
                sc = SchemaChange(
                    job_id=job.id,
                    change_type=sc_data["change_type"],
                    column_name=sc_data["column_name"],
                    ref_value=sc_data.get("ref_value"),
                    cur_value=sc_data.get("cur_value"),
                    description=sc_data.get("description", ""),
                )
                db.add(sc)

            # Import alerts
            for alert_data in job_data.get("alerts", []):
                alert = DriftAlert(
                    job_id=job.id,
                    alert_type=alert_data.get("alert_type", "drift"),
                    severity=alert_data.get("severity", "low"),
                    feature_name=alert_data.get("feature_name"),
                    message=alert_data.get("message", ""),
                    drift_score=alert_data.get("drift_score", 0.0),
                    acknowledged=alert_data.get("acknowledged", False),
                )
                db.add(alert)

        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()
