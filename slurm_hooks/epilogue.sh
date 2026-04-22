#!/bin/bash
# DeepLM SLURM Epilogue Hook
# Install: copy to /etc/slurm/epilogue.sh and make executable
# Creates a job fingerprint at job completion.

DEEPLM_API_URL="${DEEPLM_API_URL:-http://localhost:5000}"
JOB_ID="${SLURM_JOB_ID}"

if [ -z "$JOB_ID" ]; then
    exit 0
fi

curl -s -X POST "${DEEPLM_API_URL}/api/job/epilogue/insert_fingerprint?jobID=${JOB_ID}" \
    -H "Content-Type: application/json" > /dev/null 2>&1

exit 0
