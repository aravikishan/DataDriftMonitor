"""REST API routes for DataDriftMonitor."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from models.database import (
    Dataset,
    DriftAlert,
    DriftJob,
    FeatureDrift,
    SchemaChange,
    get_db,
)
from models.schemas import (
    AlertListResponse,
    DatasetCreate,
    DatasetListResponse,
    DatasetResponse,
    DriftAlertResponse,
    DriftCompareRequest,
    DriftJobListResponse,
    DriftJobResponse,
    FeatureDriftListResponse,
    FeatureDriftResponse,
    HealthResponse,
    SchemaChangeResponse,
)
from services.drift_detector import DriftDetector

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


@router.get("/health", response_model=HealthResponse, tags=["health"])
def health_check(db: Session = Depends(get_db)):
    """Health check endpoint."""
    try:
        dataset_count = db.query(Dataset).count()
        job_count = db.query(DriftJob).count()
        alert_count = db.query(DriftAlert).count()
        db_status = "connected"
    except Exception:
        dataset_count = 0
        job_count = 0
        alert_count = 0
        db_status = "error"

    return HealthResponse(
        status="healthy",
        database=db_status,
        dataset_count=dataset_count,
        job_count=job_count,
        alert_count=alert_count,
    )


# ---------------------------------------------------------------------------
# Datasets
# ---------------------------------------------------------------------------


@router.post("/datasets", response_model=DatasetResponse, tags=["datasets"])
def create_dataset(payload: DatasetCreate, db: Session = Depends(get_db)):
    """Register a reference or current dataset with column metadata."""
    if payload.dataset_type not in ("reference", "current"):
        raise HTTPException(
            status_code=400,
            detail="dataset_type must be 'reference' or 'current'",
        )

    columns_json = json.dumps([c.model_dump() for c in payload.columns])
    stats_dict = {}
    for s in payload.statistics:
        stats_dict[s.name] = s.model_dump()
    statistics_json = json.dumps(stats_dict)

    dataset = Dataset(
        name=payload.name,
        description=payload.description,
        dataset_type=payload.dataset_type,
        row_count=payload.row_count,
        column_count=len(payload.columns),
        columns_json=columns_json,
        statistics_json=statistics_json,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    columns = json.loads(dataset.columns_json) if dataset.columns_json else []
    return DatasetResponse(
        id=dataset.id,
        name=dataset.name,
        description=dataset.description,
        dataset_type=dataset.dataset_type,
        row_count=dataset.row_count,
        column_count=dataset.column_count,
        columns=[
            {"name": c["name"], "dtype": c.get("dtype", ""), "nullable": c.get("nullable", True)}
            for c in columns
        ],
        created_at=dataset.created_at,
        updated_at=dataset.updated_at,
    )


@router.get("/datasets", response_model=DatasetListResponse, tags=["datasets"])
def list_datasets(
    dataset_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """List all registered datasets, optionally filtered by type."""
    query = db.query(Dataset)
    if dataset_type:
        query = query.filter(Dataset.dataset_type == dataset_type)
    datasets = query.order_by(Dataset.created_at.desc()).all()

    items = []
    for ds in datasets:
        columns = json.loads(ds.columns_json) if ds.columns_json else []
        items.append(
            DatasetResponse(
                id=ds.id,
                name=ds.name,
                description=ds.description,
                dataset_type=ds.dataset_type,
                row_count=ds.row_count,
                column_count=ds.column_count,
                columns=[
                    {"name": c["name"], "dtype": c.get("dtype", ""), "nullable": c.get("nullable", True)}
                    for c in columns
                ],
                created_at=ds.created_at,
                updated_at=ds.updated_at,
            )
        )

    return DatasetListResponse(datasets=items, total=len(items))


@router.get("/datasets/{dataset_id}", response_model=DatasetResponse, tags=["datasets"])
def get_dataset(dataset_id: int, db: Session = Depends(get_db)):
    """Get a single dataset by ID."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")

    columns = json.loads(ds.columns_json) if ds.columns_json else []
    return DatasetResponse(
        id=ds.id,
        name=ds.name,
        description=ds.description,
        dataset_type=ds.dataset_type,
        row_count=ds.row_count,
        column_count=ds.column_count,
        columns=[
            {"name": c["name"], "dtype": c.get("dtype", ""), "nullable": c.get("nullable", True)}
            for c in columns
        ],
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )


# ---------------------------------------------------------------------------
# Drift Jobs
# ---------------------------------------------------------------------------


@router.post("/drift/compare", response_model=DriftJobResponse, tags=["drift"])
def run_drift_comparison(
    payload: DriftCompareRequest, db: Session = Depends(get_db)
):
    """Run a drift comparison between reference and current datasets."""
    detector = DriftDetector(db)
    try:
        job = detector.run_comparison(
            reference_id=payload.reference_dataset_id,
            current_id=payload.current_dataset_id,
            threshold=payload.threshold,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Comparison failed: {exc}")

    return DriftJobResponse(
        id=job.id,
        reference_dataset_id=job.reference_dataset_id,
        current_dataset_id=job.current_dataset_id,
        status=job.status,
        overall_drift_score=job.overall_drift_score,
        drift_severity=job.drift_severity,
        drifted_feature_count=job.drifted_feature_count,
        total_feature_count=job.total_feature_count,
        schema_changes_count=job.schema_changes_count,
        summary=job.summary,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )


@router.get("/drift/jobs", response_model=DriftJobListResponse, tags=["drift"])
def list_drift_jobs(
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """List all drift comparison jobs."""
    query = db.query(DriftJob)
    if status:
        query = query.filter(DriftJob.status == status)
    jobs = query.order_by(DriftJob.created_at.desc()).limit(limit).all()

    items = [
        DriftJobResponse(
            id=j.id,
            reference_dataset_id=j.reference_dataset_id,
            current_dataset_id=j.current_dataset_id,
            status=j.status,
            overall_drift_score=j.overall_drift_score,
            drift_severity=j.drift_severity,
            drifted_feature_count=j.drifted_feature_count,
            total_feature_count=j.total_feature_count,
            schema_changes_count=j.schema_changes_count,
            summary=j.summary,
            created_at=j.created_at,
            completed_at=j.completed_at,
        )
        for j in jobs
    ]
    return DriftJobListResponse(jobs=items, total=len(items))


@router.get("/drift/jobs/{job_id}", response_model=DriftJobResponse, tags=["drift"])
def get_drift_job(job_id: int, db: Session = Depends(get_db)):
    """Get a single drift job by ID."""
    job = db.query(DriftJob).filter(DriftJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Drift job not found")

    return DriftJobResponse(
        id=job.id,
        reference_dataset_id=job.reference_dataset_id,
        current_dataset_id=job.current_dataset_id,
        status=job.status,
        overall_drift_score=job.overall_drift_score,
        drift_severity=job.drift_severity,
        drifted_feature_count=job.drifted_feature_count,
        total_feature_count=job.total_feature_count,
        schema_changes_count=job.schema_changes_count,
        summary=job.summary,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )


@router.get(
    "/drift/jobs/{job_id}/features",
    response_model=FeatureDriftListResponse,
    tags=["drift"],
)
def get_job_features(job_id: int, db: Session = Depends(get_db)):
    """Get feature-level drift results for a specific job."""
    job = db.query(DriftJob).filter(DriftJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Drift job not found")

    features = (
        db.query(FeatureDrift)
        .filter(FeatureDrift.job_id == job_id)
        .order_by(FeatureDrift.drift_score.desc())
        .all()
    )

    items = []
    for f in features:
        ref_dist = json.loads(f.ref_distribution_json) if f.ref_distribution_json else []
        cur_dist = json.loads(f.cur_distribution_json) if f.cur_distribution_json else []
        items.append(
            FeatureDriftResponse(
                id=f.id,
                job_id=f.job_id,
                feature_name=f.feature_name,
                feature_type=f.feature_type,
                psi_score=f.psi_score,
                ks_statistic=f.ks_statistic,
                ks_p_value=f.ks_p_value,
                mean_shift_pct=f.mean_shift_pct,
                std_shift_pct=f.std_shift_pct,
                ref_mean=f.ref_mean,
                ref_std=f.ref_std,
                cur_mean=f.cur_mean,
                cur_std=f.cur_std,
                ref_min=f.ref_min,
                ref_max=f.ref_max,
                cur_min=f.cur_min,
                cur_max=f.cur_max,
                ref_distribution=ref_dist,
                cur_distribution=cur_dist,
                drift_score=f.drift_score,
                drift_severity=f.drift_severity,
                is_drifted=f.is_drifted,
            )
        )

    drifted_count = sum(1 for f in features if f.is_drifted)
    return FeatureDriftListResponse(
        features=items, total=len(items), drifted_count=drifted_count
    )


@router.get(
    "/drift/jobs/{job_id}/schema-changes",
    response_model=list[SchemaChangeResponse],
    tags=["drift"],
)
def get_job_schema_changes(job_id: int, db: Session = Depends(get_db)):
    """Get schema changes detected in a specific job."""
    job = db.query(DriftJob).filter(DriftJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Drift job not found")

    changes = (
        db.query(SchemaChange)
        .filter(SchemaChange.job_id == job_id)
        .all()
    )

    return [
        SchemaChangeResponse(
            id=c.id,
            job_id=c.job_id,
            change_type=c.change_type,
            column_name=c.column_name,
            ref_value=c.ref_value,
            cur_value=c.cur_value,
            description=c.description,
        )
        for c in changes
    ]


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------


@router.get("/alerts", response_model=AlertListResponse, tags=["alerts"])
def list_alerts(
    alert_type: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    acknowledged: Optional[bool] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """List drift alerts with optional filters."""
    query = db.query(DriftAlert)
    if alert_type:
        query = query.filter(DriftAlert.alert_type == alert_type)
    if severity:
        query = query.filter(DriftAlert.severity == severity)
    if acknowledged is not None:
        query = query.filter(DriftAlert.acknowledged == acknowledged)

    alerts = query.order_by(DriftAlert.created_at.desc()).limit(limit).all()

    unack_count = (
        db.query(DriftAlert).filter(DriftAlert.acknowledged == False).count()
    )

    items = [
        DriftAlertResponse(
            id=a.id,
            job_id=a.job_id,
            alert_type=a.alert_type,
            severity=a.severity,
            feature_name=a.feature_name,
            message=a.message,
            drift_score=a.drift_score,
            acknowledged=a.acknowledged,
            created_at=a.created_at,
        )
        for a in alerts
    ]

    return AlertListResponse(
        alerts=items, total=len(items), unacknowledged=unack_count
    )


@router.post("/alerts/{alert_id}/acknowledge", tags=["alerts"])
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    """Acknowledge a drift alert."""
    alert = db.query(DriftAlert).filter(DriftAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.acknowledged = True
    db.commit()
    return {"status": "acknowledged", "alert_id": alert_id}
