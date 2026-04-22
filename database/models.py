from cassandra.cluster import Cluster
from cassandra.auth import PlainTextAuthProvider
from datetime import datetime
import hashlib

from config import settings
from database.utils import hasher

# ── CQL statements ──────────────────────────────────────────────────────────

INSERT_JOBS_INFO = """
INSERT INTO jobs_info_by_jobID (
    slurm_job_id, slurm_job_pid, slurm_account, slurm_job_timelimit,
    slurm_job_minCPU, slurm_job_minMem, slurm_job_minTempMem,
    slurm_job_coresPerSocket, slurm_job_threadsPerCore,
    slurm_job_priority, slurm_job_qos
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

INSERT_PID_TO_JOB = """
INSERT INTO pid_to_jobID (slurm_job_pid, slurm_job_id) VALUES (?, ?)
"""

INSERT_JOB_METRICS = """
INSERT INTO job_metrics (
    slurm_job_id, ts, cpu_util, cpu_mem_util, gpu_util, gpu_mem_util, job_priority
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

INSERT_FINGERPRINT = """
INSERT INTO job_fingerprints (
    job_hash, elapsed_seconds, allocated_cpus, allocated_nodes,
    allocated_memory_mb, allocated_gpus, partition, qos, timelimit_seconds,
    avg_cpu_util, cpu_efficiency, cpu_time_raw, total_cpu_time,
    avg_memory_util_mb, max_memory_util_mb, avg_vm_size_mb, max_vm_size_mb,
    avg_gpu_util, avg_disk_read_mbps, max_disk_read_mbps,
    avg_disk_write_mbps, max_disk_write_mbps, consumed_energy,
    exit_code, priority
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


class JobModel:
    def __init__(self):
        self.cluster = None
        self.session = None

    def get_connection(
        self,
        host=None, port=None, keyspace=None,
        username=None, password=None,
    ):
        host = host or settings.CASSANDRA_HOST
        port = port or settings.CASSANDRA_PORT
        keyspace = keyspace or settings.CASSANDRA_KEYSPACE
        username = username or settings.CASSANDRA_USERNAME or None
        password = password or settings.CASSANDRA_PASSWORD or None

        kwargs = {}
        if username and password:
            kwargs["auth_provider"] = PlainTextAuthProvider(
                username=username, password=password,
            )

        print(f"Connecting to Cassandra at {host}:{port}...")
        self.cluster = Cluster([host], port=int(port), **kwargs)
        self.session = self.cluster.connect(keyspace)

        self.preparePJ = self.session.prepare(INSERT_PID_TO_JOB)
        self.prepareJI = self.session.prepare(INSERT_JOBS_INFO)
        self.prepareJM = self.session.prepare(INSERT_JOB_METRICS)
        self.prepare_select_job_info = self.session.prepare(
            "SELECT * FROM jobs_info_by_jobID WHERE slurm_job_id = ?"
        )
        self.prepare_select_hash = self.session.prepare(
            "SELECT * FROM job_fingerprints WHERE job_hash = ?"
        )
        self.prepare_insert_fingerprint = self.session.prepare(INSERT_FINGERPRINT)

    def insert_into_job(
        self, jobID, PIDs, slurm_account, slurm_job_timeLimit,
        slurm_job_minCPU, slurm_job_minMem, slurm_job_minTempMem,
        slurm_job_coresPerSocket, slurm_job_threadsPerCore,
        slurm_job_priority, slurm_job_qos,
    ):
        def _int_or_none(v):
            if v and str(v).isdigit():
                return int(v)
            return None

        self.session.execute(self.prepareJI, [
            jobID, PIDs, slurm_account,
            _int_or_none(slurm_job_timeLimit),
            _int_or_none(slurm_job_minCPU),
            _int_or_none(slurm_job_minMem),
            _int_or_none(slurm_job_minTempMem),
            _int_or_none(slurm_job_coresPerSocket),
            _int_or_none(slurm_job_threadsPerCore),
            slurm_job_priority, slurm_job_qos,
        ])
        for pid in PIDs:
            self.session.execute(self.preparePJ, [pid, jobID])

    def insert_into_job_metrics(
        self, slurm_job_id, ts, cpu_util, cpu_mem_util,
        gpu_util, gpu_mem_util, job_priority,
    ):
        self.session.execute(self.prepareJM, [
            slurm_job_id, ts, cpu_util, cpu_mem_util,
            gpu_util, gpu_mem_util, job_priority,
        ])

    def get_all_latest_job_metrics(self, limit=500):
        try:
            query = (
                "SELECT slurm_job_id, ts, cpu_util, cpu_mem_util, "
                "gpu_util, gpu_mem_util, job_priority "
                f"FROM job_metrics PER PARTITION LIMIT 1 LIMIT {int(limit)}"
            )
            return list(self.session.execute(query))
        except Exception as e:
            print(f"Error getting latest metrics: {e}")
            return []

    def get_all_job_info(self, limit=500):
        try:
            return list(self.session.execute(
                f"SELECT * FROM jobs_info_by_jobID LIMIT {int(limit)}"
            ))
        except Exception as e:
            print(f"Error getting job info: {e}")
            return []

    def get_job_info_by_id(self, jobID):
        try:
            return self.session.execute(
                self.prepare_select_job_info, [jobID]
            ).all()
        except Exception as e:
            print(f"Error getting job info: {e}")
            return []

    def get_hash(self, hash_val):
        try:
            rows = self.session.execute(
                self.prepare_select_hash, [hash_val]
            ).all()
            return rows if rows else None
        except Exception as e:
            print(f"Error getting hash: {e}")
            return None

    def get_job_averages(self, job_id):
        try:
            query = (
                "SELECT cpu_util, cpu_mem_util, gpu_util, gpu_mem_util, ts "
                "FROM job_metrics WHERE slurm_job_id = ?"
            )
            rows = list(self.session.execute(query, [job_id]))
            if not rows:
                return None

            cpu_utils = [r.cpu_util for r in rows if r.cpu_util is not None]
            cpu_mem = [r.cpu_mem_util for r in rows if r.cpu_mem_util is not None]
            gpu_utils = [r.gpu_util for r in rows if r.gpu_util is not None]
            gpu_mem = [r.gpu_mem_util for r in rows if r.gpu_mem_util is not None]
            timestamps = [r.ts for r in rows]

            if not cpu_utils:
                return None

            elapsed = (
                (max(timestamps) - min(timestamps)).total_seconds()
                if len(timestamps) > 1 else 0
            )

            def _avg(lst):
                return sum(lst) / len(lst) if lst else 0

            return {
                "elapsed_seconds": int(elapsed),
                "avg_cpu_util": _avg(cpu_utils),
                "max_cpu_util": max(cpu_utils) if cpu_utils else 0,
                "avg_memory_util_mb": _avg(cpu_mem),
                "max_memory_util_mb": max(cpu_mem) if cpu_mem else 0,
                "avg_gpu_util": _avg(gpu_utils),
                "max_gpu_util": max(gpu_utils) if gpu_utils else 0,
                "avg_gpu_mem_util": _avg(gpu_mem),
                "max_gpu_mem_util": max(gpu_mem) if gpu_mem else 0,
            }
        except Exception as e:
            print(f"Error computing averages: {e}")
            return None

    def insert_job_fingerprint(self, job_id):
        try:
            static = self.get_job_info_by_id(job_id)
            if not static:
                return False
            info = static[0]
            averages = self.get_job_averages(job_id)
            if not averages:
                return False

            hash_val = hasher(
                info.slurm_account, info.slurm_job_timelimit,
                info.slurm_job_mincpu, info.slurm_job_minmem,
                info.slurm_job_mintempmem, info.slurm_job_corespersocket,
                info.slurm_job_threadspercore, info.slurm_job_qos,
            )

            tl = info.slurm_job_timelimit
            self.session.execute(self.prepare_insert_fingerprint, [
                hash_val,
                averages["elapsed_seconds"],
                info.slurm_job_mincpu,
                None,  # allocated_nodes
                info.slurm_job_minmem,
                None,  # allocated_gpus
                None,  # partition
                info.slurm_job_qos,
                int(tl) if tl and str(tl).isdigit() else None,
                averages["avg_cpu_util"],
                averages["avg_cpu_util"],  # cpu_efficiency approx
                None, None,  # cpu_time_raw, total_cpu_time
                averages["avg_memory_util_mb"],
                averages["max_memory_util_mb"],
                None, None,  # vm_size
                averages["avg_gpu_util"],
                None, None, None, None,  # disk
                None, None,  # energy, exit_code
                info.slurm_job_priority,
            ])
            return True
        except Exception as e:
            print(f"Error inserting fingerprint: {e}")
            return False
