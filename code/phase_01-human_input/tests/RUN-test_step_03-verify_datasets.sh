#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: tests of CABBAGE phase 1 step 3 (verify datasets) in a scratch project: the real import, steps 1 and 2 of made-up test data with the selection and the manifest as a human makes them, and rounds of step 3 through RUN-workflow.sh, with explicit checks (ASSERT lines) of every script's output and the failure cases
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_01-human_input/tests/RUN-test_step_03-verify_datasets.sh          exit 0 only if every check passes
#     add --keep to keep the scratch folder for inspection
# Needs the conda environment movement_primitives_ethogram.
set -u
tests_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
repository_folder="$( cd "${tests_folder}/../../.." && pwd )"
keep_scratch=0
[ "${1:-}" = "--keep" ] && keep_scratch=1

if ! command -v snakemake > /dev/null 2>&1 || ! command -v exiftool > /dev/null 2>&1; then
    conda_base="$( conda info --base 2> /dev/null || echo "${HOME}/miniforge3" )"
    # shellcheck disable=SC1091
    set +u; source "${conda_base}/etc/profile.d/conda.sh"; conda activate movement_primitives_ethogram; set -u
fi

base="$( mktemp -d /tmp/cabbage_step_03_tests-XXXXXX )"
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


# --- A scratch project: import, step 1, and its selection list -------------------------------------------------------
project="${base}/project"
data="${project}/human/input/added/outside_data"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/code/phase_01-human_input" "${data}" "${project}/protocols"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/code/phase_01-human_input/step_01-select_datasets" "${repository_folder}/code/phase_01-human_input/step_02-describe_datasets" "${repository_folder}/code/phase_01-human_input/step_03-verify_datasets" "${project}/code/phase_01-human_input/"
mkdir -p "${project}/protocols/current"; cp "${repository_folder}"/protocols/current/CABBAGE_Protocol-version_*.md "${project}/protocols/current/"
find "${project}/code" -name __pycache__ -prune -exec rm -rf {} +
python3 "${tests_folder}/make_test_data.py" "${data}"
printf x >> "$( find "${data}/skyflow_bad_plist/images" -type f | sort | head -n 1 )"   # so that it is not an exact copy of skyflow_bad_layout/images
mkdir "${data}/copies"; cp "$( find "${data}" -name phone_clip.MOV )" "${data}/copies/phone_clip.MOV"
printf 'Folder_Path\tAdditional_Image_Endings\noutside_data/timelapse_A\t\noutside_data/skyflow_export/images\t\noutside_data/skyflow_export/previews\t\noutside_data/timelapse B (2.5K)/images\t\noutside_data/unreadable_set\t\noutside_data/mixed_zone_set\t\noutside_data/skyflow_one_image/images\t\noutside_data/skyflow_wrong_count/images\t\noutside_data/turned_set\t\noutside_data/reversed_set\t\noutside_data/one_without_time_set\t\noutside_data/skyflow_bad_layout/images\t\noutside_data/skyflow_bad_plist/images\t\n' > "${project}/human/input/image_sets_sequential.tsv"
import_in() { bash "$1/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "$1/import.log" 2>&1; }
new_run() {   # $1 = step, $2 = details: copy the template and set the details
    bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" "phase_01-human_input/$1" > /dev/null
    bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${project}/analysis/phase_01-human_input/$1/$1___new-run_details_here" "$2" > /dev/null
}
import_in "${project}"
new_run step_01-select_datasets test_data
step_01="${project}/analysis/phase_01-human_input/step_01-select_datasets"
bash "${step_01}/step_01-select_datasets___new-test_data/RUN-workflow.sh" > "${base}/step_01.log" 2>&1
preparation="${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_01"
selection_list="$( ls "${preparation}"/*-human_dataset_selection-*-updated_00.tsv )"
step_02="${project}/analysis/phase_01-human_input/step_02-describe_datasets"
step="${project}/analysis/phase_01-human_input/step_03-verify_datasets"
step_code="${project}/code/phase_01-human_input/step_03-verify_datasets"
select_datasets() {   # $1 = output file, $2 = a Python condition on row (a dictionary): Include Yes where it holds
    python3 - "${selection_list}" "$1" "$2" <<'PYTHON'
import os, sys
list_path, output_path, condition = sys.argv[ 1 : ]
lines = [ line.rstrip( '\n' ).split( '\t' ) for line in open( list_path ) ]
names = [ header.split( ' (' )[ 0 ].replace( 'Human Input Required: ', '' ) for header in lines[ 0 ] ]
for line in lines[ 1 : ]:
    row = dict( zip( names, line ) )
    name = os.path.basename( row[ 'Added_Path' ] ).lower()
    row[ 'Kind' ] = 'Image_Set' if '.' not in name else 'Video' if name.endswith( ( '.mov', '.mp4' ) ) else 'Image' if name.endswith( ( '.jpg', '.png', '.heic', '.mpo', '.tif' ) ) else 'Other'
    if eval( condition, { 'row': row } ):
        line[ names.index( 'Include' ) ] = 'Yes'
open( output_path, 'w', newline = '' ).write( '\r\n'.join( '\t'.join( line ) for line in lines ) + '\r\n' )   # as a spreadsheet program saves it
PYTHON
}
added="${project}/human/input/added/cabbage_inputs/phase_01"
add_input() {   # $1 = a file in the preparation folder: the AI adds and imports it; prints its identifier
    chmod u+w "${added}"; cp "${preparation}/$1" "${added}/$1"
    import_in "${project}"
    python3 -c "print( next( line.split( '\t' )[ 0 ] for line in open( '${project}/human/input/imported/human_input_identifiers.tsv' ) if line.split( '\t' )[ 2 ] == '$1' ) )"
}
selection_name="$( basename "${selection_list}" | sed 's/-updated_00/-updated_01/' )"
select_datasets "${preparation}/${selection_name}" "row['Kind'] in ('Image_Set','Video') and '/copies/' not in row['Added_Path'] and not any( name in row['Added_Path'] for name in ( 'broken', 'unreadable' ) )"
selection="$( add_input "${selection_name}" )"
new_run step_02-describe_datasets test_data
sed -i "s/identifier_of_the_imported_selection_here/${selection}/" "${step_02}/step_02-describe_datasets___new-test_data/START_HERE-human_config.yaml"
bash "${step_02}/step_02-describe_datasets___new-test_data/RUN-workflow.sh" > "${base}/step_02.log" 2>&1
template="$( ls "${step_02}"/*/output/6-output/6-cabbage-*.tsv )"
check "steps 1 and 2 made the selection and the manifest template" test -s "${template}"
manifest_base="$( basename "${template}" | sed 's/^6-//; s/\.tsv$//' )"
fill_in() {   # $1 = version number, $2 = a Python statement on row (a dictionary of column names): the human's changes, on top of good values
    python3 - "${template}" "${preparation}/${manifest_base}-updated_$1.tsv" "$2" <<'PYTHON'
import sys
template, output_path, statement = sys.argv[ 1 : ]
lines = [ line.rstrip( '\n' ).split( '\t' ) for line in open( template ) ]
names = [ header.replace( 'Human Input Required: ', '' ).replace( 'Human Input Optional: ', '' ).split( ' (' )[ 0 ] for header in lines[ 0 ] ]
for position, line in enumerate( lines[ 1 : ] ):
    row = dict( zip( names, line ) )
    row.update( { 'Rotation_In_Degrees_Clockwise': '180', 'Interval_Between_Images_In_Seconds': '7', 'Interval_Status': 'Nominal', 'Interval_Evidence': 'setting', 'Camera_Number': '1', 'What_Counts_As_An_Individual': 'a square',
                  'Individual_Identification_Method': 'none', 'Individual_Identification': 'May_Be_Unidentified', 'Scene_Presence_Absence': 'Always_Present', 'Visibility': 'Always_Visible' } )
    exec( statement, { 'row': row, 'position': position } )
    lines[ position + 1 ] = [ row[ name ] for name in names ]
open( output_path, 'w', newline = '' ).write( '\r\n'.join( '\t'.join( line ) for line in lines ) + '\r\n' )
PYTHON
}

echo "== 1. Script 001: the manifest check, on drafts"
python3 "${tests_folder}/check_step_03_manifest_check.py" "${project}" "${template}" "${base}" "${step_code}/001-python-check_manifest.py" "${project}/code/phase_01-human_input/step_02-describe_datasets/006-python-write_manifest_template.py" > "${base}/manifest_check.log" 2>&1
grep "ASSERT\|==" "${base}/manifest_check.log"; grep -q "^Checks passed" "${base}/manifest_check.log" || { tail -n 5 "${base}/manifest_check.log"; failed=$(( failed + 1 )); }
passed=$(( passed + $( grep -c "ASSERT ok" "${base}/manifest_check.log" ) )); failed=$(( failed + $( grep -c "ASSERT FAILED" "${base}/manifest_check.log" ) ))

echo "== 2. Script 002: the contact sheets"
check "the same script as step 2's" cmp -s "${step_code}/002-python-make_contact_sheets.py" "${project}/code/phase_01-human_input/step_02-describe_datasets/007-python-make_contact_sheets.py"
python3 "${tests_folder}/check_contact_sheets.py" "${base}" "${step_code}/002-python-make_contact_sheets.py" > "${base}/contact_sheets.log" 2>&1
grep "ASSERT\|==" "${base}/contact_sheets.log"; grep -q "^Checks passed" "${base}/contact_sheets.log" || { tail -n 5 "${base}/contact_sheets.log"; failed=$(( failed + 1 )); }
passed=$(( passed + $( grep -c "ASSERT ok" "${base}/contact_sheets.log" ) )); failed=$(( failed + $( grep -c "ASSERT FAILED" "${base}/contact_sheets.log" ) ))

echo "== 3. A first round"
fill_in 01 "row.update( { 'Visibility': '' } ); row.update( { 'First_Image_To_Use': '2' } if 'timelapse_A' in row[ 'Added_Path' ] else {} ); row.update( { 'Include': 'No' } if 'two_streams' in row[ 'Added_Path' ] else {} )"
manifest="$( add_input "${manifest_base}-updated_01.tsv" )"
new_run step_03-verify_datasets manifest_updated_01
waiting="${step}/step_03-verify_datasets___new-manifest_updated_01"
bash "${waiting}/RUN-workflow.sh" > "${base}/no_identifier.log" 2>&1
check "a run refuses to start without the manifest's identifier, and gets no identity" bash -c "grep -q 'is not an imported identifier' '${base}/no_identifier.log' && [ ! -f '${waiting}/run_identity.tsv' ]"
sed -i "s/identifier_of_the_imported_manifest_here/${selection}/" "${waiting}/START_HERE-human_config.yaml"
bash "${waiting}/RUN-workflow.sh" > "${base}/wrong_identifier.log" 2>&1
check "and refuses the selection in place of a manifest" bash -c "grep -q 'is not a manifest' '${base}/wrong_identifier.log' && [ ! -f '${waiting}/run_identity.tsv' ]"
sed -i "s/${selection}/${manifest}/" "${waiting}/START_HERE-human_config.yaml"
bash "${waiting}/RUN-workflow.sh" > "${base}/run.log" 2>&1
run_exit=$?
run_folder="${step}/step_03-verify_datasets___data_01-code_01-settings_01-manifest_updated_01"
output="${run_folder}/output"
check "the run succeeds, and is named by its identity" bash -c "[ ${run_exit} = 0 ] && [ -s '${output}/4-output/4-run_log.md' ]"
check "its data is the manifest" grep -q "input datasets: ${manifest}$" "${run_folder}/run_identity.tsv"
number="$( tail -n +2 "${output}/1-output/1-manifest_checked.tsv" | wc -l )"
check "the checked manifest has the rows with Include Yes only, without Windows line endings" bash -c "[ ${number} = $(( $( tail -n +2 "${template}" | wc -l ) - 1 )) ] && ! grep -q \$'\r' '${output}/1-output/1-manifest_checked.tsv' && ! grep -q two_streams '${output}/1-output/1-manifest_checked.tsv'"
check "one sheet per dataset, turned as the manifest says, from its first image to use" bash -c "[ \$( ls '${output}/2-output/2-contact_sheets' | wc -l ) = ${number} ] && [ \"\$( tail -n +2 '${output}/2-output/2-contact_sheets.tsv' | cut -f7 | sort -u )\" = 180 ] && grep timelapse_A '${output}/2-output/2-contact_sheets.tsv' | cut -f4-6 | grep -qx \$'6\t2\t6'"

echo "== 4. Script 003: the message and the sheets for the human"
message="${output}/3-output/3-for_the_human.md"
sheets="${preparation}/${manifest_base}-updated_01-contact_sheets"
check "the sheets and the overview are in input_preparation, named by the manifest's version" bash -c "[ \$( ls '${sheets}' | wc -l ) = $(( number + 1 )) ] && cmp -s '${sheets}/0-overview.jpg' '${output}/2-output/2-overview.jpg'"
check "the message says what was checked, what is worth a look and what can wait" bash -c "grep -q 'updated_01.tsv: ${number} datasets, no problems' '${message}' && grep -q 'Worth a look: Include: selected in step 1, and left out here (two_streams.mp4)' '${message}' && grep -q 'can wait: Visibility (needed by phase 8)' '${message}'"
check "it says what to do if everything is right, and if not: the latest version and the next name" bash -c "grep -q 'If everything is right' '${message}' && grep -q -- '-updated_01.tsv$' '${message}' && grep -q -- '-updated_02.tsv$' '${message}'"
check "the run's last output is the message, after the evaluation points" bash -c "tail -n 30 '${base}/run.log' | grep -q 'What you do' && [ \$( grep -n '^## Evaluation points' '${base}/run.log' | head -1 | cut -d: -f1 ) -lt \$( grep -n 'What you do' '${base}/run.log' | tail -1 | cut -d: -f1 ) ]"
check "the message names no home folder and no full path of the scratch project" bash -c "! grep -q '/home/' '${message}' && ! grep -q '${base}' '${message}'"
fill_in 02 "row.update( { 'Rotation_In_Degrees_Clockwise': '90' } if 'timelapse_A' in row[ 'Added_Path' ] else {} )"
echo "a note by the human" > "${sheets}/note.txt"
bash "${run_folder}/RUN-workflow.sh" > "${base}/finished_again.log" 2>&1
check "running a finished run again reruns nothing; it gives the later version as the latest, and says so" bash -c "grep -q 'this run finished on' '${base}/finished_again.log' && ! grep -q 'rule ' '${base}/finished_again.log' && grep -q -- '-updated_02.tsv$' '${base}/finished_again.log' && grep -q -- '-updated_03.tsv$' '${base}/finished_again.log' && grep -q 'a later version than the one checked here' '${base}/finished_again.log'"
check "the sheets folder is left as it is" test -s "${sheets}/note.txt"
python3 "${run_folder}/003-python-write_for_the_human.py" --input_project_root "${project}" --input_manifest_name manifest.tsv --input_manifest "${output}/1-output/1-manifest_checked.tsv" --input_findings "${output}/1-output/1-findings.tsv" \
    --input_contact_sheets "${output}/2-output/2-contact_sheets" --input_overview "${output}/2-output/2-overview.jpg" --output_message - > "${base}/bad_name.log" 2>&1
check "a manifest whose name has no version number is refused" bash -c "grep -q 'does not end in -updated_NN.tsv' '${base}/bad_name.log'"

echo "== 5. Script 004: the run log"
log="${output}/4-output/4-run_log.md"
check "the run log gives the identity, software, manifest, findings, output and the message" bash -c "for part in 'Identity, data' 'ffmpeg:' 'Manifest: .*-updated_01.tsv (${manifest}; SHA-256 [0-9a-f]\{64\})' 'Findings: Problem 0, Worth a look' 'Checked manifest' 'Contact sheets: .*(${number})' 'What the human does next'; do grep -q \"\$part\" '${log}' || exit 1; done"
check "it has five evaluation points, as its last section" bash -c "[ \"\$( grep '^## ' '${log}' | tail -n 1 )\" = '## Evaluation points (for the human)' ] && sed -n '/^## Evaluation points/,\$p' '${log}' | grep -q '^5[.] '"
check "it names the protocol version and the environment is written" bash -c "grep -q '^- Protocol followed: version [0-9].*step 3' '${log}' && [ \$( grep -cv '^#' '${output}/4-output/4-environment.txt' ) -gt 10 ]"

echo "== 6. A second round, and failures"
manifest_2="$( add_input "${manifest_base}-updated_02.tsv" )"
new_run step_03-verify_datasets manifest_updated_02
sed -i "s/identifier_of_the_imported_manifest_here/${manifest_2}/" "${step}/step_03-verify_datasets___new-manifest_updated_02/START_HERE-human_config.yaml"
bash "${step}/step_03-verify_datasets___new-manifest_updated_02/RUN-workflow.sh" > "${base}/round_2.log" 2>&1
round_2="${step}/step_03-verify_datasets___data_02-code_01-settings_01-manifest_updated_02"
check "a new version is new data (data_02), with its own sheets; the first round's stay" bash -c "[ -s '${round_2}/output/4-output/4-run_log.md' ] && [ -d '${preparation}/${manifest_base}-updated_02-contact_sheets' ] && [ -d '${sheets}' ]"
check "its sheets follow the new values" bash -c "grep timelapse_A '${round_2}/output/2-output/2-contact_sheets.tsv' | cut -f7 | grep -qx 90"
fill_in 03 "row.update( { 'Rotation_In_Degrees_Clockwise': '17' } if position == 0 else {} )"
manifest_3="$( add_input "${manifest_base}-updated_03.tsv" )"
new_run step_03-verify_datasets with_a_problem
sed -i "s/identifier_of_the_imported_manifest_here/${manifest_3}/" "${step}/step_03-verify_datasets___new-with_a_problem/START_HERE-human_config.yaml"
bash "${step}/step_03-verify_datasets___new-with_a_problem/RUN-workflow.sh" > "${base}/problem.log" 2>&1
problem_exit=$?
check "a problem stops the run at its first script, saying what and where, before any sheet" bash -c "[ ${problem_exit} != 0 ] && grep -q '\"17\": allowed: 0, 90, 180 or 270' '${base}/problem.log' && [ ! -d '${step}/step_03-verify_datasets___data_03-code_01-settings_01-with_a_problem/output/2-output' ]"
echo "== 7. An older manifest is said to be one"
check_draft() { python3 "${step_code}/001-python-check_manifest.py" --input_project_root "${project}" --input_manifest "$1" > "${base}/draft.log" 2>&1; }
check_draft "${preparation}/${manifest_base}-updated_02.tsv"
check "the newest series: nothing is said" bash -c "! grep -q 'an older manifest' '${base}/draft.log'"
cp -p "${preparation}/${manifest_base}-updated_00.tsv" "${preparation}/${manifest_base}-data_01-code_02-settings_01-updated_00.tsv"; touch -d '+1 hour' "${preparation}/${manifest_base}-data_01-code_02-settings_01-updated_00.tsv"
check_draft "${preparation}/${manifest_base}-updated_02.tsv"
check "step 2 wrote a newer template of the same selection: said, as worth a look, with its name" bash -c "grep -q 'Step 2 has written a newer template of the same selection since (${manifest_base}-data_01-code_02-settings_01-updated_00.tsv)' '${base}/draft.log' && grep -q 'no problems' '${base}/draft.log'"
check_draft "${preparation}/${manifest_base}-data_01-code_02-settings_01-updated_00.tsv"
check "  and nothing of it is said of the newer one" bash -c "! grep -q 'an older manifest' '${base}/draft.log'"
rm "${preparation}/${manifest_base}-data_01-code_02-settings_01-updated_00.tsv"
newer_name="$( echo "${selection_name}" | sed 's/-updated_01/-updated_02/' )"
select_datasets "${preparation}/${newer_name}" "'timelapse_A' in row['Added_Path']"
newer="$( add_input "${newer_name}" )"
check_draft "${preparation}/${manifest_base}-updated_02.tsv"
check "a newer selection has been imported: said, as worth a look" bash -c "grep -q 'It was made from the selection ${selection}, and a newer one, ${newer}, has been imported since' '${base}/draft.log' && grep -q 'no problems' '${base}/draft.log'"
cut -f2- "${preparation}/${manifest_base}-updated_02.tsv" > "${preparation}/${manifest_base}-updated_09.tsv"
check_draft "${preparation}/${manifest_base}-updated_09.tsv"
check "  and it is said too when a column is missing" bash -c "grep -q 'missing: Added_File_Name' '${base}/draft.log' && grep -q 'It may be an older manifest: made from the selection ${selection}' '${base}/draft.log'"
rm "${preparation}/${manifest_base}-updated_09.tsv"

echo "added after the import" > "${base}/new.txt"
chmod u+w "${data}/documents"; cp "${base}/new.txt" "${data}/documents/new.txt"
new_run step_03-verify_datasets not_imported
sed -i "s/identifier_of_the_imported_manifest_here/${manifest}/; s/^cores: 8$/cores: 4/" "${step}/step_03-verify_datasets___new-not_imported/START_HERE-human_config.yaml"
bash "${step}/step_03-verify_datasets___new-not_imported/RUN-workflow.sh" > "${base}/not_imported.log" 2>&1
check "a run stops when the import is not up to date, and gets no identity" bash -c "grep -q 'not imported or not up to date' '${base}/not_imported.log' && [ ! -f '${step}/step_03-verify_datasets___new-not_imported/run_identity.tsv' ]"
check "the driver refuses to run the template in code/" bash -c "bash '${step_code}/RUN-workflow.sh' 2>&1 | grep -q 'not a run folder in analysis'"

echo "== The darkest usable brightness (2026-11-26)"
fill_in 90 "row[ 'darkest_usable_brightness' ] = '40'"
check_draft "${preparation}/${manifest_base}-updated_90.tsv"
check "a brightness from 0 to 255, the same on every row, is accepted" bash -c "! grep -q 'darkest_usable_brightness' '${base}/draft.log'"
fill_in 91 "row[ 'darkest_usable_brightness' ] = '300'"
check_draft "${preparation}/${manifest_base}-updated_91.tsv"
check "a brightness above 255 is a problem, with what is allowed" bash -c "grep -q 'darkest_usable_brightness' '${base}/draft.log' && grep -q '0 (black) to 255 (white)' '${base}/draft.log'"
fill_in 92 "row[ 'darkest_usable_brightness' ] = str( 20 + position )"
check_draft "${preparation}/${manifest_base}-updated_92.tsv"
check "different values on different rows are a problem: it is the same for every row" bash -c "grep -q 'darkest_usable_brightness' '${base}/draft.log'"
rm -f "${preparation}/${manifest_base}"-updated_9[012].tsv

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
if [ "${keep_scratch}" = 1 ]; then
    echo "Scratch folder kept: ${base}"
else
    chmod -R u+w "${base}" 2> /dev/null; rm -rf "${base}"
fi
[ "${failed}" = 0 ]
