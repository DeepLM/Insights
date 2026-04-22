"""
DeepLM Dashboards — Central Configuration

Every tunable value is read from an environment variable with a sensible
default so the package works out-of-the-box on a single-node dev setup
and is fully configurable in production via `.env` or Docker env.
"""

import os
from pathlib import Path

# ── Cassandra ────────────────────────────────────────────────────────────────
CASSANDRA_HOST = os.getenv("DEEPLM_CASSANDRA_HOST", "localhost")
CASSANDRA_PORT = int(os.getenv("DEEPLM_CASSANDRA_PORT", "9042"))
CASSANDRA_KEYSPACE = os.getenv("DEEPLM_CASSANDRA_KEYSPACE", "cassandradb")
CASSANDRA_USERNAME = os.getenv("DEEPLM_CASSANDRA_USERNAME", "")
CASSANDRA_PASSWORD = os.getenv("DEEPLM_CASSANDRA_PASSWORD", "")

# ── Flask API ────────────────────────────────────────────────────────────────
FLASK_HOST = os.getenv("DEEPLM_FLASK_HOST", "0.0.0.0")
FLASK_PORT = int(os.getenv("DEEPLM_FLASK_PORT", "5000"))
FLASK_DEBUG = os.getenv("DEEPLM_FLASK_DEBUG", "false").lower() == "true"

# ── Prometheus ───────────────────────────────────────────────────────────────
PROMETHEUS_URL = os.getenv("DEEPLM_PROMETHEUS_URL", "http://prometheus:9090")

# ── BCM (NVIDIA Base Command Manager) — optional ────────────────────────────
BCM_ENABLED = os.getenv("DEEPLM_BCM_ENABLED", "false").lower() == "true"
BCM_HOST = os.getenv("DEEPLM_BCM_HOST", "")          # e.g. https://headnode:8081
BCM_USERNAME = os.getenv("DEEPLM_BCM_USERNAME", "")
BCM_PASSWORD = os.getenv("DEEPLM_BCM_PASSWORD", "")

# ── Cluster ──────────────────────────────────────────────────────────────────
COMPUTE_NODES = [
    n.strip() for n in os.getenv("DEEPLM_COMPUTE_NODES", "").split(",") if n.strip()
]

# ── Node hardware defaults (override per-environment) ────────────────────────
NODE_TOTAL_CPU_CORES = int(os.getenv("DEEPLM_CPU_CORES", "16"))
NODE_TOTAL_MEM_MB = float(os.getenv("DEEPLM_MEM_MB", "23000"))
GPU_POWER_LIMIT_WATTS = float(os.getenv("DEEPLM_GPU_POWER_LIMIT", "300"))
GPU_MEM_TOTAL_MB = float(os.getenv("DEEPLM_GPU_MEM_MB", "16384"))
CPU_POWER_TDP_WATTS = float(os.getenv("DEEPLM_CPU_TDP", "200"))

# ── Cassandra Viewer ─────────────────────────────────────────────────────────
VIEWER_PORT = int(os.getenv("DEEPLM_VIEWER_PORT", "5002"))

# ── Checkpoint Dashboard ─────────────────────────────────────────────────────
CHECKPOINT_PORT = int(os.getenv("DEEPLM_CHECKPOINT_PORT", "5055"))
GPU_NODE = os.getenv("DEEPLM_GPU_NODE", "")           # node with NVIDIA GPU
AMD_NODES = [
    n.strip() for n in os.getenv("DEEPLM_AMD_NODES", "").split(",") if n.strip()
]

# ── Metrics cache ────────────────────────────────────────────────────────────
METRICS_CACHE_TTL = int(os.getenv("DEEPLM_METRICS_CACHE_TTL", "10"))  # seconds

# ── Collector ────────────────────────────────────────────────────────────────
DEEPLM_API_URL = os.getenv("DEEPLM_API_URL", "http://localhost:5000")
COLLECTOR_INTERVAL = int(os.getenv("DEEPLM_COLLECTOR_INTERVAL", "15"))
