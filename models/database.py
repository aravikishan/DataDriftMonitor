"""SQLAlchemy database setup and ORM models for DataDriftMonitor."""

import os

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Boolean,
    create_engine,
    func,
)
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

import config


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


# ---------------------------------------------------------------------------
# ORM Models
# ---------------------------------------------------------------------------


class Dataset(Base):
    """A registered dataset (reference or current)."""

    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(256), nullable=False)
    description = Column(Text, default="")
    dataset_type = Column(String(32), nullable=False)  # 'reference' or 'current'
    row_count = Column(Integer, default=0)
    column_count = Column(Integer, default=0)
    columns_json = Column(Text, default="[]")  # JSON list of column definitions
    statistics_json = Column(Text, default="{}")  # JSON dict of column stats
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    ref_jobs = relationship(
        "DriftJob",
        foreign_keys="DriftJob.reference_dataset_id",
        back_populates="reference_dataset",
    )
    cur_jobs = relationship(
        "DriftJob",
        foreign_keys="DriftJob.current_dataset_id",
        back_populates="current_dataset",
    )

    def __repr__(self) -> str:
        return f"<Dataset id={self.id} name={self.name!r} type={self.dataset_type}>"


class DriftJob(Base):
    """A drift comparison job between two datasets."""

    __tablename__ = "drift_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    reference_dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=False)
    current_dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=False)
    status = Column(String(32), default="pending")  # pending, running, completed, failed
    overall_drift_score = Column(Float, default=0.0)
    drift_severity = Column(String(32), default="none")  # none, low, medium, high
    drifted_feature_count = Column(Integer, default=0)
    total_feature_count = Column(Integer, default=0)
    schema_changes_count = Column(Integer, default=0)
    summary = Column(Text, default="")
    created_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)

    # Relationships
    reference_dataset = relationship(
        "Dataset", foreign_keys=[reference_dataset_id], back_populates="ref_jobs"
    )
    current_dataset = relationship(
        "Dataset", foreign_keys=[current_dataset_id], back_populates="cur_jobs"
    )
    feature_drifts = relationship(
        "FeatureDrift", back_populates="job", cascade="all, delete-orphan"
    )
    schema_changes = relationship(
        "SchemaChange", back_populates="job", cascade="all, delete-orphan"
    )
    alerts = relationship(
        "DriftAlert", back_populates="job", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<DriftJob id={self.id} status={self.status} score={self.overall_drift_score}>"


class FeatureDrift(Base):
    """Drift metrics for a single feature within a job."""

    __tablename__ = "feature_drifts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("drift_jobs.id"), nullable=False)
    feature_name = Column(String(256), nullable=False)
    feature_type = Column(String(64), default="numeric")  # numeric or categorical
    psi_score = Column(Float, default=0.0)
    ks_statistic = Column(Float, default=0.0)
    ks_p_value = Column(Float, default=1.0)
    mean_shift_pct = Column(Float, default=0.0)
    std_shift_pct = Column(Float, default=0.0)
    ref_mean = Column(Float, nullable=True)
    ref_std = Column(Float, nullable=True)
    cur_mean = Column(Float, nullable=True)
    cur_std = Column(Float, nullable=True)
    ref_min = Column(Float, nullable=True)
    ref_max = Column(Float, nullable=True)
    cur_min = Column(Float, nullable=True)
    cur_max = Column(Float, nullable=True)
    ref_distribution_json = Column(Text, default="[]")
    cur_distribution_json = Column(Text, default="[]")
    drift_score = Column(Float, default=0.0)
    drift_severity = Column(String(32), default="none")
    is_drifted = Column(Boolean, default=False)

    # Relationships
    job = relationship("DriftJob", back_populates="feature_drifts")

    def __repr__(self) -> str:
        return (
            f"<FeatureDrift feature={self.feature_name!r} "
            f"score={self.drift_score} severity={self.drift_severity}>"
        )


class DriftAlert(Base):
    """Alert generated when drift exceeds threshold."""

    __tablename__ = "drift_alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("drift_jobs.id"), nullable=False)
    alert_type = Column(String(64), nullable=False)  # drift, schema_change
    severity = Column(String(32), default="low")  # low, medium, high, critical
    feature_name = Column(String(256), nullable=True)
    message = Column(Text, nullable=False)
    drift_score = Column(Float, default=0.0)
    acknowledged = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    job = relationship("DriftJob", back_populates="alerts")

    def __repr__(self) -> str:
        return f"<DriftAlert id={self.id} type={self.alert_type} severity={self.severity}>"


class SchemaChange(Base):
    """Schema change detected between reference and current datasets."""

    __tablename__ = "schema_changes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("drift_jobs.id"), nullable=False)
    change_type = Column(String(64), nullable=False)  # added, removed, type_changed, nullability_changed
    column_name = Column(String(256), nullable=False)
    ref_value = Column(String(256), nullable=True)  # original type or nullability
    cur_value = Column(String(256), nullable=True)  # new type or nullability
    description = Column(Text, default="")

    # Relationships
    job = relationship("DriftJob", back_populates="schema_changes")

    def __repr__(self) -> str:
        return f"<SchemaChange column={self.column_name!r} type={self.change_type}>"


# ---------------------------------------------------------------------------
# Engine & Session
# ---------------------------------------------------------------------------

os.makedirs(os.path.dirname(config.DATABASE_PATH), exist_ok=True)

engine = create_engine(
    config.SQLALCHEMY_DATABASE_URI,
    connect_args={"check_same_thread": False},
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Create all tables."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """Yield a database session for dependency injection."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
