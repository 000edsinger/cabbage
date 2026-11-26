#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 17, adapted for phase 1 step 3 (verify datasets) on 2026 November 24 | Purpose: the one driver for a CABBAGE step run: check the import, give the run its identity, run its Snakemake workflow inside this run folder, and print the evaluation points and what the human does next
# This step has no handoff (output_to_input/): its output, the contact sheets, is for the human; step 4 reads the same imported manifest.
# Human: Eric Edsinger
# 2026-11-22: import check before the identity; exact guard; a finished run is not run again; --rerun-incomplete; evaluation points (reviews of 2026-11-21 and 2026-11-22, decided by Eric).
#
# Usage, from inside a run folder in analysis/ (never the template in code/):
#     bash RUN-workflow.sh
# Optional: CABBAGE_CORES=16 bash RUN-workflow.sh   (otherwise "cores" from START_HERE-human_config.yaml)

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
if ! command -v snakemake > /dev/null 2>&1 || ! command -v ffmpeg > /dev/null 2>&1; then
    conda_base="$( conda info --base 2> /dev/null || echo "${HOME}/miniforge3" )"
    # shellcheck disable=SC1091
    source "${conda_base}/etc/profile.d/conda.sh"
    conda activate movement_primitives_ethogram
fi
for required_command in snakemake ffmpeg ffprobe python3; do
    if ! command -v "${required_command}" > /dev/null 2>&1; then
        echo "ERROR: ${required_command} not found. Activate the conda environment movement_primitives_ethogram."
        exit 1
    fi
done

# --- A finished run is not run again: its folder is the record of what ran (convention 39; reviews of 2026-11-22). ---
# --- Its evaluation points are printed, and its message, with the table's current versions worked out now, so a  ---
# --- human who has saved revisions since is never told to save over one.                                         ---
if [ -f output/4-output/4-run_log.md ]; then
    finished_at="$( sed -n 's/^- Log written: //p' output/4-output/4-run_log.md | head -n 1 )"
    echo "CABBAGE ${step_name} ${run_name}: this run finished on ${finished_at}. A finished run is not run again; nothing was changed."
    echo "Run log: ${run_folder}/output/4-output/4-run_log.md"
    echo ""
    sed -n '/^## Evaluation points/,$p' output/4-output/4-run_log.md
    manifest_identifier="$( sed -n 's/^data\t.*input datasets: //p' run_identity.tsv )"
    manifest_name="$( awk -F'\t' -v identifier="${manifest_identifier}" '$1==identifier{print $3}' "${project_folder}/human/input/imported/human_input_identifiers.tsv" )"
    echo "(The message of this run, with the manifest's latest version and next name as they are now:)"
    echo ""
    python3 003-python-write_for_the_human.py --input_project_root "${project_folder}" --input_manifest_name "${manifest_name}" \
        --input_manifest output/1-output/1-manifest_checked.tsv --input_findings output/1-output/1-findings.tsv \
        --input_contact_sheets output/2-output/2-contact_sheets --input_overview output/2-output/2-overview.jpg --output_message - --refresh_only
    exit 0
fi

# --- Before anything else: the human input must be imported and up to date (CONVENTIONS.md convention 42, Eric 2026-11-19), ---
# --- so a run refused here leaves no identity behind (review 2026-11-21, finding 2.6)                                     ---
if ! bash "${project_folder}/code/cabbage_RUN_tools/RUN-import_human_input.sh" --check; then
    echo "FAILED: the human input is not imported or not up to date (see the message above). Nothing was run."
    echo "The AI runs the import first, with the human's approval: bash code/cabbage_RUN_tools/RUN-import_human_input.sh (with --dry-run first)"
    exit 1
fi

# --- The configuration must name an imported manifest, before the run gets an identity ---
if ! python3 - "${project_folder}" <<'PYTHON'
import os, sys, yaml
project = sys.argv[ 1 ]
datasets = yaml.safe_load( open( 'START_HERE-human_config.yaml' ) ).get( 'datasets' ) or []
identifiers = [ str( dataset.get( 'dataset_identifier', '' ) ) for dataset in datasets ]
if len( identifiers ) != 1:
    sys.exit( 'ERROR: START_HERE-human_config.yaml must name exactly one dataset_identifier: the imported manifest.' )
for line in open( os.path.join( project, 'human', 'input', 'imported', 'human_input_identifiers.tsv' ) ):
    parts = line.rstrip( '\n' ).split( '\t' )
    if parts[ 0 ] == identifiers[ 0 ]:
        if parts[ 10 ] != 'Imported':
            sys.exit( 'ERROR: ' + identifiers[ 0 ] + ' is no longer in use (retired): ' + parts[ 2 ] )
        if not parts[ 1 ].startswith( 'added/cabbage_inputs/phase_01/' ) or '-human_manifest_template-' not in parts[ 2 ]:
            sys.exit( 'ERROR: ' + identifiers[ 0 ] + ' is not a manifest (the template of step 2 with the human\'s values): ' + parts[ 1 ] )
        sys.exit( 0 )
sys.exit( 'ERROR: ' + identifiers[ 0 ] + ', named in START_HERE-human_config.yaml, is not an imported identifier. Give the identifier of the imported manifest.' )
PYTHON
then
    echo "FAILED: nothing was run."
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
    echo "if the cause was outside the step (for example a full disk), run this RUN-workflow.sh again to finish the run."
    exit "${snakemake_exit_code}"
fi

echo "Run log: ${run_folder}/output/4-output/4-run_log.md"
echo "CABBAGE ${step_name} ${run_name}: finished $( date -u "+%Y-%m-%d %H:%M:%S UTC" )"
echo ""
# The evaluation points, the run log's last section (CONVENTIONS.md conventions 35 and 37)
sed -n '/^## Evaluation points/,$p' output/4-output/4-run_log.md
# Last, so it is fresh for the AI and on screen: what the human does next, written by script 003 (Eric, 2026-11-21)
cat output/3-output/3-for_the_human.md
