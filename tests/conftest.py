"""Pytest fixtures for DataDriftMonitor tests."""

import json
import os
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure project root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import config
config.TESTING = True

from models.database import Base, get_db
from app import app


TEST_DB_URL = "sqlite:///./test_drift_monitor.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    """Create fresh tables for each test."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    """FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db_session():
    """Raw database session for service-level tests."""
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def sample_reference_dataset():
    """Sample reference dataset payload."""
    return {
        "name": "train_v1",
        "description": "Training data v1",
        "dataset_type": "reference",
        "row_count": 10000,
        "columns": [
            {"name": "age", "dtype": "float64", "nullable": False},
            {"name": "income", "dtype": "float64", "nullable": False},
            {"name": "score", "dtype": "float64", "nullable": True},
            {"name": "category", "dtype": "object", "nullable": False},
        ],
        "statistics": [
            {
                "name": "age",
                "dtype": "float64",
                "count": 10000,
                "null_count": 0,
                "mean": 35.5,
                "std": 12.3,
                "min_val": 18.0,
                "max_val": 80.0,
                "distribution": [0.05, 0.10, 0.15, 0.20, 0.18, 0.12, 0.08, 0.06, 0.04, 0.02],
            },
            {
                "name": "income",
                "dtype": "float64",
                "count": 10000,
                "null_count": 0,
                "mean": 55000.0,
                "std": 15000.0,
                "min_val": 20000.0,
                "max_val": 150000.0,
                "distribution": [0.03, 0.07, 0.12, 0.18, 0.22, 0.16, 0.10, 0.06, 0.04, 0.02],
            },
            {
                "name": "score",
                "dtype": "float64",
                "count": 10000,
                "null_count": 50,
                "mean": 0.72,
                "std": 0.15,
                "min_val": 0.0,
                "max_val": 1.0,
                "distribution": [0.02, 0.04, 0.06, 0.10, 0.15, 0.20, 0.18, 0.12, 0.08, 0.05],
            },
            {
                "name": "category",
                "dtype": "object",
                "count": 10000,
                "null_count": 0,
                "unique_count": 4,
                "top_values": {"A": 3000, "B": 3500, "C": 2500, "D": 1000},
            },
        ],
    }


@pytest.fixture()
def sample_current_dataset():
    """Sample current dataset payload with some drift."""
    return {
        "name": "prod_week42",
        "description": "Production data week 42",
        "dataset_type": "current",
        "row_count": 8500,
        "columns": [
            {"name": "age", "dtype": "float64", "nullable": False},
            {"name": "income", "dtype": "float64", "nullable": False},
            {"name": "score", "dtype": "float64", "nullable": True},
            {"name": "category", "dtype": "object", "nullable": False},
        ],
        "statistics": [
            {
                "name": "age",
                "dtype": "float64",
                "count": 8500,
                "null_count": 0,
                "mean": 38.2,
                "std": 14.1,
                "min_val": 18.0,
                "max_val": 85.0,
                "distribution": [0.03, 0.08, 0.12, 0.16, 0.20, 0.15, 0.10, 0.08, 0.05, 0.03],
            },
            {
                "name": "income",
                "dtype": "float64",
                "count": 8500,
                "null_count": 0,
                "mean": 62000.0,
                "std": 18000.0,
                "min_val": 22000.0,
                "max_val": 180000.0,
                "distribution": [0.02, 0.05, 0.08, 0.14, 0.20, 0.18, 0.14, 0.09, 0.06, 0.04],
            },
            {
                "name": "score",
                "dtype": "float64",
                "count": 8500,
                "null_count": 120,
                "mean": 0.68,
                "std": 0.18,
                "min_val": 0.0,
                "max_val": 1.0,
                "distribution": [0.04, 0.06, 0.08, 0.12, 0.16, 0.18, 0.15, 0.10, 0.07, 0.04],
            },
            {
                "name": "category",
                "dtype": "object",
                "count": 8500,
                "null_count": 0,
                "unique_count": 4,
                "top_values": {"A": 2800, "B": 2200, "C": 2000, "D": 1500},
            },
        ],
    }
