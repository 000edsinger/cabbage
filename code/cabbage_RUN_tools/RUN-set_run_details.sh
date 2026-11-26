#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: give a new CABBAGE run folder the details the human chose, replacing the placeholder run_details_here
# Human: Eric Edsinger
# 2026-11-22: details must start with a letter or number (reviews of 2026-11-21 and 2026-11-22, decided by Eric).
#
# Usage:
#     bash code/cabbage_RUN_tools/RUN-set_run_details.sh <run_folder> <details>
# Example:
#     bash code/cabbage_RUN_tools/RUN-set_run_details.sh analysis/phase_01-human_input/step_01-select_datasets/step_01-select_datasets___new-run_details_here all_imported_input
#
# Rule (Eric, 2026-11-21): a copy is made as <step>___new-run_details_here. The details say what the run is, and are the
# human's choice: the AI asks, offering a specific suggestion the human can accept or replace, and never makes them up.
# Only a copy not yet run (<step>___new-...) can be given details; a run that has started keeps its name (convention 39).

set -euo pipefail

if [ "$#" -ne 2 ] || [ ! -d "$1" ]; then
    echo "Usage: bash $0 <run_folder> <details>"
    exit 1
fi
run_folder="$( cd "$1" && pwd )"
details="$2"
step_folder="$( dirname "${run_folder}" )"
step_name="$( basename "${step_folder}" )"
folder_name="$( basename "${run_folder}" )"

if [[ "${folder_name}" != "${step_name}___new-"* ]]; then
    echo "ERROR: ${folder_name} is not a copy waiting to run (${step_name}___new-...). A run that has started keeps its name."
    exit 1
fi
if ! [[ "${details}" =~ ^[A-Za-z0-9][A-Za-z0-9_.]*$ ]] || [ "${details}" = "run_details_here" ]; then
    echo "ERROR: the details may hold letters, numbers, '_' and '.' only (no spaces, no '-'), must start with a letter or number, and must replace the placeholder."
    exit 1
fi
new_folder="${step_folder}/${step_name}___new-${details}"
if [ -e "${new_folder}" ]; then
    echo "ERROR: ${new_folder} already exists."
    exit 1
fi
mv "${run_folder}" "${new_folder}"
echo "Run details set: ${new_folder}"
