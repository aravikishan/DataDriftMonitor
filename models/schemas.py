"""Pydantic schemas for request/response serialization."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Column definition
# ---------------------------------------------------------------------------


class ColumnDef(BaseModel):
    """Definition of a single column in a dataset."""
    name: str
    dtype: str = "float64"
    nullable: bool = True


class ColumnStats(BaseModel):
    """Statistics for a single column."""
    name: str
    dtype: str = "float64"
    count: int = 0
    null_count: int = 0
    mean: Optional[float] = None
    std: Optional[float] = None
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    median: Optional[float] = None
    q1: Optional[float] = None
    q3: Optional[float] = None
    unique_count: Optional[int] = None
    top_values: Optional[dict[str, int]] = None
    distribution: Optional[list[float]] = None


# ---------------------------------------------------------------------------
# Dataset
# ---------------------------------------------------------------------------


class DatasetCreate(BaseModel):
    """Request body for creating a dataset."""
    name: str
    description: str = ""
    dataset_type: str = "reference"  # reference or current
    row_count: int = 0
    columns: list[ColumnDef] = Field(default_factory=list)
    statistics: list[ColumnStats] = Field(default_factory=list)


class DatasetResponse(BaseModel):
    """Response for a single dataset."""
    id: int
    name: str
    description: str
    dataset_type: str
    row_count: int
    column_count: int
    columns: list[ColumnDef] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DatasetListResponse(BaseModel):
    """Response for listing datasets."""
    datasets: list[DatasetResponse]
    total: int


# ---------------------------------------------------------------------------
# Drift Job
# ---------------------------------------------------------------------------


class DriftCompareRequest(BaseModel):
    """Request body for running a drift comparison."""
    reference_dataset_id: int
    current_dataset_id: int
    threshold: float = 0.2


class DriftJobResponse(BaseModel):
    """Response for a drift comparison job."""
    id: int
    reference_dataset_id: int
    current_dataset_id: int
    status: str
    overall_drift_score: float
    drift_severity: str
    drifted_feature_count: int
    total_feature_count: int
    schema_changes_count: int
    summary: str
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DriftJobListResponse(BaseModel):
    """Response for listing drift jobs."""
    jobs: list[DriftJobResponse]
    total: int


# ---------------------------------------------------------------------------
# Feature Drift
# ---------------------------------------------------------------------------


class FeatureDriftResponse(BaseModel):
    """Response for feature-level drift results."""
    id: int
    job_id: int
    feature_name: str
    feature_type: str
    psi_score: float
    ks_statistic: float
    ks_p_value: float
    mean_shift_pct: float
    std_shift_pct: float
    ref_mean: Optional[float] = None
    ref_std: Optional[float] = None
    cur_mean: Optional[float] = None
    cur_std: Optional[float] = None
    ref_min: Optional[float] = None
    ref_max: Optional[float] = None
    cur_min: Optional[float] = None
    cur_max: Optional[float] = None
    ref_distribution: list[float] = Field(default_factory=list)
    cur_distribution: list[float] = Field(default_factory=list)
    drift_score: float
    drift_severity: str
    is_drifted: bool

    model_config = {"from_attributes": True}


class FeatureDriftListResponse(BaseModel):
    """Response for listing feature drifts."""
    features: list[FeatureDriftResponse]
    total: int
    drifted_count: int


# ---------------------------------------------------------------------------
# Schema Change
# ---------------------------------------------------------------------------


class SchemaChangeResponse(BaseModel):
    """Response for a schema change."""
    id: int
    job_id: int
    change_type: str
    column_name: str
    ref_value: Optional[str] = None
    cur_value: Optional[str] = None
    description: str

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Alert
# ---------------------------------------------------------------------------


class DriftAlertResponse(BaseModel):
    """Response for a drift alert."""
    id: int
    job_id: int
    alert_type: str
    severity: str
    feature_name: Optional[str] = None
    message: str
    drift_score: float
    acknowledged: bool
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AlertListResponse(BaseModel):
    """Response for listing alerts."""
    alerts: list[DriftAlertResponse]
    total: int
    unacknowledged: int


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "healthy"
    app: str = "DataDriftMonitor"
    version: str = "1.0.0"
    database: str = "connected"
    dataset_count: int = 0
    job_count: int = 0
    alert_count: int = 0
