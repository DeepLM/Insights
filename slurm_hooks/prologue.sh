#!/bin/bash
# DeepLM SLURM Prologue Hook
# Install: copy to /etc/slurm/prologue.sh and make executable
# Sends job static info to the DeepLM API at job start.

DEEPLM_API_URL="${DEEPLM_API_URL:-http://localhost:5000}"
JOB_ID="${SLURM_JOB_ID}"

if [ -z "$JOB_ID" ]; then
    exit 0
fi

# Gather static job info from SLURM
ACCOUNT=$(scontrol show job "$JOB_ID" | grep -oP 'Account=\K\S+')
TIME_LIMIT=$(scontrol show job "$JOB_ID" | grep -oP 'TimeLimit=\K\S+')
MIN_CPU=$(scontrol show job "$JOB_ID" | grep -oP 'MinCPUsNode=\K\S+')
MIN_MEM=$(scontrol show job "$JOB_ID" | grep -oP 'MinMemoryNode=\K\S+')
QOS=$(scontrol show job "$JOB_ID" | grep -oP 'QOS=\K\S+')
PRIORITY=$(scontrol show job "$JOB_ID" | grep -oP 'Priority=\K\S+')

# Get PIDs
PIDS=$(scontrol listpids "$JOB_ID" 2>/dev/null | tail -n +2 | awk '{print $1}' | paste -sd',' -)

curl -s -X POST "${DEEPLM_API_URL}/api/job/prologue/insert_static" \
    -H "Content-Type: application/json" \
    -d "{
        \"job_id\": ${JOB_ID},
        \"pids\": [${PIDS}],
        \"static_info\": {
            \"account\": \"${ACCOUNT}\",
            \"time_limit\": \"${TIME_LIMIT}\",
            \"min_cpu\": \"${MIN_CPU}\",
            \"min_mem\": \"${MIN_MEM}\",
            \"min_temp_mem\": \"0\",
            \"cores_per_socket\": \"0\",
            \"threads_per_core\": \"0\",
            \"priority\": \"${PRIORITY}\",
            \"qos\": \"${QOS}\"
        }
    }" > /dev/null 2>&1

exit 0
