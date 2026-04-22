import subprocess
import hashlib


squeue_cmd = "squeue -o '%i|%a|%l|%c|%m|%d|%I|%J|%p|%q|%S|%e|%L|%M|%C|%D|%Q'"
sacct_cmd = "sacct --state=COMPLETED"


def get_sprio_cmd(job_ids: list[int]) -> str:
    job_id_list = ",".join(str(jid) for jid in job_ids)
    return f"sprio --jobs={job_id_list} -o '%i|%Y'"


def get_scontrol(jobID: int) -> str:
    return f"scontrol listpids {jobID}"


def get_ps_cpu(PID: int) -> str:
    return f"ps -p {PID} -o %cpu"


def get_ps_mem(PID: int) -> str:
    return f"ps -p {PID} -o %mem"


def run_command(cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def run_squeue(cmd: str) -> list:
    result = run_command(cmd)
    lines = result.stdout.strip().splitlines()
    rows = [line.split("|") for line in lines[1:]]
    return rows


def run_sacct() -> list:
    result = run_command(sacct_cmd)
    lines = result.stdout.strip().splitlines()
    rows = [line.split("|") for line in lines[1:]]
    return rows


def parse_scontrol_pids(output: str) -> list[int]:
    pids = []
    lines = output.strip().splitlines()
    for line in lines[1:]:
        parts = line.split()
        if len(parts) >= 1:
            try:
                pids.append(int(parts[0]))
            except ValueError:
                continue
    return pids


def parse_nvidia_pmon(output: str) -> dict[int, dict[str, float]]:
    result = {}
    lines = [line for line in output.strip().splitlines() if not line.startswith("#")]
    for line in lines:
        parts = line.split()
        if len(parts) < 10:
            continue
        try:
            gpu_idx = int(parts[0])
            pid = int(parts[1])
            sm = float(parts[3]) if parts[3] != "-" else 0.0
            mem = float(parts[4]) if parts[4] != "-" else 0.0
            result[pid] = {"gpu": gpu_idx, "sm": sm, "mem": mem}
        except ValueError:
            continue
    return result


def parse_ps_output(output: str) -> float:
    lines = output.strip().splitlines()
    if len(lines) < 2:
        return 0.0
    try:
        return float(lines[1].strip())
    except ValueError:
        return 0.0


def parse_sprio_output(output: str) -> dict[int, int]:
    priorities = {}
    lines = output.strip().splitlines()
    for line in lines[1:]:
        parts = line.split("|")
        if len(parts) >= 2:
            try:
                priorities[int(parts[0])] = int(parts[1])
            except ValueError:
                continue
    return priorities


def hasher(
    slurm_account, slurm_job_timeLimit, slurm_job_minCPU, slurm_job_minMem,
    slurm_job_minTempMem, slurm_job_coresPerSocket, slurm_job_threadsPerCore,
    slurm_job_qos,
) -> str:
    to_hash = (
        str(slurm_account) + str(slurm_job_timeLimit) + str(slurm_job_minCPU)
        + str(slurm_job_minMem) + str(slurm_job_minTempMem)
        + str(slurm_job_coresPerSocket) + str(slurm_job_threadsPerCore)
        + str(slurm_job_qos)
    )
    return hashlib.sha256(to_hash.encode()).hexdigest()
