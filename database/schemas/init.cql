-- ============================================================
-- DeepLM-Core — Consolidated Cassandra Schema
-- Keyspace: cassandradb (lowercase, as used by db_interface.py)
-- This is the single source of truth. All ALTER TABLE ops
-- that were previously done at runtime are baked in here.
-- ============================================================

CREATE KEYSPACE IF NOT EXISTS cassandradb
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE cassandradb;

-- ── 1. Jobs ──────────────────────────────────────────────────
-- Primary job record; LP scheduler reads PENDING rows.
-- Includes all columns added by db_interface.ensure_schema()
CREATE TABLE IF NOT EXISTS jobs_info_by_jobid (
    slurm_job_id              int PRIMARY KEY,
    slurm_job_pid             list<int>,
    slurm_account             text,
    slurm_job_timelimit       text,
    slurm_job_mincpu          int,
    slurm_job_minmem          int,
    slurm_job_mintempmem      int,
    slurm_job_corespersocket  int,
    slurm_job_threadspercore  int,
    slurm_job_priority        int,
    slurm_job_qos             text,
    -- LP solver fields
    slurm_job_state           text,
    node                      text,
    gpu_need                  int,
    gpu_fraction              float,
    power_need_watts          float,
    -- deadline scheduling (Week 4)
    deadline_epoch            bigint,
    -- tracking
    last_seen                 timestamp
);

-- ── 2. PID → Job mapping ─────────────────────────────────────
CREATE TABLE IF NOT EXISTS pid_to_jobid (
    slurm_job_pid  int PRIMARY KEY,
    slurm_job_id   int
);

-- ── 3. Per-job time-series metrics ───────────────────────────
CREATE TABLE IF NOT EXISTS job_metrics (
    slurm_job_id  int,
    ts            timestamp,
    cpu_util      float,
    cpu_mem_util  float,
    gpu_util      float,
    gpu_mem_util  float,
    job_priority  int,
    PRIMARY KEY ((slurm_job_id), ts)
) WITH CLUSTERING ORDER BY (ts DESC);

-- ── 4. Job fingerprints (historical profile for prediction) ──
CREATE TABLE IF NOT EXISTS job_fingerprints (
    job_hash              text PRIMARY KEY,
    elapsed_seconds       int,
    allocated_cpus        int,
    allocated_nodes       int,
    allocated_memory_mb   int,
    allocated_gpus        int,
    partition             text,
    qos                   text,
    timelimit_seconds     int,
    avg_cpu_util          float,
    cpu_efficiency        float,
    cpu_time_raw          float,
    total_cpu_time        float,
    avg_memory_util_mb    float,
    max_memory_util_mb    float,
    avg_vm_size_mb        float,
    max_vm_size_mb        float,
    avg_gpu_util          float,
    avg_disk_read_mbps    float,
    max_disk_read_mbps    float,
    avg_disk_write_mbps   float,
    max_disk_write_mbps   float,
    consumed_energy       float,
    exit_code             int,
    priority              int
);

-- ── 5. Node metrics (BCM-enriched time-series) ───────────────
-- Includes all GPU/power/thermal columns from db_interface.ensure_schema()
CREATE TABLE IF NOT EXISTS node_metrics (
    node_id               text,
    ts                    timestamp,
    -- CPU
    cpu_idle              float,
    cpu_util              float,
    cpu_user              float,
    cpu_system            float,
    cpu_util_pct          float,
    cpu_power_watts       float,
    load_avg_1m           float,
    load_avg_5m           float,
    load_avg_15m          float,
    -- Memory
    mem_free              bigint,
    mem_used              bigint,
    mem_cached            bigint,
    mem_util_pct          float,
    swap_used             bigint,
    swap_free             bigint,
    -- GPU (BCM-derived)
    gpu_util_pct          float,
    gpu_mem_used_mb       float,
    gpu_mem_total_mb      float,
    gpu_power_watts       float,
    gpu_power_limit_watts float,
    gpu_temperature_c     float,
    gpu_fan_speed_pct     float,
    -- Network / Disk
    disk_read_bytes       bigint,
    disk_write_bytes      bigint,
    disk_read_ops         bigint,
    disk_write_ops        bigint,
    net_rx_bytes          bigint,
    net_tx_bytes          bigint,
    net_rx_packets        bigint,
    net_tx_packets        bigint,
    -- Housekeeping
    updated_at            timestamp,
    PRIMARY KEY ((node_id), ts)
) WITH CLUSTERING ORDER BY (ts DESC);

-- ── 6. Per-CPU-core metrics ───────────────────────────────────
CREATE TABLE IF NOT EXISTS system_cpu_metrics (
    system_node_id    text,
    system_core_id    int,
    ts                timestamp,
    system_user_util  float,
    system_system_util float,
    system_idle       float,
    system_iowait     float,
    PRIMARY KEY ((system_node_id, system_core_id), ts)
) WITH CLUSTERING ORDER BY (ts DESC);

-- ── 7. Per-GPU metrics ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS system_gpu_metrics (
    system_node_id  text,
    system_gpu_id   int,
    ts              timestamp,
    system_gpu_util float,
    system_mem_util float,
    system_mem_used bigint,
    system_mem_total bigint,
    PRIMARY KEY ((system_node_id, system_gpu_id), ts)
) WITH CLUSTERING ORDER BY (ts DESC);

-- ── 8. Scheduler decision log (Week 4 Grafana dashboard) ─────
CREATE TABLE IF NOT EXISTS scheduler_decisions (
    cycle_ts      timestamp,
    job_id        int,
    assigned_node text,
    priority      int,
    gpu_need      float,
    power_need_w  float,
    solver_status text,
    obj_value     float,
    PRIMARY KEY ((cycle_ts), job_id)
) WITH CLUSTERING ORDER BY (job_id ASC);
