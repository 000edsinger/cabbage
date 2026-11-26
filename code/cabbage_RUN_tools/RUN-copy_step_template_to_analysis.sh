#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 17 | Purpose: copy a CABBAGE step template from code/ into a new run folder in analysis/, recording where it came from (template path, git commit, checksum of every file)
# Human: Eric Edsinger
# 2026-11-22: clearer copy record outside git, and of the run folder's name (reviews of 2026-11-21 and 2026-11-22, decided by Eric).
#
# Usage, from anywhere:
#     bash code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh <phase>/<step>
# Example:
#     bash code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh phase_01-human_input/step_01-select_datasets
# Makes analysis/<phase>/<step>/<step>___new-run_details_here/ (Eric, 2026-11-21). The details are a placeholder: the AI
# asks the human what the run is, offers a specific suggestion, and sets the human's choice with
#     bash code/cabbage_RUN_tools/RUN-set_run_details.sh <run_folder> <details>
# RUN-workflow.sh refuses to run while the placeholder is there. When it runs, it gives the run its identity and renames
# it <step>___data_NN-code_NN-settings_NN-<details> (data = input datasets, code = scripts, settings = configuration;
# convention 34). The step name in front says which template the run was copied from (Eric, 2026-11-21).

set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: bash $0 <phase>/<step>"
    echo "(The run's details are set afterwards, with RUN-set_run_details.sh, once the human has chosen them.)"
    exit 1
fi
phase_and_step="${1%/}"
step_name="$( basename "${phase_and_step}" )"

cabbage_code_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." && pwd )"   # code/ (this script is in code/cabbage_RUN_tools/)
project_folder="$( cd "${cabbage_code_folder}/.." && pwd )"
template_folder="${cabbage_code_folder}/${phase_and_step}"
step_analysis_folder="${project_folder}/analysis/${phase_and_step}"
if [ ! -f "${template_folder}/RUN-workflow.sh" ]; then
    echo "ERROR: no step template at ${template_folder}"
    exit 1
fi

mkdir -p "${step_analysis_folder}"
run_folder="${step_analysis_folder}/${step_name}___new-run_details_here"
if [ -e "${run_folder}" ]; then
    echo "ERROR: ${run_folder#"${project_folder}"/} already exists: a copy still waiting for its details."
    echo "Set its details (RUN-set_run_details.sh) or delete it, then copy again."
    exit 1
fi

cp -r "${template_folder}" "${run_folder}"
find "${run_folder}" -name '__pycache__' -type d -prune -exec rm -rf {} +

template_relative="${template_folder#"${project_folder}"/}"
if ! git_commit="$( git -C "${project_folder}" rev-parse HEAD 2> /dev/null )"; then
    git_commit="none"
    template_state="the project is not a git repository, so the template's version is known only from the checksums below"
elif [ -n "$( git -C "${project_folder}" status --porcelain -- "${template_relative}" 2> /dev/null )" ]; then
    template_state="the template had changes not yet committed at copy time; the checksums below are what was copied"
else
    template_state="the template matched this commit at copy time"
fi
{
    echo "# Copied from template: ${template_relative}"
    echo "# Copied at: $( date -u "+%Y-%m-%d %H:%M:%S UTC" )"
    echo "# Git commit of the project at copy time: ${git_commit} (${template_state})"
    echo "# Run folder at copy time: ${run_folder#"${project_folder}"/} (renamed when its details are set and when it is run)"
    printf 'File_Path (relative to the run folder)\tSHA256_At_Copy (checksum of the file as copied from the template)\n'
    ( cd "${run_folder}" && find . -type f ! -name 'copied_from_template.tsv' -printf '%P\n' | sort | while read -r file_path; do
        printf '%s\t%s\n' "${file_path}" "$( sha256sum "${file_path}" | cut -d ' ' -f 1 )"
    done )
} > "${run_folder}/copied_from_template.tsv"

echo "Made ${run_folder#"${project_folder}"/}"
echo "Next:"
echo "  1. The AI asks the human for the run's details (letters, numbers, '_' and '.'), offering a specific suggestion,"
echo "     and sets them: bash code/cabbage_RUN_tools/RUN-set_run_details.sh ${run_folder#"${project_folder}"/} <details>"
echo "  2. START_HERE-human_config.yaml is filled in, then the run starts with its RUN-workflow.sh."
