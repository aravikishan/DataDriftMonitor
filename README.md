# DataDriftMonitor

**Schema and Statistical Drift Detection for ML Datasets**

DataDriftMonitor is a comprehensive MLOps tool for monitoring data drift between
reference (training) and current (production/inference) datasets. It detects both
statistical drift in feature distributions and structural changes in dataset schemas,
helping ML teams maintain model reliability.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Running with Docker](#running-with-docker)
- [API Reference](#api-reference)
  - [Health Check](#health-check)
  - [Datasets](#datasets)
  - [Drift Comparison](#drift-comparison)
  - [Feature Drift](#feature-drift)
  - [Alerts](#alerts)
- [Drift Detection Methods](#drift-detection-methods)
  - [Population Stability Index (PSI)](#population-stability-index-psi)
  - [Kolmogorov-Smirnov Test](#kolmogorov-smirnov-test)
  - [Mean and Std Shift](#mean-and-std-shift)
  - [Category Frequency Analysis](#category-frequency-analysis)
- [Schema Drift Detection](#schema-drift-detection)
- [Severity Levels](#severity-levels)
- [Frontend SPA](#frontend-spa)
- [Seed Data](#seed-data)
- [Testing](#testing)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Deployment](#deployment)
- [Contributing](#contributing)
- [License](#license)

---

## Features

- **Dataset Registration**: Register reference and current datasets with column
  metadata, types, and precomputed statistics
- **Statistical Drift Detection**: Compute PSI, KS statistic, mean shift, and
  standard deviation shift for numeric features
- **Categorical Drift**: Detect frequency distribution changes in categorical
  features using PSI and frequency analysis
- **Schema Drift Detection**: Identify added columns, removed columns, type
  changes, and nullability changes between datasets
- **Severity Classification**: Automatic classification of drift as none, low,
  medium, or high based on configurable thresholds
- **Alert Generation**: Automatic alerts when drift exceeds threshold or schema
  changes are detected
- **Trend Tracking**: Track drift scores across multiple comparison jobs over time
- **Interactive Dashboard**: React-based SPA with drift overview, feature-level
  charts, and alert management
- **Seed Data**: Pre-loaded sample datasets with 10 features each and pre-computed
  drift results for immediate exploration

## Architecture

DataDriftMonitor follows a layered architecture:

```
Frontend (React SPA)
    |
Routes (FastAPI)
    |
Services (DriftDetector, SchemaChecker)
    |
Models (SQLAlchemy ORM)
    |
Database (SQLite)
```

The application processes dataset metadata (column names, types, statistics)
rather than raw CSV files, making it lightweight and suitable for integration
with existing ML pipelines that compute statistics upstream.

## Tech Stack

| Component   | Technology      |
|-------------|-----------------|
| Backend     | FastAPI 0.109   |
| Frontend    | React SPA (vanilla JS) |
| Database    | SQLite + SQLAlchemy 2.0 |
| Validation  | Pydantic 2.5    |
| Testing     | pytest + httpx  |
| Deployment  | Docker + docker-compose |

## Getting Started

### Prerequisites

- Python 3.10 or higher
- pip package manager

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/your-org/data-drift-monitor.git
   cd data-drift-monitor
   ```

2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/Mac
   venv\Scripts\activate     # Windows
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Start the application:
   ```bash
   uvicorn app:app --host 0.0.0.0 --port 8038 --reload
   ```

5. Open your browser at `http://localhost:8038`

### Running with Docker

```bash
docker-compose up --build
```

The application will be available at `http://localhost:8038`.

## API Reference

### Health Check

```
GET /api/health
```

Returns application health status including database connectivity and counts.

### Datasets

```
POST /api/datasets
```

Register a new dataset with column metadata and statistics.

**Request Body:**
```json
{
  "name": "training_data_v1",
  "description": "ML training dataset",
  "dataset_type": "reference",
  "row_count": 50000,
  "columns": [
    {"name": "age", "dtype": "float64", "nullable": false},
    {"name": "category", "dtype": "object", "nullable": false}
  ],
  "statistics": [
    {
      "name": "age",
      "dtype": "float64",
      "mean": 42.5,
      "std": 14.2,
      "min_val": 18.0,
      "max_val": 85.0,
      "distribution": [0.04, 0.08, 0.12, 0.16, 0.18, 0.15, 0.11, 0.08, 0.05, 0.03]
    }
  ]
}
```

```
GET /api/datasets
GET /api/datasets/{id}
```

### Drift Comparison

```
POST /api/drift/compare
```

Run a drift comparison between reference and current datasets.

**Request Body:**
```json
{
  "reference_dataset_id": 1,
  "current_dataset_id": 2,
  "threshold": 0.2
}
```

```
GET /api/drift/jobs
GET /api/drift/jobs/{id}
GET /api/drift/jobs/{id}/features
GET /api/drift/jobs/{id}/schema-changes
```

### Alerts

```
GET /api/alerts
POST /api/alerts/{id}/acknowledge
```

## Drift Detection Methods

### Population Stability Index (PSI)

PSI measures how much a distribution has shifted from a reference distribution.
It is computed as:

```
PSI = SUM((current_i - reference_i) * ln(current_i / reference_i))
```

Interpretation:
- PSI < 0.1: No significant change
- 0.1 <= PSI < 0.2: Moderate change
- PSI >= 0.2: Significant change

### Kolmogorov-Smirnov Test

The KS test measures the maximum distance between the cumulative distribution
functions of two samples. A larger KS statistic indicates greater difference
between distributions.

### Mean and Std Shift

Percentage change in mean and standard deviation between reference and current
datasets, computed as:

```
mean_shift_pct = |cur_mean - ref_mean| / |ref_mean| * 100
std_shift_pct  = |cur_std - ref_std| / |ref_std| * 100
```

### Category Frequency Analysis

For categorical features, drift is computed by comparing the frequency
distributions of category values using PSI and mean absolute frequency
difference.

## Schema Drift Detection

The schema checker detects four types of changes:

1. **Added Columns**: New columns in the current dataset not present in reference
2. **Removed Columns**: Columns in reference that are missing from current
3. **Type Changes**: Columns whose data type has changed
4. **Nullability Changes**: Columns whose nullable status has changed

## Severity Levels

| Level  | Score Range | Description                        |
|--------|-------------|------------------------------------|
| None   | < 0.1       | No significant drift detected      |
| Low    | 0.1 - 0.2   | Minor drift, monitor closely       |
| Medium | 0.2 - 0.5   | Significant drift, investigate     |
| High   | > 0.5       | Critical drift, immediate action   |

## Frontend SPA

The frontend is a single-page application built with vanilla JavaScript:

- **Dashboard** (`#/`): Overview of datasets, recent jobs, and alerts
- **Datasets** (`#/datasets`): View registered reference and current datasets
- **Compare** (`#/compare`): Run new drift comparisons between datasets
- **Job Detail** (`#/job/:id`): Feature-level drift results with distribution charts
- **Alerts** (`#/alerts`): View and acknowledge drift alerts

## Seed Data

The application ships with pre-loaded seed data containing:

- **training_data_v2**: Reference dataset with 10 features (50,000 rows)
  covering customer demographics, financial metrics, and behavioral scores
- **production_week45**: Current dataset with 11 features (42,000 rows)
  showing drift in risk scores, income, and a new 'channel' column
- **Pre-computed drift job**: Complete comparison results with feature-level
  metrics, schema changes, and alerts

## Testing

Run the test suite:

```bash
pytest tests/ -v
```

Tests cover:
- API endpoint validation (health, datasets, drift, alerts)
- Database model creation and relationships
- Schema checker (added, removed, type changes, nullability)
- Drift detector (PSI, KS, severity classification, integration)

## Project Structure

```
data-drift-monitor/
├── app.py                          # FastAPI application entry point
├── config.py                       # Configuration settings
├── requirements.txt                # Python dependencies
├── Dockerfile                      # Docker build configuration
├── docker-compose.yml              # Docker Compose setup
├── start.sh                        # Development start script
├── LICENSE                         # MIT License
├── README.md                       # This file
├── .gitignore                      # Git ignore rules
├── .github/workflows/ci.yml        # GitHub Actions CI pipeline
├── models/
│   ├── __init__.py
│   ├── database.py                 # SQLAlchemy ORM models
│   └── schemas.py                  # Pydantic request/response schemas
├── routes/
│   ├── __init__.py
│   ├── api.py                      # REST API routes
│   └── views.py                    # SPA view route
├── services/
│   ├── __init__.py
│   ├── drift_detector.py           # Statistical drift detection
│   └── schema_checker.py           # Schema change detection
├── frontend/
│   ├── index.html                  # SPA entry point
│   └── static/
│       ├── css/app.css             # Stylesheet
│       └── js/app.js               # SPA JavaScript
├── tests/
│   ├── conftest.py                 # Test fixtures
│   ├── test_api.py                 # API endpoint tests
│   ├── test_models.py              # ORM model tests
│   ├── test_services.py            # Service tests
│   ├── test_drift_detector.py      # Drift detector tests
│   └── test_schema_checker.py      # Schema checker tests
└── seed_data/
    └── data.json                   # Sample datasets and drift results
```

## Configuration

Configuration is managed through environment variables:

| Variable             | Default   | Description                    |
|----------------------|-----------|--------------------------------|
| DRIFT_MONITOR_PORT   | 8038    | Server port                    |
| DRIFT_MONITOR_DEBUG  | false     | Enable debug mode              |
| DATABASE_URL         | sqlite:// | Database connection string     |

Drift thresholds are configured in `config.py`:
- `DRIFT_THRESHOLD_NONE`: 0.1
- `DRIFT_THRESHOLD_LOW`: 0.2
- `DRIFT_THRESHOLD_MEDIUM`: 0.5

## Deployment

### Production with Docker

```bash
docker-compose up -d --build
```

### Manual Deployment

```bash
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8038 --workers 4
```

### Health Monitoring

The `/api/health` endpoint returns application status and can be used
for load balancer health checks and monitoring systems.

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -am 'Add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Create a Pull Request

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file
for details.
