#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 21, adapted for selecting datasets on 2026 November 24 | Purpose: tests of CABBAGE phase 1 step 1 (select datasets) in a scratch project: real import of made-up test data, a full run through RUN-workflow.sh, explicit checks (ASSERT lines) of every script's output, and the failure cases
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_01-human_input/tests/RUN-test_step_01-select_datasets.sh          exit 0 only if every check passes
#     add --keep to keep the scratch folder for inspection
#
# Needs the conda environment movement_primitives_ethogram (snakemake, ffmpeg for making the test videos, ffprobe, Pillow, pillow-heif, exiftool).
# The test data are made here (tiny videos, images, a Skyflow-like export, other files), so nothing outside the repository
# is needed. The step reads only the map; the files matter for the import.
set -u
tests_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
repository_folder="$( cd "${tests_folder}/../../.." && pwd )"
keep_scratch=0
[ "${1:-}" = "--keep" ] && keep_scratch=1

if ! command -v snakemake > /dev/null 2>&1 || ! command -v exiftool > /dev/null 2>&1; then
    conda_base="$( conda info --base 2> /dev/null || echo "${HOME}/miniforge3" )"
    # shellcheck disable=SC1091
    source "${conda_base}/etc/profile.d/conda.sh"
    conda activate movement_primitives_ethogram
fi

base="$( mktemp -d /tmp/cabbage_step_01_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}
column_value() {   # $1 = TSV file, $2 = column name, $3 = column holding the key, $4 = key value; prints the value
    python3 - "$1" "$2" "$3" "$4" <<'PYTHON'
import csv, sys
path, column, key_column, key = sys.argv[ 1 : ]
rows = list( csv.reader( open( path ), delimiter = '\t' ) )
names = [ header.split( ' (' )[ 0 ].replace( 'Human Input Required: ', '' ).replace( 'Human Input Optional: ', '' ) for header in rows[ 0 ] ]
for row in rows[ 1 : ]:
    if row[ names.index( key_column ) ] == key:
        print( row[ names.index( column ) ] ); break
PYTHON
}
equals() { [ "$1" = "$2" ]; }
not_empty() { [ -n "$1" ]; }
is_empty() { [ -z "$1" ]; }
contains() { case "$1" in *"$2"*) return 0 ;; esac; return 1; }

# --- A scratch project with the CABBAGE tools and this step's template ---------------------------------------------
make_project() {   # $1 = project folder
    mkdir -p "$1/code/cabbage_RUN_tools" "$1/code/phase_01-human_input" "$1/human/input/added/outside_data"
    cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "$1/code/cabbage_RUN_tools/"
    cp -r "${repository_folder}/code/phase_01-human_input/step_01-select_datasets" "$1/code/phase_01-human_input/"
    mkdir -p "$1/protocols/current"; cp "${repository_folder}"/protocols/current/CABBAGE_Protocol-version_*.md "$1/protocols/current/"
    find "$1/code" -name __pycache__ -prune -exec rm -rf {} +
    python3 "${tests_folder}/make_test_data.py" "$1/human/input/added/outside_data"
    printf 'Folder_Path\tAdditional_Image_Endings\noutside_data/timelapse_A\t\noutside_data/skyflow_export/images\t\noutside_data/skyflow_export/previews\t\noutside_data/timelapse B (2.5K)/images\t\noutside_data/unreadable_set\t\noutside_data/mixed_zone_set\t\noutside_data/skyflow_one_image/images\t\noutside_data/skyflow_wrong_count/images\t\noutside_data/turned_set\t\noutside_data/reversed_set\t\noutside_data/one_without_time_set\t\noutside_data/skyflow_bad_layout/images\t\noutside_data/skyflow_bad_plist/images\t\n' > "$1/human/input/image_sets_sequential.tsv"
}
import_in() { bash "$1/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "$1/import.log" 2>&1; }

project="${base}/project"
make_project "${project}"
step="${project}/analysis/phase_01-human_input/step_01-select_datasets"

echo "== 1. Import the test data, then retire one file (deleted after the first import)"
import_in "${project}"; check "first import succeeds" grep -q "" "${project}/human/input/imported/human_input_identifiers.tsv"
chmod u+w "${project}/human/input/added/outside_data/documents"
rm "${project}/human/input/added/outside_data/documents/old_notes.txt"
import_in "${project}"
check "second import succeeds and retires one identifier" bash -c "grep -c \$'\tRetired\t' '${project}/human/input/imported/human_input_identifiers.tsv' | grep -qx 1"

echo "== 2. Copy the template; the run refuses to start without its details"
bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_01-human_input/step_01-select_datasets > /dev/null
placeholder="${step}/step_01-select_datasets___new-run_details_here"
check "the copy is named with the placeholder" test -d "${placeholder}"
bash "${placeholder}/RUN-workflow.sh" > "${base}/refused.log" 2>&1
check "the run refuses while the placeholder is there" grep -q "has no details yet" "${base}/refused.log"
check "the copy tool refuses while a copy waits for its details" bash -c "! bash '${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh' phase_01-human_input/step_01-select_datasets > /dev/null 2>&1"
check "run details must start with a letter or number (.. is refused)" bash -c "! bash '${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh' '${placeholder}' .. > /dev/null 2>&1"
check "run details may not hold a dash" bash -c "! bash '${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh' '${placeholder}' a-b > /dev/null 2>&1"
check "the driver refuses to run the template in code/" bash -c "bash '${project}/code/phase_01-human_input/step_01-select_datasets/RUN-workflow.sh' 2>&1 | grep -q 'not a run folder in analysis'"
bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${placeholder}" test_data > /dev/null

echo "== 3. A full run"
bash "${step}/step_01-select_datasets___new-test_data/RUN-workflow.sh" > "${base}/run.log" 2>&1
run_exit=$?
run_folder="$( ls -d "${step}"/step_01-select_datasets___data_01-code_01-settings_01-test_data 2> /dev/null )"
check "the run succeeds" equals "${run_exit}" 0
check "the run folder is named <step>___data_01-code_01-settings_01-test_data" test -d "${run_folder}"
output="${run_folder}/output"
first_import="$( ls "${project}/human/input/imported" | grep '^import_record-' | sort | tail -1 | sed 's/^import_record-//; s/[.]tsv$//' )"
( cd "${output}" && find . -type f | sort | xargs sha256sum ) > "${base}/first_checksums"
check "the run log exists" test -s "${output}/5-output/5-run_log.md"
check "the run's last output is the message for the human" bash -c "tail -n 40 '${base}/run.log' | grep -q 'What you do'"
check "the run prints the evaluation points before the message" bash -c "grep -n '^## Evaluation points' '${base}/run.log' | head -1 | cut -d: -f1 > '${base}/evaluation_line' && grep -n 'What you do' '${base}/run.log' | tail -1 | cut -d: -f1 > '${base}/message_line' && [ \$( cat '${base}/evaluation_line' ) -lt \$( cat '${base}/message_line' ) ]"

echo "== 4. Script 001: input check"
check "image sets counted: 13" equals "$( column_value "${output}/1-output/1-input_check.tsv" Value Item Number_Of_Image_Sets )" 13
check "retired identifiers counted: 1" contains "$( column_value "${output}/1-output/1-input_check.tsv" Value Item Number_Of_Identifiers_Retired )" "1 "

echo "== 5. Script 002: rows filtered from the map and expanded"
rows="${output}/2-output/2-rows_filtered_from_map_and_expanded.tsv"
check "17 columns" bash -c "head -1 '${rows}' | awk -F'\t' '{exit !(NF==17)}'"
check "one row per image set (13 Image_Set rows)" bash -c "[ \$( awk -F'\t' '\$1==\"Image_Set\"' '${rows}' | wc -l ) = 13 ]"
check "the retired file is left out" bash -c "! grep -q old_notes.txt '${rows}'"
check "a set's Added_File_Name is the parent folder of its images" equals "$( column_value "${rows}" Added_File_Name Added_Path added/outside_data/skyflow_export/images )" "skyflow_export/images"
check "a set's number of images" equals "$( column_value "${rows}" Number_Of_Images_In_Set Added_Path added/outside_data/timelapse_A )" 6
set_identifier="$( column_value "${rows}" Identifier Added_Path added/outside_data/timelapse_A )"
expected_checksum="$( python3 -c "
import csv,hashlib,sys
rows=[r for r in csv.reader(open('${project}/human/input/imported/human_input_identifiers.tsv'),delimiter='\t') if r[13].startswith('${set_identifier} ')]
rows.sort(key=lambda r:int(r[0].rsplit('_image_',1)[1]))
print(hashlib.sha256('\n'.join(r[3] for r in rows).encode()).hexdigest())" )"
check "a set's checksum is over its images' checksums in order" equals "$( column_value "${rows}" Checksum Identifier "${set_identifier}" )" "${expected_checksum}"
check "kinds: Video, Image, Table, Document and Other all present" bash -c "for kind in Video Image Table Document Other; do awk -F'\t' -v k=\$kind '\$1==k{found=1}END{exit !found}' '${rows}' || exit 1; done"


echo "== 6. Script 003: the selection list"
template="$( ls "${output}"/3-output/3-cabbage-phase_01-human_dataset_selection-import_*.tsv )"
check "the list is named by its import" equals "$( basename "${template}" )" "3-cabbage-phase_01-human_dataset_selection-import_${first_import}.tsv"
check "two columns: Added_Path and Include" equals "$( head -1 "${template}" | tr '\t' '\n' | sed 's/ (.*//' | paste -sd, )" "Added_Path,Human Input Required: Include"
check "one row per file and image set" equals "$( tail -n +2 "${template}" | wc -l )" "$( tail -n +2 "${rows}" | wc -l )"
check "Include starts as No on every row" equals "$( tail -n +2 "${template}" | cut -f2 | sort -u )" No
check "every row has 2 cells" bash -c "awk -F'\t' 'NF!=2{exit 1}' '${template}'"
check "the paths are the map's, in the rows' order (grouped by kind: image sets first, then videos)" bash -c "[ \"\$( tail -n +2 '${template}' | cut -f1 )\" = \"\$( tail -n +2 '${rows}' | cut -f3 )\" ] && [ \"\$( tail -n +2 '${rows}' | cut -f1 | uniq | head -2 | paste -sd, )\" = Image_Set,Video ]"
check "an image set is given by its folder" bash -c "sed -n 2,14p '${template}' | grep -q '^added/outside_data/timelapse_A	No'"
sed 's/\tcabbage_outside_data_\([0-9]*\)\t\(.*table.tsv\)/\tcabbage_input_\1\t\2/' "${rows}" > "${base}/rows_with_input.tsv"
python3 "${run_folder}/003-python-write_selection_list.py" --input_rows "${base}/rows_with_input.tsv" --output_list "${base}/list_with_input.tsv" > "${base}/list.log" 2>&1
check "a file made for CABBAGE is left out" bash -c "grep -q '1 files made for CABBAGE left out' '${base}/list.log' && ! grep -q 'documents/table.tsv' '${base}/list_with_input.tsv' && [ \$( wc -l < '${base}/list_with_input.tsv' ) = \$(( \$( wc -l < '${template}' ) - 1 )) ]"
cut -f1-2 "${rows}" > "${base}/rows_short.tsv"
check "rows without the needed columns stop it" bash -c "! python3 '${run_folder}/003-python-write_selection_list.py' --input_rows '${base}/rows_short.tsv' --output_list '${base}/x.tsv' > /dev/null 2>&1 && [ ! -e '${base}/x.tsv' ]"

echo "== 7. Script 004: the message and the working copy"
preparation="${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_01"
working="${preparation}/$( basename "${template}" | sed 's/^3-//; s/\.tsv$/-updated_00.tsv/' )"
check "the working copy -updated_00 is in input_preparation" cmp -s "${working}" "${template}"
check "the message names -updated_01 as the next version" grep -q -- "-updated_01.tsv" "${output}/4-output/4-for_the_human.md"
check "the message counts in words (1 table, not 1 tables)" grep -q "1 table," "${output}/4-output/4-for_the_human.md"
again() {   # run 004 again on this run's template; $1 = message file
    python3 "${run_folder}/004-python-write_for_the_human.py" --input_project_root "${project}" --input_rows "${rows}" --input_list "${template}" \
        --input_run_identity data_01-code_01-settings_01 --output_message "$1" > /dev/null
}
# The human saves a revision: -updated_01
revision="${preparation}/$( basename "${working}" | sed 's/_00\.tsv$/_01.tsv/' )"
cp "${working}" "${revision}"; echo "edited by the human" >> "${revision}"
again "${base}/message_revision.md"
check "with -updated_01 present, the message gives it as the latest and names -updated_02 as the next" bash -c "grep -q -- \"\$( basename '${revision}' )\" '${base}/message_revision.md' && grep -q -- '-updated_02.tsv' '${base}/message_revision.md'"
check "the message always names step 1's own copy" grep -q "^Step 1's copy of the list: .*-updated_00.tsv (already there" "${base}/message_revision.md"
# The finished run is run again after the revision: nothing is rerun or rewritten, and the message gives the current versions
log_before="$( sha256sum "${output}/5-output/5-run_log.md" "${run_folder}/run_identity.tsv" )"
bash "${run_folder}/RUN-workflow.sh" > "${base}/finished_again.log" 2>&1
finished_exit=$?
check "running a finished run again says it finished, and reruns nothing" bash -c "[ ${finished_exit} = 0 ] && grep -q 'this run finished on' '${base}/finished_again.log' && ! grep -q 'Snakemake\|rule ' '${base}/finished_again.log'"
check "its run log and identity are not rewritten" bash -c "[ \"\$( sha256sum '${output}/5-output/5-run_log.md' '${run_folder}/run_identity.tsv' )\" = '${log_before}' ]"
check "it gives the human's revision as the latest, and -updated_02 as the next (never a name already taken)" bash -c "grep -q -- \"\$( basename '${revision}' )  (your latest revision)\" '${base}/finished_again.log' && grep -q -- '-updated_02.tsv' '${base}/finished_again.log'"
check "it prints the evaluation points" grep -q "^## Evaluation points" "${base}/finished_again.log"
# An earlier run on the same import (say, before a code correction) left a different -updated_00
echo "from an earlier run" >> "${working}"
again "${base}/message_rerun.md"
identity_copy="${preparation}/$( basename "${working}" | sed 's/-updated_00\.tsv$/-data_01-code_01-settings_01-updated_00.tsv/' )"
check "a different earlier -updated_00 is never overwritten" bash -c "tail -1 '${working}' | grep -q 'from an earlier run' && tail -1 '${revision}' | grep -q 'edited by the human'"
check "this run's copy is added beside it, named with the run's identity" cmp -s "${identity_copy}" "${template}"
check "the message says so plainly and names the earlier files" bash -c "grep -q 'already held a different table of the same import' '${base}/message_rerun.md' && grep -q -- \"\$( basename '${revision}' )\" '${base}/message_rerun.md'"
check "the message gives the new copy's next version" grep -q -- "-data_01-code_01-settings_01-updated_01.tsv" "${base}/message_rerun.md"
# The identity-named copy is itself taken by a different table: a further name, and the note again
echo "changed too" >> "${identity_copy}"
again "${base}/message_collision.md"
made_copy="$( ls "${preparation}"/*-data_01-code_01-settings_01-made_*-updated_00.tsv 2> /dev/null | head -n 1 )"
check "if the identity-named copy differs too, the copy gets a further name (made_<time>)" bash -c "[ -n '${made_copy}' ] && cmp -s '${made_copy}' '${template}'"
check "and the note names both earlier tables" bash -c "grep -q 'already held a different table' '${base}/message_collision.md' && grep -q -- \"\$( basename '${identity_copy}' )\" '${base}/message_collision.md'"
# A table from another import
other_import="${preparation}/cabbage-phase_01-human_dataset_selection-import_20990101_000000-updated_03.tsv"
echo "from another import" > "${other_import}"
again "${base}/message_other.md"
check "tables from other imports are named, as not this table" bash -c "grep -q 'Also in the folder' '${base}/message_other.md' && grep -q -- 'import_20990101_000000-updated_03.tsv' '${base}/message_other.md'"
rm "${other_import}"
check "the message names no home folder and no full path of the scratch project" bash -c "! grep -q '/home/' '${output}/4-output/4-for_the_human.md' && ! grep -q '${base}' '${output}/4-output/4-for_the_human.md'"

echo "== 8. Script 005: the run log"
log="${output}/5-output/5-run_log.md"
check "the run log gives the identity, software, input, output and the message" bash -c "for part in 'Identity, data' 'Snakemake:' 'Latest_Import' 'Selection list' 'What the human does next'; do grep -q \"\$part\" '${log}' || exit 1; done"
check "the run log records the working copy written outside the run folder" grep -q "Working copy for the human .*human/research_notebook/input_preparation/cabbage_inputs/phase_01/cabbage-phase_01-human_dataset_selection-import_.*-updated_00.tsv" "${log}"
check "the run log has three evaluation points, as its last section" bash -c "[ \"\$( grep '^## ' '${log}' | tail -n 1 )\" = '## Evaluation points (for the human)' ] && sed -n '/^## Evaluation points/,\$p' '${log}' | grep -q '^3[.] '"
check "the run log names the protocol version followed" grep -q "^- Protocol followed: version [0-9]" "${log}"
check "the run log counts the attempts (1)" grep -q "^- Attempts: 1 " "${log}"
check "the run log records the run tools' checksums" grep -q "^- RUN-assign_run_identity.sh: SHA-256 [0-9a-f]\{64\}" "${log}"
check "the whole software environment is written" bash -c "[ \$( grep -cv '^#' '${output}/5-output/5-environment.txt' ) -gt 10 ]"
python3 "${run_folder}/005-python-write_run_log.py" --input_run_folder "${run_folder}" --input_config "${run_folder}/START_HERE-human_config.yaml" \
    --input_check_table "${output}/1-output/1-input_check.tsv" --input_list "${template}" --input_message "${base}/message_revision.md" \
    --input_project_root "${project}" --output_run_log "${base}/log_with_revision.md" --output_environment "${base}/environment.txt" > /dev/null 2>&1
check "with a revision saved, the run log still names step 1's own copy as the working copy" grep -q "Working copy for the human .*-updated_00.tsv" "${base}/log_with_revision.md"

echo "== 9. Failures: the import not up to date, and a map with other columns"
echo "added after the import" > "${base}/new.txt"
chmod u+w "${project}/human/input/added/outside_data/documents"
cp "${base}/new.txt" "${project}/human/input/added/outside_data/documents/new.txt"
bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_01-human_input/step_01-select_datasets > /dev/null
bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_01-select_datasets___new-run_details_here" not_imported > /dev/null
not_imported="${step}/step_01-select_datasets___new-not_imported"
# another setting, so that the identity tool would give this folder a new identity if it ran before the import check
sed -i 's/^cores: 8$/cores: 4/' "${not_imported}/START_HERE-human_config.yaml"
bash "${not_imported}/RUN-workflow.sh" > "${base}/not_imported.log" 2>&1
check "a run stops when the import is not up to date, before any script runs" bash -c "grep -q 'not imported or not up to date' '${base}/not_imported.log' && [ ! -d '${not_imported}/output' ]"
check "a run refused by the import check gets no identity (its folder keeps its name, no settings row)" bash -c "[ -d '${not_imported}' ] && [ ! -f '${not_imported}/run_identity.tsv' ] && [ \$( tail -n +2 '${step}/settings.tsv' | wc -l ) = 1 ]"
other="${base}/other_columns"
mkdir -p "${other}/human/input/imported"
sed '1s/^Identifier (/Identifier_Changed (/' "${project}/human/input/imported/human_input_identifiers.tsv" > "${other}/human/input/imported/human_input_identifiers.tsv"
cp "${project}"/human/input/imported/import_record-*.tsv "${other}/human/input/imported/"
python3 "${run_folder}/001-python-check_inputs.py" --input_project_root "${other}" --input_import "${first_import}" --output_table "${other}/check.tsv" > "${base}/other_columns.log" 2>&1
other_exit=$?
check "script 001 stops on a map with other columns" bash -c "[ ${other_exit} = 1 ] && grep -q 'different columns' '${base}/other_columns.log'"

echo "== 10. A new import: a finished run folder is not run again on it; an import that only verifies is not new data"
import_in "${project}"
bash "${run_folder}/RUN-workflow.sh" > "${base}/rerun.log" 2>&1
rerun_exit=$?
check "running the finished run folder after a new import changes nothing: it says it finished, and keeps its name" bash -c "[ ${rerun_exit} = 0 ] && grep -q 'this run finished on' '${base}/rerun.log' && [ -d '${run_folder}' ]"
check "none of its outputs changed (checksums)" bash -c "[ \"\$( cd '${run_folder}/output' && find . -type f | sort | xargs sha256sum )\" = \"\$( cat '${base}/first_checksums' )\" ]"
changing_import="$( ls "${project}/human/input/imported" | grep '^import_record-' | sort | tail -1 | sed 's/^import_record-//; s/[.]tsv$//' )"
sleep 1
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" --verify > "${base}/verify.log" 2>&1
check "a --verify writes another import record" bash -c "[ \$( ls '${project}/human/input/imported' | grep -c '^import_record-' ) = 4 ]"
bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_01-human_input/step_01-select_datasets > /dev/null
bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_01-select_datasets___new-run_details_here" after_verify > /dev/null
bash "${step}/step_01-select_datasets___new-after_verify/RUN-workflow.sh" > "${base}/after_verify.log" 2>&1
check "a run after the --verify describes the import before it, as data_02" bash -c "[ -f '${step}/step_01-select_datasets___data_02-code_01-settings_01-after_verify/output/3-output/3-cabbage-phase_01-human_dataset_selection-import_${changing_import}.tsv' ] && grep -q 'human_input_import_${changing_import}' '${step}/data_sets.tsv'"


echo "== 11. Run identity: an exact repeat is refused; a folder that has its identity is refused if its settings or code change"
bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_01-human_input/step_01-select_datasets > /dev/null
bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_01-select_datasets___new-run_details_here" identity_test > /dev/null
identity_test="${step}/step_01-select_datasets___new-identity_test"
check "an exact repeat of a run (same data, code and settings) is refused" bash -c "bash '${project}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh' '${identity_test}' 2>&1 | grep -q 'same data, code and settings already exists'"
sed -i 's/^cores: 8$/cores: 2/' "${identity_test}/START_HERE-human_config.yaml"
identity_test="$( bash "${project}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh" "${identity_test}" | tail -n 1 )"
check "with other settings it gets its own identity (settings_02)" bash -c "[[ '${identity_test}' == *___data_02-code_01-settings_02-identity_test ]]"
sed -i 's/^cores: 2$/cores: 3/' "${identity_test}/START_HERE-human_config.yaml"
bash "${project}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh" "${identity_test}" > "${base}/settings_changed.log" 2>&1
check "changed settings in a folder with an identity are refused, naming the settings and not the code" bash -c "grep -q 'the settings (START_HERE-human_config.yaml) changed' '${base}/settings_changed.log' && ! grep -q 'the code' '${base}/settings_changed.log'"
sed -i 's/^cores: 3$/cores: 2/' "${identity_test}/START_HERE-human_config.yaml"
touch "${identity_test}/.DS_Store"
bash "${project}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh" "${identity_test}" > "${base}/code_changed.log" 2>&1
check "a file added to a folder with an identity is refused, naming the file and not the settings" bash -c "grep -q 'added .DS_Store' '${base}/code_changed.log' && ! grep -q 'the settings' '${base}/code_changed.log'"
rm "${identity_test}/.DS_Store"
first_assigned="$( sha256sum "${identity_test}/run_identity.tsv" )"
bash "${project}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh" "${identity_test}" > /dev/null 2>&1
check "the same identity again keeps run_identity.tsv as first written" bash -c "[ \"\$( sha256sum '${identity_test}/run_identity.tsv' )\" = '${first_assigned}' ]"

echo "== 12. Step signoff: only a finished run; the record is kept in the step folder"
check "an unfinished run cannot be signed off" bash -c "! bash '${project}/code/cabbage_RUN_tools/RUN-record_step_signoff.sh' '${identity_test}' 'Test Human' > /dev/null 2>&1"
bash "${project}/code/cabbage_RUN_tools/RUN-record_step_signoff.sh" "${run_folder}" "Test Human" "evaluation points checked" > /dev/null 2>&1
check "a finished run's signoff is recorded in step_signoff.tsv, with its identity and 3 evaluation points" bash -c "tail -n 1 '${step}/step_signoff.tsv' | grep -qP '\\tTest Human\\t'\"\$( basename '${run_folder}' )\"'\\tdata_01-code_01-settings_01\\t.*\\t3: Rows; The working copy'"

echo "== 13. An import that only updates a file's times is new data (every step reads the latest import)"
chmod u+w "${project}/human/input/added/outside_data/documents"; touch "${project}/human/input/added/outside_data/documents/table.tsv"
import_in "${project}"
check "the import record has an Updated row" bash -c "grep -q \$'^Updated\t' \"\$( ls -d '${project}'/human/input/imported/import_record-*.tsv | sort | tail -n 1 )\""
bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_01-human_input/step_01-select_datasets > /dev/null
bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_01-select_datasets___new-run_details_here" after_update > /dev/null
check "a new run then gets a new data number (data_03)" bash -c "bash '${project}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh' '${step}/step_01-select_datasets___new-after_update' | tail -n 1 | grep -q '___data_03-'"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
if [ "${keep_scratch}" = 1 ]; then
    echo "Scratch folder kept: ${base}"
else
    chmod -R u+w "${base}" 2> /dev/null; rm -rf "${base}"
fi
[ "${failed}" = 0 ]
