#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 17, adapted for phase 2 step 3 (YOLO) on 2026 November 26 | Purpose: the one driver for a CABBAGE step run: check the import, give the run its identity, run its Snakemake workflow inside this run folder, build the handoff, and print the evaluation points
# Its handoff (output_to_input/) holds the trained model and its evaluation.
# Human: Eric Edsinger
# 2026-11-22: import check before the identity; exact guard; a finished run is not run again; --rerun-incomplete; evaluation points (reviews of 2026-11-21 and 2026-11-22, decided by Eric).
#
# Usage, from inside a run folder in analysis/ (never the template in code/):
#     bash RUN-workflow.sh root@<host>:<port>      the GPU machine, as Runpod gives it under "SSH over exposed TCP"
# Optional: CABBAGE_CORES=16 before it   (otherwise "cores" from START_HERE-human_config.yaml)

set -euo pipefail

run_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
step_folder="$( dirname "${run_folder}" )"
phase_folder="$( dirname "${step_folder}" )"
step_name="$( basename "${step_folder}" )"
run_name="$( basename "${run_folder}" )"

# --- Guard: only a run folder in analysis/<phase>/<step>/ is run; templates in code/ never are (outputs belong in analysis/) ---
project_folder="$( dirname "$( dirname "${phase_folder}" )" )"
if [ "$( basename "$( dirname "${phase_folder}" )" )" != "analysis" ]; then
    echo "ERROR: this is not a run folder in analysis/<phase>/<step>/ (it may be the template in code/). Copy the template into analysis/ first:"
    echo "  bash code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh <phase>/<step>"
    exit 1
fi
if [ ! -f "${run_folder}/copied_from_template.tsv" ]; then
    echo "ERROR: copied_from_template.tsv is missing. Make run folders with code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh"
    exit 1
fi
cd "${run_folder}"

# --- Software: the project conda environment (environment.yml) ---
if ! command -v snakemake > /dev/null 2>&1 || ! command -v ffmpeg > /dev/null 2>&1 || ! command -v jpegtran > /dev/null 2>&1; then
    conda_base="$( conda info --base 2> /dev/null || echo "${HOME}/miniforge3" )"
    # shellcheck disable=SC1091
    source "${conda_base}/etc/profile.d/conda.sh"
    conda activate movement_primitives_ethogram
fi
for required_command in snakemake ffmpeg jpegtran exiftool python3 ssh rsync; do
    if ! command -v "${required_command}" > /dev/null 2>&1; then
        echo "ERROR: ${required_command} not found. Activate the conda environment movement_primitives_ethogram."
        exit 1
    fi
done

# --- A finished run is not run again: its folder is the record of what ran (convention 39; reviews of 2026-11-22) ---
if [ -f output/5-output/5-run_log.md ]; then
    finished_at="$( sed -n 's/^- Log written: //p' output/5-output/5-run_log.md | head -n 1 )"
    echo "CABBAGE ${step_name} ${run_name}: this run finished on ${finished_at}. A finished run is not run again; nothing was changed."
    echo "Run log: ${run_folder}/output/5-output/5-run_log.md"
    echo ""
    sed -n '/^## Evaluation points/,$p' output/5-output/5-run_log.md
    exit 0
fi

# --- Before anything else: the human input must be imported and up to date (CONVENTIONS.md convention 42, Eric 2026-11-19), ---
# --- so a run refused here leaves no identity behind (review 2026-11-21, finding 2.6)                                     ---
if ! bash "${project_folder}/code/cabbage_RUN_tools/RUN-import_human_input.sh" --check; then
    echo "FAILED: the human input is not imported or not up to date (see the message above). Nothing was run."
    echo "The AI runs the import first, with the human's approval: bash code/cabbage_RUN_tools/RUN-import_human_input.sh (with --dry-run first)"
    exit 1
fi

# --- The GPU machines: their addresses can change, so they are given here and are no part of the run's settings ---
if [ "$#" -eq 0 ]; then
    echo "ERROR: no GPU machine is named. Start the run with: bash RUN-workflow.sh root@<host>:<port> [ root@<host>:<port> ... ]"
    echo "FAILED: nothing was run."
    exit 1
fi
for machine in "$@"; do
    if ! [[ "${machine}" =~ ^[a-z_][a-z0-9_-]*@[A-Za-z0-9.-]+:[0-9]+$ ]]; then
        echo "ERROR: ${machine} is not a GPU machine: root@<host>:<port>"
        echo "FAILED: nothing was run."
        exit 1
    fi
done
export CABBAGE_GPU_MACHINES="$*"

# --- Every setting and input is checked before the run gets an identity, in a scratch folder (the run checks again) ---
scratch="$( mktemp -d )"
if ! python3 001-python-list_training_set.py --input_project_root "${project_folder}" --input_config START_HERE-human_config.yaml --output_images "${scratch}/images.tsv"; then
    rm -rf "${scratch}"
    echo "FAILED: nothing was run."
    exit 1
fi
rm -rf "${scratch}"
# The human's approval of sending the training images (convention 44), before the run has an identity, so a refused run leaves none
if ! bash "${project_folder}/code/cabbage_RUN_tools/RUN-record_human_approval.sh" --check "${run_folder}" upload_to_rented_machines; then
    echo "FAILED: the human has not approved sending the training images to the rented machine. Nothing was run or sent."
    echo "The AI asks, and records the answer: bash code/cabbage_RUN_tools/RUN-record_human_approval.sh <run folder> upload_to_rented_machines ..."
    exit 1
fi

# --- Run identity: data number (input datasets), code number (scripts), settings number (configuration); ---
# --- the folder is renamed <step>___data_NN-code_NN-settings_NN-<details> (convention 34)               ---
if ! identity_output="$( bash "${project_folder}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh" "${run_folder}" )"; then
    echo "FAILED: the run identity could not be assigned (see the message above). Nothing was run."
    exit 1
fi
echo "${identity_output}" | head -n -1
run_folder="$( echo "${identity_output}" | tail -n 1 )"
run_name="$( basename "${run_folder}" )"
cd "${run_folder}"

configured_cores="$( python3 -c "import yaml; print( yaml.safe_load( open( 'START_HERE-human_config.yaml' ) ).get( 'cores', 4 ) )" )"
cores="${CABBAGE_CORES:-${configured_cores}}"
# Times: UTC; YYYYMMDD_HHMMSS in file names, "YYYY-MM-DD HH:MM:SS UTC" in text (CONVENTIONS.md convention 40)
started_epoch="$( date -u +%s )"
run_timestamp="$( date -u -d "@${started_epoch}" +%Y%m%d_%H%M%S )"
export CABBAGE_RUN_STARTED_AT="$( date -u -d "@${started_epoch}" "+%Y-%m-%d %H:%M:%S UTC" )"

mkdir -p logs
echo "CABBAGE ${step_name} ${run_name}: started ${CABBAGE_RUN_STARTED_AT} with ${cores} cores"
set +e
# --rerun-incomplete: outputs left half-written by an interrupted attempt are made again
snakemake --snakefile Snakefile --cores "${cores}" --printshellcmds --rerun-incomplete 2>&1 | tee "logs/RUN-workflow-${run_timestamp}.log"
snakemake_exit_code="${PIPESTATUS[0]}"
set -e
if [ "${snakemake_exit_code}" -ne 0 ]; then
    echo "FAILED: Snakemake exited with code ${snakemake_exit_code}. See logs/ and the messages above."
    echo "If a script or the configuration needs fixing, fix the template in code/ and copy a new run folder (convention 39);"
    echo "if the cause was outside the step (for example a pod that stopped), run this RUN-workflow.sh again, with the machine's address as it is now: the training starts again."
    echo "If a GPU machine is running, stop the pod in the Runpod console unless you are about to try again: it bills while it runs."
    exit "${snakemake_exit_code}"
fi

# --- Handoff: rebuild this step's output_to_input/ from ONE code version (CONVENTIONS.md convention 36) ---
if ! bash "${project_folder}/code/cabbage_RUN_tools/RUN-update_output_to_input.sh" "$( basename "${phase_folder}" )/${step_name}"; then
    echo "The run succeeded, but the handoff (output_to_input/) was not updated; see the message above."
fi

echo "Run log: ${run_folder}/output/5-output/5-run_log.md"
echo "REMINDER: stop the pods in the Runpod console now; they bill while they run."
echo "CABBAGE ${step_name} ${run_name}: finished $( date -u "+%Y-%m-%d %H:%M:%S UTC" )"
echo ""
# The evaluation points, the run log's last section (CONVENTIONS.md conventions 35 and 37)
sed -n '/^## Evaluation points/,$p' output/5-output/5-run_log.md
