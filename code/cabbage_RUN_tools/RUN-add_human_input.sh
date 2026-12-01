#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: add one finished file from human/research_notebook/input_preparation/cabbage_inputs/ to human/input/added/ and import it: checked first, unlocked only for the copy, and taken back if the import would do anything else
# Human: Eric Edsinger
#
# Usage (run by the AI, with the human's approval: its permission rules ask first):
#     bash code/cabbage_RUN_tools/RUN-add_human_input.sh human/research_notebook/input_preparation/cabbage_inputs/phase_NN/<file>
#
# 1. The step's own check, for a selection (phase 1 step 2's) or a manifest (step 3's). Problems stop it.
# 2. The import must be up to date, so that this file is the only change.
# 3. The file's folder in human/input/added/cabbage_inputs/ is unlocked, the file copied, the copy compared, the folder locked.
# 4. A dry run must show exactly this one new file. Otherwise the copy is taken back, and the folder locked again.
# 5. The import, which locks everything again. The file's identifier is printed last.
#
# It never touches outside_data/, never writes over a file, and leaves the folder locked however it ends.
# Why (Eric, 2026-11-24): the unlocking and copying were typed by the AI each time, once in a way its approval rule may not have
# matched. As one script it is done the same way each time, with one rule (brainstorms/code_ai_and_human.md).

set -euo pipefail
if [ "$#" -ne 1 ]; then
    echo "Usage: bash $0 human/research_notebook/input_preparation/cabbage_inputs/phase_NN/<file>"
    exit 1
fi
project_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../.." && pwd )"
if [ ! -f "$1" ] || [ -L "$1" ]; then
    echo "ERROR: not a file: $1"
    exit 1
fi
source_file="$( realpath "$1" )"
preparation="$( realpath "${project_folder}" )/human/research_notebook/input_preparation/cabbage_inputs"
phase="$( basename "$( dirname "${source_file}" )" )"
name="$( basename "${source_file}" )"
if [ "$( dirname "$( dirname "${source_file}" )" )" != "${preparation}" ] || ! [[ "${phase}" =~ ^phase_(0[1-9]|10)$ ]]; then
    echo "ERROR: not in human/research_notebook/input_preparation/cabbage_inputs/phase_NN/: $1"
    exit 1
fi
folder="${project_folder}/human/input/added/cabbage_inputs/${phase}"
target="${folder}/${name}"
import_tool="${project_folder}/code/cabbage_RUN_tools/RUN-import_human_input.sh"
if [ -e "${target}" ]; then
    echo "ERROR: ${name} is in human/input/added/cabbage_inputs/${phase}/ already$( cmp -s "${source_file}" "${target}" && echo ', the same file' || echo ', with other contents; give the new version the next number' ). Nothing was changed."
    exit 1
fi

# --- 1. The step's own check ---
case "${name}" in
    *-human_dataset_selection-*.tsv) check="phase_01-human_input/step_02-describe_datasets/001-python-check_selection.py --input_selection" ;;
    *-human_manifest_template-*.tsv) check="phase_01-human_input/step_03-verify_datasets/001-python-check_manifest.py --input_manifest" ;;
    cabbage-phase_02-human_depictions-*.tsv) check="phase_02-segmentation/step_02-correct_segmentation/001-python-check_human_depictions.py --input_human_depictions" ;;
    cabbage-phase_02-human_test_depictions-*.tsv) check="phase_02-segmentation/step_04-apply_yolo/000-python-check_human_test_depictions.py --input_human_test_depictions" ;;
    *) check="" ;;
esac
if [ -n "${check}" ]; then
    # shellcheck disable=SC2086
    if ! python3 "${project_folder}/code/"${check} "${source_file}" --input_project_root "${project_folder}"; then
        echo "STOPPED: the check found problems. Nothing was changed."
        exit 1
    fi
else
    echo "(No check script is known for this kind of file.)"
fi

# --- 2. Nothing else is waiting to be imported ---
if ! bash "${import_tool}" --check; then
    echo "STOPPED: the import is not up to date, so this file would not be the only change. Nothing was changed."
    exit 1
fi

# --- 3. The copy, with the folder unlocked for it alone ---
lock() { chmod a-w "${folder}"; }
take_back() { chmod u+w "${folder}"; rm -f "${target}"; lock; }
trap lock EXIT
chmod u+w "${folder}"
cp -n "${source_file}" "${target}"
lock
if ! cmp -s "${source_file}" "${target}"; then
    take_back
    echo "STOPPED: the copy is not the same as the file; it was taken back."
    exit 1
fi

# --- 4. The dry run ---
plan="$( bash "${import_tool}" --dry-run 2>&1 )" && planned=1 || planned=0
echo "${plan}"
only_this_one() {
    grep -Eq '^ *new single files: +1$' <<< "${plan}" && grep -Eq '^ *kept, same checksum: +0 ' <<< "${plan}" && grep -Eq '^ *moved, same checksum: +0 ' <<< "${plan}" \
        && grep -Eq '^ *new image sets: +0 ' <<< "${plan}" && grep -Eq '^ *retired: +0$' <<< "${plan}"
}
if [ "${planned}" = 0 ] || ! only_this_one; then
    take_back
    echo "STOPPED: the import would do something else than add this one file; the copy was taken back. Nothing was imported."
    exit 1
fi

# --- 5. The import ---
if ! bash "${import_tool}"; then
    echo "FAILED: the import did not finish (see above). The file is in human/input/added/cabbage_inputs/${phase}/; run the import again."
    exit 1
fi
awk -F'\t' -v path="added/cabbage_inputs/${phase}/${name}" '$2==path && $11=="Imported"{print "Added and imported: " $3 " is " $1}' "${project_folder}/human/input/imported/human_input_identifiers.tsv"
