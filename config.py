"""Application configuration for DataDriftMonitor."""

import os

# Server
HOST = "0.0.0.0"
PORT = int(os.environ.get("DRIFT_MONITOR_PORT", 8038))
DEBUG = os.environ.get("DRIFT_MONITOR_DEBUG", "false").lower() == "true"

# Database
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "instance", "drift_monitor.db")
SQLALCHEMY_DATABASE_URI = os.environ.get(
    "DATABASE_URL", f"sqlite:///{DATABASE_PATH}"
)

# Application
APP_NAME = "DataDriftMonitor"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = "Schema and Statistical Drift Detection for ML Datasets"

# Drift thresholds
DRIFT_THRESHOLD_NONE = 0.1
DRIFT_THRESHOLD_LOW = 0.2
DRIFT_THRESHOLD_MEDIUM = 0.5
# Anything above MEDIUM is HIGH

# PSI bins
PSI_DEFAULT_BINS = 10

# Alert settings
ALERT_THRESHOLD = 0.2  # Generate alert when drift score exceeds this
ALERT_SCHEMA_CHANGES = True  # Generate alert on any schema change

# Feature types
NUMERIC_TYPES = ["int64", "float64", "int32", "float32", "int", "float", "number"]
CATEGORICAL_TYPES = ["object", "string", "category", "bool", "boolean"]

# Seed data
SEED_DATA_PATH = os.path.join(BASE_DIR, "seed_data", "data.json")

# Testing
TESTING = False
