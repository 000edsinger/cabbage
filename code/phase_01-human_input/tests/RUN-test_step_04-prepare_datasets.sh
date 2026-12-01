#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: light tests of CABBAGE phase 1 step 4 (prepare datasets) in a scratch project: every turn, whole runs of steps 1 to 4 on made-up test data, the refusals, and the handoff
# Human: Eric Edsinger
# 2026-11-26: the human's word is recorded as the run's datasets_verified approval (RUN-record_human_approval.sh), from a made-up session under a scratch home folder (Eric, 2026-11-25).
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_01-human_input/tests/RUN-test_step_04-prepare_datasets.sh          exit 0 only if every check passes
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

base="$( mktemp -d /tmp/cabbage_step_04_tests-XXXXXX )"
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
export HOME="${base}/home"   # the made-up session transcripts are looked for here (code/cabbage_RUN_tools/tests/make_fake_session.py)
mkdir -p "${HOME}"
test_session=11111111-aaaa-bbbb-cccc-000000000004
data="${project}/human/input/added/outside_data"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/code/phase_01-human_input" "${data}" "${project}/protocols"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/code/phase_01-human_input/step_01-select_datasets" "${repository_folder}/code/phase_01-human_input/step_02-describe_datasets" "${repository_folder}/code/phase_01-human_input/step_03-verify_datasets" "${repository_folder}/code/phase_01-human_input/step_04-prepare_datasets" "${project}/code/phase_01-human_input/"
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

step_04="${project}/analysis/phase_01-human_input/step_04-prepare_datasets"
step_04_code="${project}/code/phase_01-human_input/step_04-prepare_datasets"
new_step_04_run() {   # $1 = details, $2 = manifest identifier, $3 = the human's answer to the AI's question, or not_yet
    new_run step_04-prepare_datasets "$1"
    sed -i "s/identifier_of_the_imported_manifest_here/$2/" "${step_04}/step_04-prepare_datasets___new-$1/START_HERE-human_config.yaml"
    if [ "$3" != not_yet ]; then
        python3 "${repository_folder}/code/cabbage_RUN_tools/tests/make_fake_session.py" "${HOME}" "${project}" "${test_session}" "Are the contact sheets of step 3 right, so that run $1 may prepare $2?" "$3"
        CLAUDECODE=1 CLAUDE_CODE_SESSION_ID="${test_session}" bash "${project}/code/cabbage_RUN_tools/RUN-record_human_approval.sh" "${step_04}/step_04-prepare_datasets___new-$1" datasets_verified "A. Person" \
            "Are the contact sheets of step 3 right, so that run $1 may prepare $2?" "$3" > /dev/null
    fi
}
run_step_03() {   # $1 = details, $2 = manifest identifier
    new_run step_03-verify_datasets "$1"
    sed -i "s/identifier_of_the_imported_manifest_here/$2/" "${step}/step_03-verify_datasets___new-$1/START_HERE-human_config.yaml"
    bash "${step}/step_03-verify_datasets___new-$1/RUN-workflow.sh" > "${base}/step_03-$1.log" 2>&1
}
turns="row.update( { 'Rotation_In_Degrees_Clockwise': '0' } if 'skyflow' in row[ 'Added_Path' ] else {} ); row.update( { 'Include': 'No' } if 'two_streams' in row[ 'Added_Path' ] else {} ); row.update( { 'First_Image_To_Use': '2', 'Last_Image_To_Use': '3' } if 'timelapse_A' in row[ 'Added_Path' ] else {} )"

echo "== 1. Scripts 003 and 004: every turn"
check "001 is the same script as step 3's" cmp -s "${step_04_code}/001-python-check_manifest.py" "${step_code}/001-python-check_manifest.py"
python3 "${tests_folder}/check_step_04_copies.py" "${base}" "${step_04_code}/003-python-prepare_copies.py" "${step_04_code}/004-python-verify_copies.py" > "${base}/copies.log" 2>&1
grep "ASSERT\|==" "${base}/copies.log"; grep -q "^Checks passed" "${base}/copies.log" || { tail -n 5 "${base}/copies.log"; failed=$(( failed + 1 )); }
passed=$(( passed + $( grep -c "ASSERT ok" "${base}/copies.log" ) )); failed=$(( failed + $( grep -c "ASSERT FAILED" "${base}/copies.log" ) ))
find "${project}/code" -name __pycache__ -prune -exec rm -rf {} +

echo "== 2. What must come first"
fill_in 01 "${turns}"
manifest="$( add_input "${manifest_base}-updated_01.tsv" )"
new_step_04_run before_the_word "${manifest}" not_yet
bash "${step_04}/step_04-prepare_datasets___new-before_the_word/RUN-workflow.sh" > "${base}/not_yet.log" 2>&1
check "a run refuses to start without the human's word, and gets no identity" bash -c "grep -q 'This run has no datasets_verified approval' '${base}/not_yet.log' && [ ! -f '${step_04}/step_04-prepare_datasets___new-before_the_word/run_identity.tsv' ]"
new_run step_04-prepare_datasets old_setting
sed -i "s/identifier_of_the_imported_manifest_here/${manifest}/" "${step_04}/step_04-prepare_datasets___new-old_setting/START_HERE-human_config.yaml"
echo 'verified_by_the_human: "A. Person, 2026-11-24"' >> "${step_04}/step_04-prepare_datasets___new-old_setting/START_HERE-human_config.yaml"
bash "${step_04}/step_04-prepare_datasets___new-old_setting/RUN-workflow.sh" > "${base}/old_setting.log" 2>&1
check "the human's word as a setting, as before 2026-11-26, is refused" bash -c "grep -q 'verified_by_the_human is no longer a setting' '${base}/old_setting.log' && [ ! -f '${step_04}/step_04-prepare_datasets___new-old_setting/run_identity.tsv' ]"
new_step_04_run before_step_03 "${manifest}" 'Yes, they are right.'
bash "${step_04}/step_04-prepare_datasets___new-before_step_03/RUN-workflow.sh" > "${base}/no_step_03.log" 2>&1
no_step_03_exit=$?
check "a run refuses to start if step 3 has not finished on this manifest, and gets no identity" bash -c "[ ${no_step_03_exit} != 0 ] && grep -q 'has no finished run on ${manifest}' '${base}/no_step_03.log' && [ ! -f '${step_04}/step_04-prepare_datasets___new-before_step_03/run_identity.tsv' ]"
rm -rf "${step_04}"

echo "== 3. A run"
run_step_03 manifest_updated_01 "${manifest}"
new_step_04_run prepared "${manifest}" 'Yes, they are right.'
bash "${step_04}/step_04-prepare_datasets___new-prepared/RUN-workflow.sh" > "${base}/run.log" 2>&1
run_exit=$?
run_folder="${step_04}/step_04-prepare_datasets___data_01-code_01-settings_01-prepared"
output="${run_folder}/output"
copies="${output}/3-output/3-${manifest}-prepared_datasets"
datasets_table="${output}/4-output/4-${manifest}-prepared_datasets.tsv"
check "the run succeeds, and is named by its identity" bash -c "[ ${run_exit} = 0 ] && [ -s '${output}/5-output/5-run_log.md' ]"
number="$( tail -n +2 "${datasets_table}" | wc -l )"
check "one row per dataset with Include Yes, with all the manifest's columns" bash -c "[ ${number} = \$( tail -n +2 '${output}/1-output/1-manifest_checked.tsv' | wc -l ) ] && [ \$( head -1 '${datasets_table}' | awk -F'\t' '{print NF}' ) = $(( 9 + 68 )) ] && [ \$( awk -F'\t' '{print NF}' '${datasets_table}' | sort -u | wc -l ) = 1 ]"
check "every original has its copy, and nothing else is there" bash -c "[ \$( find '${copies}' -type f ! -name .snakemake_timestamp | wc -l ) = \$( tail -n +2 '${output}/2-output/2-files_to_prepare.tsv' | wc -l ) ]"
check "nothing is cut: all 6 images of a set whose usable part is 2 to 3 are copied" bash -c "grep timelapse_A '${datasets_table}' | cut -f4-7 | grep -qx \$'6\t2\t3\t2'"
check "the originals are as they were (the import's check passes, and 004 compared them)" bash -c "bash '${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh' --check"
check "a portrait phone video (90 clockwise) turned 180 is 270 clockwise" bash -c "f=\$( grep phone_portrait '${datasets_table}' | cut -f3 ); ffprobe -v error -show_entries stream_side_data=rotation -of csv=p=0 \"${copies}/\${f}\" | grep -q '^90'"
check "the handoff holds the copies, their table and the datasets' table" bash -c "h='${project}/analysis/phase_01-human_input/output_to_input/step_04-prepare_datasets/${manifest}'; [ -d \"\${h}/3-${manifest}-prepared_datasets/\" ] && [ -s \"\${h}/3-${manifest}-prepared_files.tsv\" ] && [ -s \"\${h}/4-${manifest}-prepared_datasets.tsv\" ]"
log="${output}/5-output/5-run_log.md"
check "the run log names the step 3 run, the human's word (the approval, in full, and not as a change to the run), every dataset's verification and jpegtran" bash -c "grep -q 'Verified by step 3 run: step_03-verify_datasets___data_01' '${log}' && grep -q 'answer: Yes, they are right.' '${log}' && ! grep -q 'Added: human_approvals.tsv' '${log}' && [ \$( grep -c '^| cabbage_outside_data_' '${log}' ) = ${number} ] && grep -q '^- jpegtran: ' '${log}'"
check "its last section is five evaluation points" bash -c "[ \"\$( grep '^## ' '${log}' | tail -n 1 )\" = '## Evaluation points (for the human)' ] && sed -n '/^## Evaluation points/,\$p' '${log}' | grep -q '^5[.] '"
bash "${run_folder}/RUN-workflow.sh" > "${base}/again.log" 2>&1
check "a finished run is not run again" bash -c "grep -q 'this run finished on' '${base}/again.log' && ! grep -q 'rule ' '${base}/again.log'"

echo "== 4. Fixed automatically, and the human is told"
fill_in 02 "${turns}; row.update( { 'Rotation_In_Degrees_Clockwise': '180' } ); row.update( { 'Mirror': 'Horizontal' } if row[ 'Kind' ] == 'Video' else {} )"
manifest_2="$( add_input "${manifest_base}-updated_02.tsv" )"
run_step_03 manifest_updated_02 "${manifest_2}"
new_step_04_run odd_and_mirrored "${manifest_2}" 'Yes, they are right.'
bash "${step_04}/step_04-prepare_datasets___new-odd_and_mirrored/RUN-workflow.sh" > "${base}/fixed.log" 2>&1
fixed_exit=$?
fixed="$( echo "${step_04}"/*-odd_and_mirrored )"
check "JPEGs of odd sizes and mirrored videos are prepared and verified" bash -c "[ ${fixed_exit} = 0 ] && [ -s '${fixed}/output/5-output/5-run_log.md' ]"
check "the last thing the run says is which they are, and that nothing is lost" bash -c "tail -n 1 '${base}/fixed.log' | grep 'For you to know' | grep 'skyflow_export' | grep 'phone_clip.MOV' | grep -q 'Nothing is lost'"
check "they are counted as stored instead, and the others are not" bash -c "awk -F'\t' '\$2==\"skyflow_export/images\"{print \$7}' '${fixed}/output/4-output/4-verification.tsv' | grep -qx 5 && awk -F'\t' '\$2==\"phone_clip.MOV\"{print \$7}' '${fixed}/output/4-output/4-verification.tsv' | grep -qx 1 && awk -F'\t' '\$2==\"outside_data/turned_set\"{print \$7}' '${fixed}/output/4-output/4-verification.tsv' | grep -qx 0"
check "a run with none says nothing of it" bash -c "! grep -q 'For you to know' '${base}/run.log'"

echo "== 5. Refusals"
fill_in 03 "${turns}; row.update( { 'Include': 'Yes' } )"
manifest_3="$( add_input "${manifest_base}-updated_03.tsv" )"
run_step_03 manifest_updated_03 "${manifest_3}"
new_step_04_run two_tracks "${manifest_3}" 'Yes, they are right.'
bash "${step_04}/step_04-prepare_datasets___new-two_tracks/RUN-workflow.sh" > "${base}/two_tracks.log" 2>&1
check "a file that cannot be prepared without loss is found beforehand: listed, and the run gets no identity" bash -c "grep -q 'two_streams.mp4: it has 2 video tracks' '${base}/two_tracks.log' && grep -q 'nothing was run' '${base}/two_tracks.log' && [ ! -f '${step_04}/step_04-prepare_datasets___new-two_tracks/run_identity.tsv' ]"
check "the driver refuses to run the template in code/" bash -c "bash '${step_04_code}/RUN-workflow.sh' 2>&1 | grep -q 'not a run folder in analysis'"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
if [ "${keep_scratch}" = 1 ]; then
    echo "Scratch folder kept: ${base}"
else
    chmod -R u+w "${base}" 2> /dev/null; rm -rf "${base}"
fi
[ "${failed}" = 0 ]
