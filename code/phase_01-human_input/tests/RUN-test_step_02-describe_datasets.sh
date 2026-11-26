#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: tests of CABBAGE phase 1 step 2 (describe datasets) in a scratch project: the real import and step 1 of made-up test data, a selection as a human makes it, its import, and step 2 through RUN-workflow.sh, with explicit checks (ASSERT lines) of every script's output and the failure cases
# Human: Eric Edsinger
# The checks of the video, image and companion facts and of the template are those of step 1, make the manifest template (2026-11-21 to 2026-11-24).
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_01-human_input/tests/RUN-test_step_02-describe_datasets.sh          exit 0 only if every check passes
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

base="$( mktemp -d /tmp/cabbage_step_02_tests-XXXXXX )"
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
cp -r "${repository_folder}/code/phase_01-human_input/step_01-select_datasets" "${repository_folder}/code/phase_01-human_input/step_02-describe_datasets" "${project}/code/phase_01-human_input/"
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
step="${project}/analysis/phase_01-human_input/step_02-describe_datasets"
step_code="${project}/code/phase_01-human_input/step_02-describe_datasets"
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
check "step 1 made the selection list" test -s "${selection_list}"

echo "== 1. Script 001: the selection check, on drafts"
python3 "${tests_folder}/check_step_02_selection_check.py" "${project}" "${selection_list}" "${base}" "${step_code}/001-python-check_selection.py" > "${base}/selection_check.log" 2>&1
selection_exit=$?
grep "ASSERT" "${base}/selection_check.log"
passed=$(( passed + $( grep -c "ASSERT ok" "${base}/selection_check.log" ) )); failed=$(( failed + $( grep -c "ASSERT FAILED" "${base}/selection_check.log" ) ))
[ "${selection_exit}" = 0 ] || [ "$( grep -c "ASSERT FAILED" "${base}/selection_check.log" )" != 0 ] || { failed=$(( failed + 1 )); tail -n 5 "${base}/selection_check.log"; }

echo "== 2. The facts, script by script, on every image and video (unreadable ones included)"
output="${base}/facts"
everything="row['Kind'] in ('Image_Set','Video','Image') and '/copies/' not in row['Added_Path']"
select_datasets "${base}/everything.tsv" "${everything}"
check "every image and video selected (no exact copies among them)" python3 "${step_code}/001-python-check_selection.py" --input_project_root "${project}" --input_selection "${base}/everything.tsv" \
    --output_selection "${output}/1-output/1-selection_checked.tsv" --output_findings "${output}/1-output/1-findings.tsv" --output_check_table "${output}/1-output/1-input_check.tsv"
rows="${output}/2-output/2-rows_of_the_selection.tsv"
all_rows="${output}/2-output/2-rows_of_everything_imported.tsv"
check "script 002 runs" python3 "${step_code}/002-python-filter_and_expand_rows_from_map.py" --input_project_root "${project}" --input_selection "${output}/1-output/1-selection_checked.tsv" --output_all_rows "${all_rows}" --output_rows "${rows}"
check "the rows are the selection's, in its order" bash -c "[ \"\$( tail -n +2 '${rows}' | cut -f2 )\" = \"\$( tail -n +2 '${output}/1-output/1-selection_checked.tsv' | cut -f3 )\" ]"
check "everything imported is kept beside them, for the companion files" bash -c "[ \$( wc -l < '${all_rows}' ) -gt \$( wc -l < '${rows}' ) ] && grep -q config.plist '${all_rows}' && ! grep -q config.plist '${rows}'"
check "script 003 runs" python3 "${step_code}/003-python-read_video_facts.py" --input_project_root "${project}" --input_rows "${rows}" --input_cores 4 --output_table "${output}/3-output/3-video_facts.tsv"
check "script 004 runs" python3 "${step_code}/004-python-read_image_facts.py" --input_project_root "${project}" --input_rows "${rows}" --input_cores 4 --output_table "${output}/4-output/4-image_facts.tsv" --output_set_folder "${output}/4-output/4-image_set_images" --output_live_photo_pairs "${output}/4-output/4-live_photo_pairs.tsv"
check "script 005 runs" python3 "${step_code}/005-python-read_companion_files.py" --input_project_root "${project}" --input_rows "${rows}" --input_all_rows "${all_rows}" --input_image_set_folder "${output}/4-output/4-image_set_images" --output_table "${output}/5-output/5-companion_facts.tsv" --output_set_folder "${output}/5-output/5-image_set_capture_times"
template="${output}/6-output/6-cabbage-phase_01-human_manifest_template-selection_test.tsv"
check "script 006 runs" python3 "${step_code}/006-python-write_manifest_template.py" --input_check_table "${output}/1-output/1-input_check.tsv" --input_rows "${rows}" --input_video_facts "${output}/3-output/3-video_facts.tsv" --input_image_facts "${output}/4-output/4-image_facts.tsv" --input_companion_facts "${output}/5-output/5-companion_facts.tsv" --input_live_photo_pairs "${output}/4-output/4-live_photo_pairs.tsv" --output_template "${template}" --output_report "${output}/6-output/6-template_report.md"
set_identifier="$( column_value "${rows}" Identifier Added_Path added/outside_data/timelapse_A )"

echo "== 3. Script 003: video facts"
videos="${output}/3-output/3-video_facts.tsv"
phone="$( column_value "${rows}" Identifier Added_File_Name phone_clip.MOV )"
exported="$( column_value "${rows}" Identifier Added_File_Name exported_timelapse.MOV )"
portrait="$( column_value "${rows}" Identifier Added_File_Name portrait_clip.MOV )"
check "a phone video's recording start comes from Apple's creationdate" equals "$( column_value "${videos}" Recording_Start_UTC Identifier "${phone}" )" "2025-05-18 00:44:42 UTC"
check "an exported video has no recording start" is_empty "$( column_value "${videos}" Recording_Start_UTC Identifier "${exported}" )"
check "an exported video's creation time is kept apart" equals "$( column_value "${videos}" File_Created_UTC Identifier "${exported}" )" "2025-08-21 17:09:27 UTC"
check "frames counted from the header" equals "$( column_value "${videos}" Number_Of_Video_Frames Identifier "${phone}" )" 20
check "a rotation tag is given clockwise (ffmpeg's 90 counterclockwise is 270)" equals "$( column_value "${videos}" Rotation_Tag_In_Degrees_Clockwise Identifier "${portrait}" )" 270
check "a video without a rotation tag has none" is_empty "$( column_value "${videos}" Rotation_Tag_In_Degrees_Clockwise Identifier "${phone}" )"
check "the number of video streams is recorded" equals "$( column_value "${videos}" Number_Of_Video_Streams Identifier "${phone}" )" 1
check "a portrait phone video (-90 in ffprobe) is 90 clockwise" equals "$( column_value "${videos}" Rotation_Tag_In_Degrees_Clockwise Identifier "$( column_value "${rows}" Identifier Added_File_Name phone_portrait.MOV )" )" 90
check "a video with two video streams says so" equals "$( column_value "${videos}" Number_Of_Video_Streams Identifier "$( column_value "${rows}" Identifier Added_File_Name two_streams.mp4 )" )" 2
check "a video with both Apple's creationdate and creation_time keeps them apart" equals "$( column_value "${videos}" File_Created_UTC Identifier "${phone}" )" "2025-05-18 01:00:00 UTC"
broken_video="$( column_value "${rows}" Identifier Added_File_Name broken_clip.MOV )"
check "an unreadable video is recorded with its problem" contains "$( column_value "${videos}" Read_Problem Identifier "${broken_video}" )" "ffprobe:"
check "the problem names the file relative to the project, not by its full path" bash -c "! grep -q '${base}' '${videos}' && ! grep -q '[.][.]/' '${videos}'"

echo "== 4. Script 004: image facts and Live Photo pairs"
images="${output}/4-output/4-image_facts.tsv"
check "an image set with one turned image is flagged" contains "$( column_value "${images}" Image_Set_Consistency Identifier "${set_identifier}" )" "Varies"
check "the interval from EXIF times (median 7 seconds)" equals "$( column_value "${images}" Interval_From_Image_Times_Median_In_Seconds Identifier "${set_identifier}" )" "7.000"
check "one possible gap (a 30-second interval)" equals "$( column_value "${images}" Number_Of_Possible_Gaps Identifier "${set_identifier}" )" 1
check "a multi-picture JPEG is named by its pictures" equals "$( column_value "${images}" Format_Or_Codec Identifier "$( column_value "${rows}" Identifier Added_File_Name multi_picture.jpg )" )" "JPEG with 2 pictures (multi-picture)"
check "an iPhone-like JPEG is named by its HDR gain map" equals "$( column_value "${images}" Format_Or_Codec Identifier "$( column_value "${rows}" Identifier Added_File_Name hdr_photo.jpg )" )" "JPEG with an HDR gain map"
check "a set's time precision is given (fractions and time zones)" equals "$( column_value "${images}" Image_Time_Precision Identifier "${set_identifier}" )" "Fraction of a second: 6 of 6; time zone: 6 of 6"
bracket_set="$( column_value "${rows}" Identifier Added_File_Name "timelapse B (2.5K)/images" )"
check "a set named with spaces and brackets is read" equals "$( column_value "${images}" Number_Of_Images_With_Time Identifier "${bracket_set}" )" 4
check "whole-second times without a time zone are said to be so" equals "$( column_value "${images}" Image_Time_Precision Identifier "${bracket_set}" )" "Fraction of a second: 0 of 4; time zone: 0 of 4"
check "their interval is still worked out (7 seconds)" equals "$( column_value "${images}" Interval_From_Image_Times_Median_In_Seconds Identifier "${bracket_set}" )" "7.000"
unreadable_set="$( column_value "${rows}" Identifier Added_Path added/outside_data/unreadable_set )"
check "a set none of whose images can be read says so, not varies" bash -c "[ '$( column_value "${images}" Image_Set_Consistency Identifier "${unreadable_set}" )' = 'Not known: none of its images could be read' ] && [ -z '$( column_value "${images}" Width_In_Pixels Identifier "${unreadable_set}" )' ]"
mixed_zone_set="$( column_value "${rows}" Identifier Added_Path added/outside_data/mixed_zone_set )"
check "the mixed set is found" not_empty "${mixed_zone_set}"
check "a set mixing times with and without a time zone gets no interval" bash -c "[ -z '$( column_value "${images}" Interval_From_Image_Times_Median_In_Seconds Identifier "${mixed_zone_set}" )' ] && grep -q 'cannot be compared' '${images}'"
check "image problems name files relative to the project, not by their full path" bash -c "! grep -rq '${base}' '${images}' '${output}/4-output/4-image_set_images' && ! grep -rq '[.][.]/' '${images}'"
check "a HEIC image is read" equals "$( column_value "${images}" Format_Or_Codec Identifier "$( column_value "${rows}" Identifier Added_File_Name photo.heic )" )" "HEIF"
check "an unreadable image is recorded, not fatal" not_empty "$( column_value "${images}" Read_Problem Identifier "$( column_value "${rows}" Identifier Added_File_Name broken.jpg )" )"
check "a per-image table for each set" test -s "${output}/4-output/4-image_set_images/4-${set_identifier}-images.tsv"
check "the Live Photo pairs table exists" test -f "${output}/4-output/4-live_photo_pairs.tsv"
turned_heic="$( column_value "${rows}" Identifier Added_File_Name turned.heic )"
check "a turned HEIC is given as stored: 32 x 24, tag 6 (pillow-heif turns it and resets the tag)" bash -c "[ '$( column_value "${images}" Width_In_Pixels Identifier "${turned_heic}" )' = 32 ] && [ '$( column_value "${images}" Height_In_Pixels Identifier "${turned_heic}" )' = 24 ] && [ '$( column_value "${images}" Orientation_Tag Identifier "${turned_heic}" )' = 6 ]"
check "whether a file holds its location: a video that does, one that does not, a set with some images that do, and one with none" bash -c "[ '$( column_value "${videos}" Holds_Location Identifier "$( column_value "${rows}" Identifier Added_File_Name located_clip.MOV )" )' = Yes ] && [ '$( column_value "${videos}" Holds_Location Identifier "${exported}" )' = No ] && [ '$( column_value "${images}" Holds_Location Identifier "$( column_value "${rows}" Identifier Added_File_Name outside_data/timelapse_A )" )' = 'Yes (2 of 6 images)' ] && [ '$( column_value "${images}" Holds_Location Identifier "$( column_value "${rows}" Identifier Added_File_Name outside_data/reversed_set )" )' = No ]"
check "an EXIF time zone written -0700 is read (UTC to the millisecond)" equals "$( column_value "${images}" Recording_Start_UTC Identifier "$( column_value "${rows}" Identifier Added_File_Name zone_compact.jpg )" )" "2025-08-21 18:00:00.250 UTC"
zone_blank="$( column_value "${rows}" Identifier Added_File_Name zone_blank.jpg )"
check "a blank EXIF time zone keeps the time, without UTC" bash -c "[ -n '$( column_value "${images}" Recording_Start_As_Recorded Identifier "${zone_blank}" )' ] && [ -z '$( column_value "${images}" Recording_Start_UTC Identifier "${zone_blank}" )' ]"
one_without_time="$( column_value "${rows}" Identifier Added_Path added/outside_data/one_without_time_set )"
check "a set with one image without a time says so in its precision" contains "$( column_value "${images}" Image_Time_Precision Identifier "${one_without_time}" )" "1 of 3 images have no time"
reversed_set="$( column_value "${rows}" Identifier Added_Path added/outside_data/reversed_set )"
check "a set whose times run backwards is not in order" equals "$( column_value "${images}" Image_Times_In_Order Identifier "${reversed_set}" )" No

echo "== 5. Script 005: companion files (the Skyflow-like exports)"
companions="${output}/5-output/5-companion_facts.tsv"
sky="$( column_value "${rows}" Identifier Added_File_Name skyflow_export/images )"
check "the interval setting is read from config.plist" equals "$( column_value "${companions}" Capture_Interval_Setting_In_Seconds Identifier "${sky}" )" "3.0"
check "the capture times give the interval" equals "$( column_value "${companions}" Interval_From_Capture_Times_Median_In_Seconds Identifier "${sky}" )" "3.000"
check "a new recording segment is found at image 4" contains "$( column_value "${companions}" Recording_Segments Identifier "${sky}" )" "from image 4"
check "capture times agree with the EXIF times" contains "$( column_value "${companions}" Agreement_With_Image_Times Identifier "${sky}" )" "largest difference"
check "the previews get the same companion files" not_empty "$( column_value "${companions}" Companion_Source Identifier "$( column_value "${rows}" Identifier Added_File_Name skyflow_export/previews )" )"
check "a set without companion files is left out" is_empty "$( column_value "${companions}" Identifier Identifier "${set_identifier}" )"
sky_one="$( column_value "${rows}" Identifier Added_File_Name skyflow_one_image/images )"
check "a set of one image has its capture time but no interval (empty, not 0)" bash -c "[ '$( column_value "${companions}" Number_Of_Capture_Times Identifier "${sky_one}" )' = 1 ] && [ -z '$( column_value "${companions}" Interval_From_Capture_Times_Median_In_Seconds Identifier "${sky_one}" )' ] && [ -z '$( column_value "${companions}" Number_Of_Possible_Gaps Identifier "${sky_one}" )' ]"
check "image times without a time zone are not compared with the capture times" contains "$( column_value "${companions}" Agreement_With_Image_Times Identifier "${sky_one}" )" "not compared"
sky_wrong="$( column_value "${rows}" Identifier Added_File_Name skyflow_wrong_count/images )"
check "a frames.dat that does not match the set's images is a problem, and its setting is kept" bash -c "[ '$( column_value "${companions}" Capture_Interval_Setting_In_Seconds Identifier "${sky_wrong}" )' = 3.0 ] && grep -q '2 records but the set has 3 images' '${companions}'"
check "a frames.dat with another record size is a problem" contains "$( column_value "${companions}" Companion_Problem Identifier "$( column_value "${rows}" Identifier Added_File_Name skyflow_bad_layout/images )" )" "expected layout"
check "an unreadable config.plist is a problem, not fatal" not_empty "$( column_value "${companions}" Companion_Problem Identifier "$( column_value "${rows}" Identifier Added_File_Name skyflow_bad_plist/images )" )"

echo "== 6. Live Photo pairing, with a stand-in for exiftool"
python3 "${tests_folder}/check_live_photo_pairing.py" "${step_code}/004-python-read_image_facts.py" > "${base}/pairing.log" 2>&1
check "one still and one movie with the same identifier are paired; ambiguous ones are not" grep -q "pairing ok" "${base}/pairing.log"
check "the script stops when exiftool fails or leaves out a file" grep -q "failure ok" "${base}/pairing.log"

echo "== 7. Script 006: the template"
check "69 columns" bash -c "head -1 '${template}' | awk -F'\t' '{exit !(NF==69)}'"
check "the map's bookkeeping columns are left out" bash -c "! head -1 '${template}' | grep -q 'Modification_Time_In_Seconds\|Retired_Reason\|Imported_File_Name\|Status_Changed_At\|Imported_At'"
check "the columns CABBAGE needs are there" bash -c "for name in Kind Identifier Checksum Imported_Path Size_In_Bytes Number_Of_Images_In_Set; do head -1 '${template}' | tr '\t' '\n' | grep -q \"^\$name (\" || exit 1; done"
check "no header holds a double quote (a spreadsheet would add quotes)" bash -c "! head -1 '${template}' | grep -q '\"'"
check "the first columns are Added_File_Name, Added_Path, then Include" bash -c "head -1 '${template}' | cut -f1-3 | grep -q '^Added_File_Name (.*'\$'\t''Added_Path (.*'\$'\t''Human Input Required: Include ('"
check "Include is Yes on every row" bash -c "[ \$( awk -F'\t' 'NR>1 && \$3!=\"Yes\"' '${template}' | wc -l ) = 0 ]"
check "the human's columns come after the path, headed Human Input Required: (12) or Human Input Optional: (21), then the map and the facts" python3 -c "
import sys
headers = open('${template}').readline().rstrip('\\n').split('\\t')
human = [ position for position, header in enumerate( headers ) if header.startswith( ( 'Human Input Required: ', 'Human Input Optional: ' ) ) ]
optional = [ header for header in headers if header.startswith( 'Human Input Optional: ' ) ]
sys.exit( 0 if human == list( range( 2, 2 + len( human ) ) ) and len( human ) == 33 and len( optional ) == 21 and headers[ 2 + len( human ) ].startswith( 'Kind (' )
          and headers[ 2 ].startswith( 'Human Input Required: Include (' ) and not any( 'optional' in header for header in optional ) and not any( 'TO FILL IN' in header for header in headers ) else 1 )"
check "a set with companion files gets its interval from the capture times" contains "$( column_value "${template}" Interval_Evidence Identifier "${sky}" )" "capture times in the companion files"
check "a set without them gets its interval from the EXIF times" contains "$( column_value "${template}" Interval_Evidence Identifier "${set_identifier}" )" "EXIF times"
check "a video's interval is left empty" is_empty "$( column_value "${template}" Interval_Between_Images_In_Seconds Identifier "${phone}" )"
check "the report flags the gap and the turned image" bash -c "grep -q 'possible gaps' '${output}/6-output/6-template_report.md' && grep -q 'images differ' '${output}/6-output/6-template_report.md'"
check "the gaps come from the capture times where there are any (1 gap)" equals "$( column_value "${template}" Number_Of_Possible_Gaps Identifier "${sky}" )" 1
check "otherwise from the EXIF times, whole seconds included (0 gaps)" equals "$( column_value "${template}" Number_Of_Possible_Gaps Identifier "${bracket_set}" )" 0
check "whole-second EXIF times give no interval, and the report says why, naming the set by identifier and name" bash -c "[ -z '$( column_value "${template}" Interval_Between_Images_In_Seconds Identifier "${bracket_set}" )' ] && grep -qF '${bracket_set} (timelapse B (2.5K)/images): median 7.000 seconds from EXIF times, not filled in (Fraction of a second: 0 of 4' '${output}/6-output/6-template_report.md'"
check "without usable times, the app's setting is used, named as nominal" bash -c "[ '$( column_value "${template}" Interval_Between_Images_In_Seconds Identifier "${sky_wrong}" )' = 3.0 ] && grep -q 'interval setting (a nominal value' '${template}'"
check "a one-image set gets no interval at all" bash -c "[ -n '${sky_one}' ] && [ -z '$( column_value "${template}" Interval_Between_Images_In_Seconds Identifier "${sky_one}" )' ] && [ -z '$( column_value "${template}" Interval_Evidence Identifier "${sky_one}" )' ]"
check "a set whose times are not in order gets no EXIF interval" is_empty "$( column_value "${template}" Interval_Between_Images_In_Seconds Identifier "${reversed_set}" )"
report="${output}/6-output/6-template_report.md"
check "the report lists sets with no interval worked out (a single image; mixed time zones)" bash -c "grep -A20 'no interval worked out' '${report}' | grep -q '${sky_one} .*a single image' && grep -A20 'no interval worked out' '${report}' | grep -q '${mixed_zone_set}'"
check "the report lists image sets with an orientation tag" bash -c "grep -A10 'with an orientation tag' '${report}' | grep -q 'turned_set): tag 6'"
check "the report lists sets whose times are not in image order" bash -c "grep -A5 'not in image order' '${report}' | grep -q '${reversed_set}'"
check "the template shows each set's time precision" equals "$( column_value "${template}" Image_Time_Precision Identifier "${bracket_set}" )" "Fraction of a second: 0 of 4; time zone: 0 of 4"
# A Live Photo pair cannot be made (case 9), so 006 is run again on this run's tables with a pairs table written here
still="$( column_value "${rows}" Identifier Added_File_Name photo.heic )"
printf 'Still_Identifier\tMovie_Identifier\tContent_Identifier\n%s\t%s\tTEST\n' "${still}" "${phone}" > "${base}/pairs.tsv"
python3 "${step_code}/006-python-write_manifest_template.py" --input_check_table "${output}/1-output/1-input_check.tsv" --input_rows "${rows}" \
    --input_video_facts "${videos}" --input_image_facts "${images}" --input_companion_facts "${companions}" --input_live_photo_pairs "${base}/pairs.tsv" \
    --output_template "${base}/paired_template.tsv" --output_report "${base}/paired_report.md" > /dev/null 2>&1
check "a Live Photo still and its movie name each other in the template" bash -c "[ '$( column_value "${base}/paired_template.tsv" Live_Photo_Pair Identifier "${still}" 2> /dev/null )' = '${phone}' ] && [ '$( column_value "${base}/paired_template.tsv" Live_Photo_Pair Identifier "${phone}" 2> /dev/null )' = '${still}' ]"


echo "== 8. A full run, on an imported selection"
readable="${everything} and not any( name in row['Added_Path'] for name in ( 'broken', 'unreadable' ) )"
added="${project}/human/input/added/cabbage_inputs/phase_01"
add_selection() {   # $1 = the number of the version, $2 = condition: as the AI does once a version is ready
    local name; name="$( basename "${selection_list}" | sed "s/-updated_00/-updated_$1/" )"
    select_datasets "${preparation}/${name}" "$2"
    chmod u+w "${added}"; cp "${preparation}/${name}" "${added}/${name}"
    import_in "${project}"
    python3 -c "print( next( line.split( '\t' )[ 0 ] for line in open( '${project}/human/input/imported/human_input_identifiers.tsv' ) if line.split( '\t' )[ 2 ] == '${name}' ) )"
}
selection="$( add_selection 01 "${readable}" )"
check "the selection is imported, with a cabbage_input identifier" contains "${selection}" cabbage_input_
new_run step_02-describe_datasets test_data
waiting="${step}/step_02-describe_datasets___new-test_data"
bash "${waiting}/RUN-workflow.sh" > "${base}/no_identifier.log" 2>&1
check "a run refuses to start without the selection's identifier, and gets no identity" bash -c "grep -q 'is not an imported identifier' '${base}/no_identifier.log' && [ ! -f '${waiting}/run_identity.tsv' ]"
video_identifier="$( column_value "${rows}" Identifier Added_File_Name portrait_clip.MOV )"
sed -i "s/identifier_of_the_imported_selection_here/${video_identifier}/" "${waiting}/START_HERE-human_config.yaml"
bash "${waiting}/RUN-workflow.sh" > "${base}/wrong_identifier.log" 2>&1
check "and refuses an identifier that is not a selection" bash -c "grep -q 'is not a selection of datasets' '${base}/wrong_identifier.log' && [ ! -f '${waiting}/run_identity.tsv' ]"
sed -i "s/${video_identifier}/${selection}/" "${waiting}/START_HERE-human_config.yaml"
bash "${waiting}/RUN-workflow.sh" > "${base}/run.log" 2>&1
run_exit=$?
run_folder="${step}/step_02-describe_datasets___data_01-code_01-settings_01-test_data"
output="${run_folder}/output"
check "the run succeeds, and is named by its identity" bash -c "[ ${run_exit} = 0 ] && [ -s '${output}/10-output/10-run_log.md' ]"
check "its data is the selection" grep -q "input datasets: ${selection}$" "${run_folder}/run_identity.tsv"
template="${output}/6-output/6-cabbage-phase_01-human_manifest_template-selection_${selection}.tsv"
check "the template is named by the selection's identifier" test -s "${template}"
number="$( tail -n +2 "${output}/1-output/1-selection_checked.tsv" | wc -l )"
check "one row per selected dataset" equals "$( tail -n +2 "${template}" | wc -l )" "${number}"
check "its facts are the same as script by script" equals "$( column_value "${template}" Interval_Evidence Identifier "${sky}" )" "$( column_value "${base}/facts/6-output/6-cabbage-phase_01-human_manifest_template-selection_test.tsv" Interval_Evidence Identifier "${sky}" )"
check "one contact sheet per dataset, and the overview" bash -c "[ \$( ls '${output}/7-output/7-contact_sheets' | wc -l ) = ${number} ] && [ -s '${output}/7-output/7-overview.jpg' ]"
check "the sheets show the datasets as a viewer does (no turn yet)" bash -c "[ -z \"\$( tail -n +2 '${output}/7-output/7-contact_sheets.tsv' | cut -f7 | tr -d '\n' )\" ]"

echo "== 9. Scripts 008 and 009: the light, the message, the working copy and the sheets"
message="${output}/9-output/9-for_the_human.md"
template_base="$( basename "${template}" | sed 's/^6-//; s/\.tsv$//' )"
working="${preparation}/${template_base}-updated_00.tsv"
sheets="${preparation}/${template_base}-contact_sheets"
check "the working copy -updated_00 is in input_preparation" cmp -s "${working}" "${template}"
check "the contact sheets and the overview are beside it" bash -c "[ \$( ls '${sheets}' | wc -l ) = $(( number + 2 )) ] && cmp -s '${sheets}/0-overview.jpg' '${output}/7-output/7-overview.jpg'"
check "the run's last output is the message, after the evaluation points" bash -c "tail -n 40 '${base}/run.log' | grep -q 'What you do' && [ \$( grep -n '^## Evaluation points' '${base}/run.log' | head -1 | cut -d: -f1 ) -lt \$( grep -n 'What you do' '${base}/run.log' | tail -1 | cut -d: -f1 ) ]"
check "the message names the sheets, the manifest and the next version" bash -c "grep -q -- '-contact_sheets/  (copied there by this run)' '${message}' && grep -q -- '-updated_00.tsv  (step 2' '${message}' && grep -q -- '-updated_01.tsv' '${message}'"
check "the light of every image is measured: one row per image of every selected dataset, with its brightness and contrast" python3 - "${output}" "${template}" <<'PYTHON'
import sys
output, template = sys.argv[ 1 : ]
lines = [ line.rstrip( '\n' ).split( '\t' ) for line in open( output + '/8-output/8-brightness_of_every_image.tsv' ) ][ 1 : ]
assert lines and all( len( line ) == 4 for line in lines )
assert all( 0 <= float( line[ 2 ] ) <= 255 for line in lines if not line[ 2 ].startswith( 'status_' ) )
summary = [ line.rstrip( '\n' ).split( '\t' ) for line in open( output + '/8-output/8-light_summary.tsv' ) ][ 1 : ]
rows = [ line for line in open( template ) ][ 1 : ]
assert len( summary ) == len( rows ), ( len( summary ), len( rows ) )
assert sum( int( line[ 2 ] ) for line in summary ) == len( lines )
PYTHON
check "a measured brightness is the full image's average gray value, to within 1.5, for images and video frames of uneven light" python3 - "${run_folder}" "${base}" <<'PYTHON'
import importlib.util, os, random, subprocess, sys
from PIL import Image, ImageDraw, ImageStat
run_folder, base = sys.argv[ 1 : ]
specification = importlib.util.spec_from_file_location( 'light', os.path.join( run_folder, '008-python-measure_light.py' ) )
light = importlib.util.module_from_spec( specification ); specification.loader.exec_module( light )
chance, folder, frames = random.Random( 1 ), os.path.join( base, 'light_check' ), []
os.makedirs( folder, exist_ok = True )
for number in range( 6 ):        # dark to bright, with bright and dark spots, as a scene at dusk
    image = Image.new( 'RGB', ( 1280, 720 ), ( 8 + 40 * number, ) * 3 )
    drawing = ImageDraw.Draw( image )
    for _ in range( 30 ):
        x, y = chance.randrange( 1200 ), chance.randrange( 640 )
        drawing.ellipse( [ x, y, x + 80, y + 80 ], fill = ( chance.randrange( 256 ), ) * 3 )
    path = os.path.join( folder, 'image_%d.png' % number )
    image.save( path )
    whole = ImageStat.Stat( image.convert( 'L' ) ).mean[ 0 ]
    jpeg = path[ : -4 ] + '.jpg'; image.save( jpeg, quality = 95 )
    assert abs( light.measure_image( path )[ 0 ] - whole ) < 1.5, ( path, light.measure_image( path ), whole )
    assert abs( light.measure_image( jpeg )[ 0 ] - whole ) < 1.5, ( jpeg, light.measure_image( jpeg ), whole )
    frames.append( whole )
subprocess.run( [ 'ffmpeg', '-v', 'error', '-framerate', '1', '-i', os.path.join( folder, 'image_%d.png' ), '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', os.path.join( folder, 'clip.mp4' ) ], check = True )
measured = light.measure_video( os.path.join( folder, 'clip.mp4' ), 2 )
assert len( measured ) == 6 and all( abs( value[ 0 ] - whole ) < 1.5 for value, whole in zip( measured, frames ) ), ( measured, frames )
PYTHON
check "sheets by brightness: one overview and one per dataset, copied for the human in light/" bash -c "[ -s '${output}/8-output/8-light_sheets/0-overview_by_light.jpg' ] && [ \$( ls '${output}/8-output/8-light_sheets' | wc -l ) -ge 3 ] && [ -s '${sheets}/light/0-overview_by_light.jpg' ]"
check "the manifest has darkest_usable_brightness, and the message says how to choose it" bash -c "head -n 1 '${template}' | grep -q 'Human Input Optional: darkest_usable_brightness (same for every row' && grep -q 'darkest_usable_brightness' '${message}'"
check "the message does not list the selections as other tables" bash -c "! grep -q 'Also in the folder' '${message}'"
check "the message names no home folder and no full path of the scratch project" bash -c "! grep -q '/home/' '${message}' && ! grep -q '${base}' '${message}' '${output}/6-output/6-template_report.md'"
again() {   # run 009 again on this run; $1 = message file
    python3 "${run_folder}/009-python-write_for_the_human.py" --input_project_root "${project}" --input_rows "${output}/2-output/2-rows_of_the_selection.tsv" --input_template "${template}" \
        --input_report "${output}/6-output/6-template_report.md" --input_contact_sheets "${output}/7-output/7-contact_sheets" --input_overview "${output}/7-output/7-overview.jpg" \
        --input_light_sheets "${output}/8-output/8-light_sheets" --input_light_summary "${output}/8-output/8-light_summary.tsv" \
        --input_run_identity data_01-code_01-settings_01 --output_message "$1" > /dev/null
}
revision="${preparation}/${template_base}-updated_01.tsv"
cp "${working}" "${revision}"; echo "edited by the human" >> "${revision}"
echo "a note by the human" > "${sheets}/note.txt"
bash "${run_folder}/RUN-workflow.sh" > "${base}/finished_again.log" 2>&1
check "running a finished run again reruns nothing, and gives the human's version as the latest" bash -c "grep -q 'this run finished on' '${base}/finished_again.log' && ! grep -q 'rule ' '${base}/finished_again.log' && grep -q -- '-updated_01.tsv  (your latest revision)' '${base}/finished_again.log' && grep -q -- '-updated_02.tsv' '${base}/finished_again.log'"
check "the sheets folder is left as it is" test -s "${sheets}/note.txt"
echo "from an earlier run" >> "${working}"
again "${base}/message_rerun.md"
check "a different earlier -updated_00 is never overwritten; this run's copies get the run's identity in their names" bash -c "tail -1 '${working}' | grep -q 'from an earlier run' && cmp -s '${preparation}/${template_base}-data_01-code_01-settings_01-updated_00.tsv' '${template}' && [ -d '${preparation}/${template_base}-data_01-code_01-settings_01-contact_sheets' ] && grep -q 'already held a different table' '${base}/message_rerun.md'"

echo "== 10. Script 010: the run log"
log="${output}/10-output/10-run_log.md"
check "the run log gives the identity, software, input, output and the message" bash -c "for part in 'Identity, data' 'ffmpeg:' 'exiftool:' 'Selection_Identifier: ${selection}' 'Manifest template' 'Contact sheets: .*(${number})' 'What the human does next'; do grep -q \"\$part\" '${log}' || exit 1; done"
check "it records the working copy, step 2's own" grep -q "Working copy for the human .*-updated_00.tsv" "${log}"
check "it has six evaluation points, as its last section" bash -c "[ \"\$( grep '^## ' '${log}' | tail -n 1 )\" = '## Evaluation points (for the human)' ] && sed -n '/^## Evaluation points/,\$p' '${log}' | grep -q '^6[.] '"
check "it names the protocol version and the environment is written" bash -c "grep -q '^- Protocol followed: version [0-9]' '${log}' && [ \$( grep -cv '^#' '${output}/10-output/10-environment.txt' ) -gt 10 ]"

echo "== 11. Other selections, and failures"
selection_2="$( add_selection 02 "'timelapse_A' in row['Added_Path'] and row['Kind'] == 'Image_Set' or 'broken_clip' in row['Added_Path']" )"
new_run step_02-describe_datasets with_a_broken_video
broken="${step}/step_02-describe_datasets___new-with_a_broken_video"
sed -i "s/identifier_of_the_imported_selection_here/${selection_2}/" "${broken}/START_HERE-human_config.yaml"
bash "${broken}/RUN-workflow.sh" > "${base}/broken.log" 2>&1
broken_exit=$?
check "another version of the selection is new data (data_02)" test -d "${step}/step_02-describe_datasets___data_02-code_01-settings_01-with_a_broken_video"
check "a dataset that cannot be read stops the run, by name, before any message to the human" bash -c "[ ${broken_exit} != 0 ] && grep -q 'broken_clip.MOV .*the video cannot be read' '${base}/broken.log' && [ ! -e '${step}/step_02-describe_datasets___data_02-code_01-settings_01-with_a_broken_video/output/8-output' ]"
selection_3="$( add_selection 03 "'phone_clip' in row['Added_Path']" )"
new_run step_02-describe_datasets with_copies
copies="${step}/step_02-describe_datasets___new-with_copies"
sed -i "s/identifier_of_the_imported_selection_here/${selection_3}/" "${copies}/START_HERE-human_config.yaml"
bash "${copies}/RUN-workflow.sh" > "${base}/copies.log" 2>&1
check "a selection with exact copies stops the run at its first script, naming them by their paths" bash -c "grep -q 'exact copies (the same contents); keep one: .*copies/phone_clip.MOV' '${base}/copies.log' && [ ! -d '${step}/step_02-describe_datasets___data_03-code_01-settings_01-with_copies/output/2-output' ]"
echo "added after the import" > "${base}/new.txt"
chmod u+w "${data}/documents"; cp "${base}/new.txt" "${data}/documents/new.txt"
new_run step_02-describe_datasets not_imported
sed -i "s/identifier_of_the_imported_selection_here/${selection}/; s/^cores: 8$/cores: 4/" "${step}/step_02-describe_datasets___new-not_imported/START_HERE-human_config.yaml"
bash "${step}/step_02-describe_datasets___new-not_imported/RUN-workflow.sh" > "${base}/not_imported.log" 2>&1
check "a run stops when the import is not up to date, and gets no identity" bash -c "grep -q 'not imported or not up to date' '${base}/not_imported.log' && [ ! -f '${step}/step_02-describe_datasets___new-not_imported/run_identity.tsv' ]"
check "the driver refuses to run the template in code/" bash -c "bash '${step_code}/RUN-workflow.sh' 2>&1 | grep -q 'not a run folder in analysis'"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
if [ "${keep_scratch}" = 1 ]; then
    echo "Scratch folder kept: ${base}"
else
    chmod -R u+w "${base}" 2> /dev/null; rm -rf "${base}"
fi
[ "${failed}" = 0 ]
