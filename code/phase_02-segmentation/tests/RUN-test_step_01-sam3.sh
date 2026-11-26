#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: light tests of CABBAGE phase 2 step 1 (SAM 3) in a scratch project, with stand-ins for the GPU machines and for SAM 3: whole runs, two machines, a machine that stops, and the refusals
# Human: Eric Edsinger
# 2026-11-26: the human's approvals (sending the images, the final test) are recorded for each run with RUN-record_human_approval.sh, from a made-up session under a scratch home folder (Eric, 2026-11-25).
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end; installs four small Python packages there from PyPI):
#     bash code/phase_02-segmentation/tests/RUN-test_step_01-sam3.sh          exit 0 only if every check passes; --keep keeps the scratch folder
# Needs the conda environment movement_primitives_ethogram. It cannot test SAM 3 itself: the first real run does that.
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
export PYTHONDONTWRITEBYTECODE=1
base="$( mktemp -d /tmp/cabbage_sam3_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}

# --- A scratch project with a made-up handoff of phase 1, and the stand-ins -----------------------------------------
project="${base}/project"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/code/phase_02-segmentation" "${project}/human/input/added/outside_data" "${project}/human/input/added/cabbage_inputs/phase_01" "${project}/protocols"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/code/phase_02-segmentation/step_01-sam3" "${project}/code/phase_02-segmentation/"
mkdir -p "${project}/protocols/current"; cp "${repository_folder}"/protocols/current/CABBAGE_Protocol-version_*.md "${project}/protocols/current/"
echo "a manifest" > "${project}/human/input/added/cabbage_inputs/phase_01/manifest.tsv"
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/import.log" 2>&1
manifest=cabbage_input_0000000001
python3 "${tests_folder}/make_test_handoff.py" "${project}" "${manifest}" "${repository_folder}"
python3 -m venv "${base}/python"
"${base}/python/bin/pip" install --quiet numpy pillow pycocotools imageio-ffmpeg > "${base}/pip.log" 2>&1
check "the stand-ins' Python has its packages" "${base}/python/bin/python" -c "import numpy, PIL, pycocotools, imageio_ffmpeg"
python3 "${tests_folder}/make_fake_gpu_machine.py" "${base}" "${base}/python/bin/python"
echo key > "${base}/key"
export HOME="${base}/home"   # the made-up session transcripts are looked for here (code/cabbage_RUN_tools/tests/make_fake_session.py)
mkdir -p "${HOME}"
test_session=11111111-aaaa-bbbb-cccc-000000000021
approvals=upload_to_rented_machines   # the approvals new_run records; changed for single checks
export PATH="${base}/commands:${PATH}" CABBAGE_SECONDS_BETWEEN_LOOKS=1
step="${project}/analysis/phase_02-segmentation/step_01-sam3"
new_run() {   # $1 = details, $2 = a Python statement on config
    bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_02-segmentation/step_01-sam3 > /dev/null
    bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_01-sam3___new-run_details_here" "$1" > /dev/null
    python3 - "${step}/step_01-sam3___new-$1/START_HERE-human_config.yaml" "${base}" "${manifest}" "$2" <<'PYTHON'
import sys, yaml
path, base, manifest, statement = sys.argv[ 1 : ]
config = yaml.safe_load( open( path ) )
config.update( { 'datasets': [ { 'dataset_identifier': manifest } ], 'experiment_identifier': 'test', 'private_key_file': base + '/key', 'remote_folder': base + '/pod', 'cores': 4,
                 'which_datasets': [ 'cabbage_outside_data_0000000001', 'cabbage_outside_data_0000000002' ] } )
exec( statement, { 'config': config } )
yaml.safe_dump( config, open( path, 'w' ) )
PYTHON
    for approval in ${approvals}; do
        question="May I record ${approval} for run $1?"
        python3 "${repository_folder}/code/cabbage_RUN_tools/tests/make_fake_session.py" "${HOME}" "${project}" "${test_session}" "${question}" "Yes."
        CLAUDECODE=1 CLAUDE_CODE_SESSION_ID="${test_session}" bash "${project}/code/cabbage_RUN_tools/RUN-record_human_approval.sh" "${step}/step_01-sam3___new-$1" "${approval}" "A. Person" "${question}" "Yes." > /dev/null
    done
}

echo "== 1. Refusals, before any identity"
refused() {   # $1 = what is checked, $2 = details, $3 = statement, $4 = text expected
    new_run "$2" "$3"
    bash "${step}/step_01-sam3___new-$2/RUN-workflow.sh" ${5-root@somewhere:1001} > "${base}/$2.log" 2>&1
    check "$1" bash -c "grep -q -- '$4' '${base}/$2.log' && [ ! -f '${step}/step_01-sam3___new-$2/run_identity.tsv' ]"
}
approvals=""
refused "upload not approved" not_approved "pass" "has not approved sending these unpublished images"
approvals=upload_to_rented_machines
refused "the approval as a setting, as before 2026-11-26" old_setting "config.update( { 'human_approved_upload': True } )" "human_approved_upload is no longer a setting"
refused "no GPU machine named" no_machine "pass" "no GPU machine is named" ""
refused "something that is not a GPU machine" wrong_machine "pass" "is not a GPU machine" "somewhere"
refused "an experiment not named" not_set "config.update( { 'experiment_identifier': 'SET_BEFORE_RUNNING' } )" "experiment_identifier is not set"
refused "a dataset that was not prepared" not_prepared "config.update( { 'which_datasets': [ 'cabbage_outside_data_0000000009' ] } )" "not prepared: cabbage_outside_data_0000000009"
approvals="upload_to_rented_machines final_test"
refused "a video that holds its location" located "config.update( { 'which_datasets': 'all' } )" "holds the location where it was recorded"
approvals=upload_to_rented_machines
refused "a test recording, chosen with all" test_by_all "config.update( { 'which_datasets': 'all' } )" "TEST recordings are chosen.*located.MOV"
refused "a test recording, chosen by its identifier" test_by_name "config.update( { 'which_datasets': [ 'cabbage_outside_data_0000000001', 'cabbage_outside_data_0000000003' ] } )" "TEST recordings are chosen.*located.MOV"
refused "a test recording, chosen by its split" test_by_split "config.update( { 'which_datasets': 'test' } )" "TEST recordings are chosen.*located.MOV"
refused "a split that no dataset has" no_validation "config.update( { 'which_datasets': 'validation' } )" "no prepared dataset has that data_split"
cp -r "${project}/analysis/phase_01-human_input/output_to_input" "${base}/handoff_kept"
python3 - "${project}" "${manifest}" <<'PYTHON'
import hashlib, os, sys
from PIL import Image
folder = os.path.join( sys.argv[ 1 ], 'analysis', 'phase_01-human_input', 'output_to_input', 'step_04-prepare_datasets', sys.argv[ 2 ] )
Image.new( 'I;16', ( 320, 240 ), 3000 ).save( os.path.join( folder, '3-' + sys.argv[ 2 ] + '-prepared_datasets', 'deep.tif' ) )
table = os.path.join( folder, '3-' + sys.argv[ 2 ] + '-prepared_files.tsv' )
text = open( table ).read().replace( 'cabbage_outside_data_0000000001-prepared/cabbage_outside_data_0000000001_image_3-prepared.jpg', 'deep.tif' ).splitlines()
text = [ line.rsplit( '\t', 1 )[ 0 ] + '\t' + hashlib.sha256( open( os.path.join( folder, '3-' + sys.argv[ 2 ] + '-prepared_datasets', 'deep.tif' ), 'rb' ).read() ).hexdigest() if 'deep.tif' in line else line for line in text ]
open( table, 'w' ).write( '\n'.join( text ) + '\n' )
PYTHON
refused "an image of more than 8 bits a value" deep "config.update( { 'images': { 'choose': 'all' } } )" "deep.tif has more than 8 bits a value"
rm -rf "${project}/analysis/phase_01-human_input/output_to_input"; mv "${base}/handoff_kept" "${project}/analysis/phase_01-human_input/output_to_input"
refused "crops around something that is not a prompt, and of no size" wrong_crops "config.update( { 'crops': [ { 'around': 'brick', 'lowest_score': 0.3, 'smallest_size_in_pixels': 0, 'margin_in_pixels': 8, 'turn': 'left', 'text_prompts': [ 'x' ], 'confidence_threshold': 0.3 } ] } )" "3 problems"
refused "a Hugging Face token in the configuration" token "config.update( { 'note': 'hf_abcdefghijklmnopqrstuvwxyz' } )" "seems to contain a Hugging Face token"
check "problems are listed all at once" bash -c "bash -c \"cd '${step}/step_01-sam3___new-not_set' && sed -i 's/evenly_spread/some/' START_HERE-human_config.yaml && python3 001-python-list_images_to_segment.py --input_project_root '${project}' --input_config START_HERE-human_config.yaml --output_datasets x --output_images y\" 2>&1 | grep -q '2 problems'"
refused "listed images: a dataset not chosen, one missing, a number outside the usable part, one twice" bad_list "config.update( { 'images': { 'choose': 'listed', 'listed': { 'cabbage_outside_data_0000000001': [ 1, 1, 99 ], 'cabbage_outside_data_0000000003': [ 1 ] } } } )" "4 problems"
refused "listed images, not as a list of numbers" bad_list_form "config.update( { 'images': { 'choose': 'listed', 'listed': [ 1, 2 ] } } )" "images: listed gives, for each dataset"
check "listed images: exactly those, in order" bash -c "cd '${step}/step_01-sam3___new-not_set' && python3 -c \"import yaml; c = yaml.safe_load( open( 'START_HERE-human_config.yaml' ) ); c.update( { 'experiment_identifier': 'test', 'images': { 'choose': 'listed', 'listed': { 'cabbage_outside_data_0000000001': [ 4, 2 ], 'cabbage_outside_data_0000000002': [ 30, 1, 17 ] } } } ); yaml.safe_dump( c, open( 'listed.yaml', 'w' ) )\" && python3 001-python-list_images_to_segment.py --input_project_root '${project}' --input_config listed.yaml --output_datasets listed_datasets.tsv --output_images listed_images.tsv > /dev/null && [ \"\$( tail -n +2 listed_images.tsv | cut -f1,2 | tr '\t\n' ': ' )\" = 'cabbage_outside_data_0000000001:2 cabbage_outside_data_0000000001:4 cabbage_outside_data_0000000002:1 cabbage_outside_data_0000000002:17 cabbage_outside_data_0000000002:30 ' ]"

echo "== 2. A test of the prompts, on a sample"
new_run prompts "config.update( { 'which_datasets': 'train' } ); config[ 'images' ].update( { 'number_per_dataset': 3 } ); config[ 'segmentation' ].update( { 'text_prompts': [ 'sand dollar', 'brick' ] } )"
bash "${step}/step_01-sam3___new-prompts/RUN-workflow.sh" root@somewhere:1001 > "${base}/prompts.log" 2>&1
prompts_exit=$?
run="${step}/step_01-sam3___data_01-code_01-settings_01-prompts"
check "the run succeeds" bash -c "[ ${prompts_exit} = 0 ] && [ -s '${run}/output/6-output/6-run_log.md' ]"
check "three images of each dataset, evenly spread within the usable part" bash -c "[ \"\$( tail -n +2 '${run}/output/1-output/1-${manifest}-images_to_segment.tsv' | cut -f2 | tr '\n' ' ' )\" = '2 5 8 1 15 30 ' ] || [ \"\$( tail -n +2 '${run}/output/1-output/1-${manifest}-images_to_segment.tsv' | cut -f2 | tr '\n' ' ' )\" = '2 5 8 1 16 30 ' ]"
check "a sheet per dataset and prompt, also in input_preparation, with the summary" bash -c "[ \$( ls '${run}/output/5-output/5-overlay_sheets' | wc -l ) = 4 ] && [ \$( ls '${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_02/step_01-sam3___data_01-code_01-settings_01-prompts-overlay_sheets' | wc -l ) = 5 ]"
check "each prompt has its own counts: three for one, none for the other" bash -c "awk -F'\t' '\$1==\"cabbage_outside_data_0000000002\" && \$3==\"sand dollar\"{print \$6, \$7}' '${run}/output/5-output/5-${manifest}-counts_summary.tsv' | grep -qx '3.00 100.0' && awk -F'\t' '\$3==\"brick\"{print \$6, \$10}' '${run}/output/5-output/5-${manifest}-counts_summary.tsv' | sort -u | grep -qx '0.00 100.0'"
check "no image was sent with metadata, and the copies made to be sent are gone" bash -c "[ -z \"\$( exiftool -q -r -if '\$GPSLatitude or \$EXIF:all' -p '\$FileName' '${base}/pod_1001/runs' )\" ] && [ \$( find '${base}/pod_1001/runs' -name '*.jpg' | wc -l ) = 3 ] && [ -z \"\$( find '${run}/output/2-output/upload' -type f 2> /dev/null )\" ]"
check "the pictures sent are exactly the prepared ones" bash -c "for f in \$( find '${base}/pod_1001/runs' -name '*.jpg' ); do o=\$( find '${project}/analysis/phase_01-human_input' -name \$( basename \$f ) ); [ \"\$( jpegtran -copy none \$f | sha256sum )\" = \"\$( jpegtran -copy none \$o | sha256sum )\" ] || exit 1; done"

echo "== 3. All images, on two machines, one of which stops"
mkdir -p "${base}/pod_1002"
new_run everything "config.update( { 'images': { 'choose': 'all' }, 'overlays': { 'number_per_dataset': 4, 'width_in_pixels': 640 } } )"
everything="${step}/step_01-sam3___data_01-code_01-settings_02-everything"
mkdir -p "${base}/pod_1001/runs/step_01-sam3___data_01-code_01-settings_02-everything"; echo 12 > "${base}/pod_1001/runs/step_01-sam3___data_01-code_01-settings_02-everything/crash_after"
bash "${step}/step_01-sam3___new-everything/RUN-workflow.sh" root@somewhere:1001 root@elsewhere:1002 > "${base}/stopped.log" 2>&1
stopped_exit=$?
results="${everything}/output/2-output/2-${manifest}-results"
check "the machine that stops is reported, and what came back is kept" bash -c "[ ${stopped_exit} != 0 ] && grep -q 'GPU machine 1: SAM 3 stopped (exit code 9)' '${base}/stopped.log' && [ \$( grep -c '\"image\"' '${results}/cabbage_outside_data_0000000002.jsonl' ) -ge 1 ] && [ \$( grep -c '\"image\"' '${results}/cabbage_outside_data_0000000002.jsonl' ) -lt 30 ]"
kept="$( grep -c '"image"' "${results}/cabbage_outside_data_0000000002.jsonl" )"
rm -rf "${base}/pod_1001"   # as if the pod was lost, and another one started, at another address
printf '{"image": 99, "wid' >> "${results}/cabbage_outside_data_0000000002.jsonl"   # an unfinished line
bash "${everything}/RUN-workflow.sh" root@other:1003 root@elsewhere:1002 > "${base}/carried_on.log" 2>&1
carried_exit=$?
check "running it again carries on, on a machine at another address, with only what was not done; the run keeps its identity" bash -c "[ ${carried_exit} = 0 ] && grep -q 'cabbage_outside_data_0000000002: ${kept} images done before, $(( 30 - kept )) to do' '${everything}/output/2-output/2-gpu_machine_record.txt'"
check "every image has one line of results" bash -c "[ \$( grep -c '\"image\"' '${results}/cabbage_outside_data_0000000002.jsonl' ) = 30 ] && [ \$( grep -c '\"image\"' '${results}/cabbage_outside_data_0000000001.jsonl' ) = 7 ]"
depictions="${everything}/output/4-output/4-${manifest}-cabbage_outside_data_0000000002-depictions.tsv"
check "the depictions: three per frame, in order, with the human's experiment" bash -c "[ \$( tail -n +2 '${depictions}' | wc -l ) = 90 ] && tail -n +2 '${depictions}' | cut -f4 | sort -nc && [ \"\$( tail -n +2 '${depictions}' | cut -f1 | sort -u )\" = test ]"
check "frame N of a video is read as shown, turned: its discs are where they were drawn" python3 - "${depictions}" <<'PYTHON'
import sys
rows = [ line.rstrip( '\n' ).split( '\t' ) for line in open( sys.argv[ 1 ] ) ][ 1 : ]
for row in rows:
    number, x, y = int( row[ 3 ] ), float( row[ 5 ] ), float( row[ 6 ] )
    disc = round( ( y - 50 ) / 60 )
    if abs( x - ( 40 + 90 * disc + number ) ) > 1.5 or abs( y - ( 50 + 60 * disc ) ) > 1.5 or not 1150 < int( row[ 7 ] ) < 1400:
        sys.exit( 1 )
PYTHON
check "an image turned by its orientation tag is sent with that tag alone, and segmented the right way round" bash -c "f=\$( find '${base}' -path '*pod_100*' -name 'cabbage_outside_data_0000000001_image_6-prepared.jpg' | tail -n 1 ); [ \"\$( exiftool -n -s3 -Orientation \$f )\" = 3 ] && [ -z \"\$( exiftool -GPSLatitude \$f )\" ] && awk -F'\t' '\$4==6{print \$6, \$7}' '${everything}/output/4-output/4-${manifest}-cabbage_outside_data_0000000001-depictions.tsv' | head -n 1 | grep -Eq '^4[5-7][.0-9]* (49|50)'"
check "an image with two discs of three is counted as fewer" bash -c "awk -F'\t' '\$1==\"cabbage_outside_data_0000000001\"{print \$8}' '${everything}/output/5-output/5-${manifest}-counts_summary.tsv' | grep -qx 14.3"
check "the masks here are those of pycocotools, and the overlay reader reads them right" python3 - "${everything}/output/4-output/4-${manifest}-cabbage_outside_data_0000000002-masks.tsv" "${everything}/005-python-draw_overlays_and_count.py" "${depictions}" <<'PYTHON'
import importlib.util, sys
specification = importlib.util.spec_from_file_location( 'overlays', sys.argv[ 2 ] )
overlays = importlib.util.module_from_spec( specification ); specification.loader.exec_module( overlays )
areas = [ ( row[ 5 ], row[ 6 ], row[ 7 ] ) for row in ( line.rstrip( '\n' ).split( '\t' ) for line in open( sys.argv[ 3 ] ) ) ][ 1 : ]
for line, ( x, y, area ) in zip( list( open( sys.argv[ 1 ] ) )[ 1 : ], areas ):
    _, _, width, height, text = line.rstrip( '\n' ).split( '\t' )
    mask = overlays.mask_image( text, int( width ), int( height ) )
    box = mask.getbbox()
    if mask.histogram()[ 255 ] != int( area ) or abs( ( box[ 0 ] + box[ 2 ] - 1 ) / 2 - float( x ) ) > 1 or abs( ( box[ 1 ] + box[ 3 ] - 1 ) / 2 - float( y ) ) > 1:
        sys.exit( 1 )
PYTHON
check "every image has its brightness, that of its file, and its number of depictions; also the ones with fewer" env PYTHONDONTWRITEBYTECODE=1 python3 - "${everything}/output/4-output/4-${manifest}-cabbage_outside_data_0000000001-images.tsv" "${project}" <<'PYTHON'
import glob, sys
from PIL import Image, ImageStat
rows = [ line.rstrip( '\n' ).split( '\t' ) for line in open( sys.argv[ 1 ] ) ][ 1 : ]
if [ row[ 3 ] for row in rows ] != [ str( number ) for number in range( 2, 9 ) ] or [ row[ 5 ] for row in rows ] != [ '3', '3', '3', '2', '3', '3', '3' ][ 0 : 3 ] + [ '2', '3', '3', '3' ]:
    sys.exit( 1 )
for row in rows:
    path = glob.glob( sys.argv[ 2 ] + '/analysis/phase_01-human_input/**/cabbage_outside_data_0000000001_image_' + row[ 3 ] + '-prepared.jpg', recursive = True )[ 0 ]
    if abs( ImageStat.Stat( Image.open( path ).convert( 'L' ) ).mean[ 0 ] - float( row[ 4 ] ) ) > 0.5:
        sys.exit( 1 )
PYTHON
check "the tables are all lowercase in their columns, with no empty cell" python3 - "${everything}/output" <<'PYTHON'
import glob, re, sys
for path in glob.glob( sys.argv[ 1 ] + '/[145]-output/*.tsv' ):
    lines = [ line.rstrip( '\n' ).split( '\t' ) for line in open( path ) ]
    if any( not re.fullmatch( '[a-z0-9_]+', header.split( ' (' )[ 0 ] ) for header in lines[ 0 ] ) or any( cell == '' for cells in lines[ 1 : ] for cell in cells ) or any( len( cells ) != len( lines[ 0 ] ) for cells in lines ):
        sys.exit( path )
PYTHON
handoff="${project}/analysis/phase_02-segmentation/output_to_input/step_01-sam3/${manifest}"
check "the handoff is the newest settings' depictions and masks" bash -c "[ \"\$( realpath '${handoff}/4-${manifest}-cabbage_outside_data_0000000002-depictions.tsv' )\" = \"\$( realpath '${depictions}' )\" ] && [ -s '${handoff}/4-${manifest}-cabbage_outside_data_0000000001-masks.tsv' ]"
log="${everything}/output/6-output/6-run_log.md"
check "the run log has the machines, the counts and five evaluation points, last" bash -c "[ \$( grep -c '^- GPU: ' '${log}' ) = 2 ] && [ \$( grep -c '^| cabbage_outside_data_' '${log}' ) = 2 ] && [ \"\$( grep '^## ' '${log}' | tail -n 1 )\" = '## Evaluation points (for the human)' ] && grep -q '^5[.] ' '${log}'"
check "the run ends by saying to stop the pods" bash -c "grep -q 'stop the pods' '${base}/carried_on.log'"
check "the run log copies the human's approval in full, and not as a change to the run; the sending script checked it" bash -c "sed -n '/^## Human approvals/,/^## Configuration used/p' '${log}' | grep -q 'approval: upload_to_rented_machines; given_by: A. Person; question: May I record upload_to_rented_machines for run everything?; answer: Yes.' && ! grep -q 'Added: human_approvals.tsv' '${log}' && grep -q 'upload_to_rented_machines: given by A. Person' '${base}/carried_on.log'"

echo "== 4. Crops"
new_run crops "config.update( { 'images': { 'choose': 'evenly_spread', 'number_per_dataset': 3 }, 'crops': [ { 'around': 'sand dollar', 'lowest_score': 0.5, 'smallest_size_in_pixels': 64, 'margin_in_pixels': 8, 'text_prompts': [ 'sand dollar', 'brick' ], 'confidence_threshold': 0.3 }, { 'around': 'sand dollar', 'lowest_score': 0.95, 'smallest_size_in_pixels': 64, 'margin_in_pixels': 8, 'text_prompts': [ 'sand dollar' ], 'confidence_threshold': 0.3 } ] } )"
bash "${step}/step_01-sam3___new-crops/RUN-workflow.sh" root@somewhere:1001 > "${base}/crops.log" 2>&1
crops_exit=$?
crops_run="${step}/step_01-sam3___data_01-code_01-settings_03-crops"
check "a run with crops succeeds" bash -c "[ ${crops_exit} = 0 ] && [ -s '${crops_run}/output/6-output/6-run_log.md' ]"
check "a crop around each find of the whole image that is sure enough, and none for the others; each finds it again, in its place" python3 - "${crops_run}/output/4-output/4-${manifest}-cabbage_outside_data_0000000002" <<'PYTHON'
import sys
def table( path ):
    lines = [ line.rstrip( '\n' ).split( '\t' ) for line in open( path ) ]
    return [ dict( zip( [ header.split( ' (' )[ 0 ] for header in lines[ 0 ] ], cells ) ) for cells in lines[ 1 : ] ]
crops, depictions, images = ( table( sys.argv[ 1 ] + '-' + name + '.tsv' ) for name in ( 'crops', 'depictions', 'images' ) )
whole = { ( row[ 'image_number' ], row[ 'depiction_number' ] ): row for row in depictions if row[ 'found_in' ] == 'whole_image' }
assert len( crops ) == len( whole ) == 9 and { row[ 'crops_setting' ] for row in crops } == { '1' }
assert [ ( row[ 'number_of_depictions' ], row[ 'number_of_crops' ] ) for row in images ] == [ ( '3', '3' ) ] * 3
for crop in crops:
    first = whole[ ( crop[ 'image_number' ], crop[ 'around_depiction_number' ] ) ]
    again = [ row for row in depictions if row[ 'found_in' ] == 'crop' and ( row[ 'image_number' ], row[ 'crop_number' ] ) == ( crop[ 'image_number' ], crop[ 'crop_number' ] ) and float( row[ 'overlap_with_the_find_cropped' ] ) > 0.5 ]
    assert len( again ) == 1 and float( again[ 0 ][ 'overlap_with_the_find_cropped' ] ) == 1 and again[ 0 ][ 'reaches_crop_edge' ] == 'no'
    assert abs( float( again[ 0 ][ 'centroid_x_in_pixels' ] ) - float( first[ 'centroid_x_in_pixels' ] ) ) < 0.01 and abs( float( again[ 0 ][ 'centroid_y_in_pixels' ] ) - float( first[ 'centroid_y_in_pixels' ] ) ) < 0.01
assert all( cell for row in crops + depictions + images for cell in row.values() )
PYTHON
check "the counts and overlays are of the whole images only" bash -c "awk -F'\t' '\$1==\"cabbage_outside_data_0000000002\" && \$3==\"sand dollar\"{print \$6, \$7}' '${crops_run}/output/5-output/5-${manifest}-counts_summary.tsv' | grep -qx '3.00 100.0'"
check "without crops, the crops table is there with no row" bash -c "[ \$( cat '${everything}/output/4-output/4-${manifest}-cabbage_outside_data_0000000002-crops.tsv' | wc -l ) = 1 ]"
check "a crop is the image as it is, not turned, and its mask goes back to its place: in the middle, at every border, and larger than the image" env PYTHONPATH="${base}/modules" "${base}/python/bin/python" - "${step}/../../../code/phase_02-segmentation/step_01-sam3/003-python-segment_with_sam3.py" <<'PYTHON'
import importlib.util, sys
import numpy
from PIL import Image
specification = importlib.util.spec_from_file_location( 'segment', sys.argv[ 1 ] )
segment = importlib.util.module_from_spec( specification ); specification.loader.exec_module( segment )
pixels = numpy.random.default_rng( 1 ).integers( 0, 256, ( 200, 300, 3 ), dtype = numpy.uint8 )
for smallest in ( 64, 65, 400 ):
    for left, top in ( ( 150, 100 ), ( 0, 0 ), ( 270, 0 ), ( 0, 175 ), ( 270, 175 ), ( 133, 3 ) ):
        mask = numpy.zeros( ( 200, 300 ), dtype = bool ); mask[ top : top + 25, left : left + 30 ] = True; mask[ top, left ] = False
        crop, place = segment.crop_around( Image.fromarray( pixels ), ( left, top, left + 30.0, top + 25.0 ), { 'smallest_size_in_pixels': smallest, 'margin_in_pixels': 8 } )
        assert crop.size == ( smallest, smallest ) and place[ 'left' ] >= 0 and place[ 'top' ] >= 0
        seen = numpy.asarray( crop )[ : 200 - place[ 'top' ], : 300 - place[ 'left' ] ]
        assert ( seen == pixels[ place[ 'top' ] : place[ 'top' ] + smallest, place[ 'left' ] : place[ 'left' ] + smallest ] ).all()
        in_crop = numpy.zeros( ( smallest, smallest ), dtype = bool )
        in_crop[ top - place[ 'top' ] : top - place[ 'top' ] + 25, left - place[ 'left' ] : left - place[ 'left' ] + 30 ] = True
        in_crop[ top - place[ 'top' ], left - place[ 'left' ] ] = False
        assert ( segment.back_in_image( in_crop, place, 300, 200 ) == mask ).all()
PYTHON
touch "${base}/down_1001"
new_run unreachable "config.update( { 'images': { 'choose': 'evenly_spread', 'number_per_dataset': 2 } } )"
bash "${step}/step_01-sam3___new-unreachable/RUN-workflow.sh" root@somewhere:1001 > "${base}/down.log" 2>&1
check "a machine that does not answer is reported, with what to look at" bash -c "grep -q 'Is the pod running?' '${base}/down.log'"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
if [ "${keep_scratch}" = 1 ]; then
    echo "Scratch folder kept: ${base}"
else
    chmod -R u+w "${base}" 2> /dev/null; rm -rf "${base}"
fi
[ "${failed}" = 0 ]
