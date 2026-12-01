#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 25 | Purpose: light tests of CABBAGE phase 2 step 2 (the human depictions, the training set) in a scratch project with a made-up handoff of phase 1
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_02-segmentation/tests/RUN-test_step_02-correct_segmentation.sh          exit 0 only if every check passes; --keep keeps the scratch folder
set -u
tests_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
repository_folder="$( cd "${tests_folder}/../../.." && pwd )"
keep_scratch=0
[ "${1:-}" = "--keep" ] && keep_scratch=1
if ! command -v snakemake > /dev/null 2>&1; then
    conda_base="$( conda info --base 2> /dev/null || echo "${HOME}/miniforge3" )"
    # shellcheck disable=SC1091
    set +u; source "${conda_base}/etc/profile.d/conda.sh"; conda activate movement_primitives_ethogram; set -u
fi
export PYTHONDONTWRITEBYTECODE=1
base="$( mktemp -d /tmp/cabbage_step_02_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}

# --- A scratch project with a made-up handoff of phase 1 ---
project="${base}/project"
step_code="code/phase_02-segmentation/step_02-correct_segmentation"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/code/phase_02-segmentation" "${project}/human/input/added/outside_data" "${project}/human/input/added/cabbage_inputs/phase_01" "${project}/human/input/added/cabbage_inputs/phase_02" "${project}/protocols" "${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_02"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/${step_code}" "${project}/code/phase_02-segmentation/"
echo "a manifest" > "${project}/human/input/added/cabbage_inputs/phase_01/manifest.tsv"
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/import.log" 2>&1
manifest=cabbage_input_0000000001
python3 "${tests_folder}/make_test_handoff.py" "${project}" "${manifest}" "${repository_folder}"
preparation="${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_02"

# Outline files as X-AnyLabeling writes them: two images of the set, one frame of the video, one image with nothing in it
python3 - "${base}/outlines" <<'PYTHON'
import json, os, sys
folder = sys.argv[ 1 ]; os.makedirs( folder )
def shape( label, points, kind = 'polygon', description = '' ):
    return { 'label': label, 'points': points, 'group_id': None, 'description': description, 'shape_type': kind, 'flags': {} }
square = [ [ 10, 10 ], [ 50, 10 ], [ 50, 50 ] ]
for name, shapes in ( ( 'a-cabbage_outside_data_0000000001_image_4', [ shape( 'animal', square ), shape( 'tag', [ [ 100, 100 ], [ 110, 100 ], [ 105, 110 ] ], description = '7' ) ] ),
                      ( 'a-cabbage_outside_data_0000000001_image_6', [ shape( 'animal', square ) ] ),
                      ( 'b-cabbage_outside_data_0000000002_image_17', [ shape( 'animal', square ), shape( 'animal', [ [ 200, 100 ], [ 240, 100 ], [ 240, 140 ] ] ) ] ),
                      ( 'b-cabbage_outside_data_0000000002_image_20', [] ) ):
    json.dump( { 'version': '3.0.0', 'shapes': shapes, 'imagePath': name + '.png', 'imageData': None, 'imageHeight': 240, 'imageWidth': 320 }, open( os.path.join( folder, name + '.json' ), 'w' ) )
with open( os.path.join( folder, '..', 'use.tsv' ), 'w' ) as output_file:
    output_file.write( 'dataset_identifier\timage_number\timage_use\ncabbage_outside_data_0000000001\t4\ttrain\ncabbage_outside_data_0000000001\t6\tvalidation\ncabbage_outside_data_0000000002\t17\ttrain\ncabbage_outside_data_0000000002\t20\ttrain\n' )
PYTHON
make_table() {   # $1 = details
    python3 "${project}/${step_code}/000-python-make_human_depictions_table.py" --input_folders "${base}/outlines" --input_image_use "${base}/use.tsv" --drawn_by "A. Person" --output "${preparation}/cabbage-phase_02-human_depictions-$1.tsv"
}

echo "== 1. The table of human depictions and its check"
make_table good > "${base}/table.log" 2>&1
good="${preparation}/cabbage-phase_02-human_depictions-good.tsv"
check "the tool writes one row per outline, and one for the image with nothing in it" bash -c "[ \$( tail -n +2 '${good}' | wc -l ) = 6 ] && [ \$( grep -cP '\tnone\t' '${good}' ) = 1 ]"
check "the tool refuses to write over a table" bash -c "! python3 '${project}/${step_code}/000-python-make_human_depictions_table.py' --input_folders '${base}/outlines' --input_image_use '${base}/use.tsv' --drawn_by A --output '${good}'"
check "a good table passes the check" python3 "${project}/${step_code}/001-python-check_human_depictions.py" --input_human_depictions "${good}" --input_project_root "${project}"
python3 - "${good}" "${preparation}/cabbage-phase_02-human_depictions-bad.tsv" <<'PYTHON'
import sys
lines = open( sys.argv[ 1 ] ).read().splitlines()
bad = [ lines[ 0 ] ]
for line in lines[ 1 : ]:
    cells = line.split( '\t' )
    if cells[ 0 ].endswith( 'image_4_depiction_001' ): cells[ 4 ] = 'animal_fix'                       # a depiction still to fix
    if cells[ 0 ].endswith( 'image_4_depiction_002' ): cells[ 6 ] = '100.00,100.00;400.00,100.00;105.00,110.00'   # outside the image
    if cells[ 0 ].endswith( 'image_6_depiction_001' ): cells[ 8 ] = '640'                              # not the image's size
    bad.append( '\t'.join( cells ) )
bad.append( '\t'.join( [ 'cabbage_outside_data_0000000003_image_5_depiction_001', 'cabbage_outside_data_0000000003', '5', 'train', 'animal', 'polygon', '1,1;9,1;9,9', 'x', '320', '240', 'A. Person', 'f.json' ] ) )   # a test recording
bad.append( '\t'.join( [ 'cabbage_outside_data_0000000001_image_1_depiction_001', 'cabbage_outside_data_0000000001', '1', 'train', 'animal', 'polygon', '1,1;9,1;9,9', 'x', '320', '240', 'A. Person', 'g.json' ] ) )   # before the usable part
open( sys.argv[ 2 ], 'w' ).write( '\n'.join( bad ) + '\n' )
PYTHON
python3 "${project}/${step_code}/001-python-check_human_depictions.py" --input_human_depictions "${preparation}/cabbage-phase_02-human_depictions-bad.tsv" --input_project_root "${project}" > "${base}/bad.log" 2>&1
check "a bad table: every problem at once (a depiction to fix, outside the image, the wrong size, outside the usable part); a test recording's human depictions may be added" bash -c "grep -q '4 problems' '${base}/bad.log' && grep -q 'animal_fix' '${base}/bad.log' && grep -q 'reach outside' '${base}/bad.log' && grep -q '640 x 240' '${base}/bad.log' && grep -q 'outside the usable part' '${base}/bad.log' && ! grep -q 'TEST' '${base}/bad.log'"
check "the add tool runs the check, and refuses a bad table" bash -c "cd '${project}' && ! bash code/cabbage_RUN_tools/RUN-add_human_input.sh '${preparation}/cabbage-phase_02-human_depictions-bad.tsv' && [ ! -e human/input/added/cabbage_inputs/phase_02/cabbage-phase_02-human_depictions-bad.tsv ]"
rm "${preparation}/cabbage-phase_02-human_depictions-bad.tsv"
( cd "${project}" && bash code/cabbage_RUN_tools/RUN-add_human_input.sh "${good}" ) > "${base}/add.log" 2>&1
labels="$( sed -n 's/^Added and imported: .* is \(cabbage_input_[0-9]*\)$/\1/p' "${base}/add.log" )"
check "the add tool adds and imports a good table" bash -c "grep -q 'The human depictions are fine' '${base}/add.log' && [ -f '${project}/human/input/imported/${labels}.tsv' ] && cmp -s '${good}' '${project}/human/input/imported/${labels}.tsv'"

echo "== 2. A run"
step="${project}/analysis/phase_02-segmentation/step_02-correct_segmentation"
new_run() {   # $1 = details, $2 = a Python statement on config
    bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_02-segmentation/step_02-correct_segmentation > /dev/null
    bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_02-correct_segmentation___new-run_details_here" "$1" > /dev/null
    python3 - "${step}/step_02-correct_segmentation___new-$1/START_HERE-human_config.yaml" "${labels}" "${manifest}" "$2" <<'PYTHON'
import sys, yaml
path, labels, manifest, statement = sys.argv[ 1 : ]
config = yaml.safe_load( open( path ) )
config.update( { 'datasets': [ { 'dataset_identifier': labels } ], 'prepared_by_manifest': manifest, 'cores': 4 } )
exec( statement, { 'config': config } )
yaml.safe_dump( config, open( path, 'w' ) )
PYTHON
}
new_run wrong_class "config[ 'classes' ] = [ 'animal' ]"
bash "${step}/step_02-correct_segmentation___new-wrong_class/RUN-workflow.sh" > "${base}/wrong_class.log" 2>&1
check "a human depiction not of one of the classes is refused before the run has an identity" bash -c "grep -q 'human depictions are of \"tag\"' '${base}/wrong_class.log' && [ ! -f '${step}/step_02-correct_segmentation___new-wrong_class/run_identity.tsv' ]"
new_run first "pass"
bash "${step}/step_02-correct_segmentation___new-first/RUN-workflow.sh" > "${base}/first.log" 2>&1
first_exit=$?
run="$( ls -d "${step}"/step_02-correct_segmentation___data_01-code_01-settings_*-first 2> /dev/null | head -n 1 )"
set_folder="${run}/output/2-output/2-${labels}-training_set"
check "the run succeeds" bash -c "[ ${first_exit} = 0 ] && [ -s '${run}/output/3-output/3-run_log.md' ]"
check "training and validation images apart: 3 and 1, as PNG" bash -c "[ \$( ls '${set_folder}/images/train' | wc -l ) = 3 ] && [ \$( ls '${set_folder}/images/val' ) = cabbage_outside_data_0000000001_image_6.png ]"
check "an outline in the YOLO form: the class, then the points as fractions of the width and height" bash -c "head -n 1 '${set_folder}/labels/train/cabbage_outside_data_0000000001_image_4.txt' | grep -qx '0 0.031250 0.041667 0.156250 0.041667 0.156250 0.208333' && grep -q '^1 ' '${set_folder}/labels/train/cabbage_outside_data_0000000001_image_4.txt'"
check "the image with nothing in it is kept, with an empty YOLO label file" bash -c "[ -f '${set_folder}/images/train/cabbage_outside_data_0000000002_image_20.png' ] && [ ! -s '${set_folder}/labels/train/cabbage_outside_data_0000000002_image_20.txt' ]"
check "an image is the prepared one, pixel for pixel, as shown; a frame of the turned video is as shown, 320 x 240" python3 - "${set_folder}" "${project}/analysis/phase_01-human_input/output_to_input/step_04-prepare_datasets/${manifest}/3-${manifest}-prepared_datasets" <<'PYTHON'
import glob, sys
from PIL import Image, ImageOps
made = Image.open( sys.argv[ 1 ] + '/images/train/cabbage_outside_data_0000000001_image_4.png' )
original = ImageOps.exif_transpose( Image.open( glob.glob( sys.argv[ 2 ] + '/cabbage_outside_data_0000000001-prepared/*image_4-prepared*' )[ 0 ] ) ).convert( 'RGB' )
assert made.tobytes() == original.tobytes() and not made.info.get( 'exif' )
assert Image.open( sys.argv[ 1 ] + '/images/train/cabbage_outside_data_0000000002_image_17.png' ).size == ( 320, 240 )
PYTHON
check "the table of images has the counts per class, and no brightness" bash -c "! head -n 1 '${run}/output/2-output/2-${labels}-images.tsv' | grep -q brightness && awk -F'\t' '\$2==17{print \$7, \$8}' '${run}/output/2-output/2-${labels}-images.tsv' | grep -qx '2 0' && [ \$( tail -n +2 '${run}/output/2-output/2-${labels}-images.tsv' | wc -l ) = 4 ]"
check "the handoff has the training set, the table and the run log" bash -c "[ -d '${project}/analysis/phase_02-segmentation/output_to_input/step_02-correct_segmentation/${labels}/2-${labels}-training_set' ] && [ -e '${project}/analysis/phase_02-segmentation/output_to_input/step_02-correct_segmentation/${labels}/3-run_log.md' ]"
check "the run log has the depictions identifier, the table's checksum, the counts and the evaluation points, last" bash -c "grep -q 'depictions_human_${labels}_good' '${run}/output/3-output/3-run_log.md' && grep -q 'SHA-256' '${run}/output/3-output/3-run_log.md' && grep -q '^| cabbage_outside_data_0000000002 | train | 2 | 2 | 0 |' '${run}/output/3-output/3-run_log.md' && [ \"\$( grep '^## ' '${run}/output/3-output/3-run_log.md' | tail -n 1 )\" = '## Evaluation points (for the human)' ]"
( cat "${good}"; printf 'cabbage_outside_data_0000000003_image_5_depiction_001\tcabbage_outside_data_0000000003\t5\ttrain\tanimal\tpolygon\t1,1;9,1;9,9\tx\t320\t240\tA. Person\tf.json\n' ) > "${base}/with_test.tsv"
python3 "${run}/001-python-check_human_depictions.py" --input_human_depictions "${base}/with_test.tsv" --input_project_root "${project}" --input_config "${run}/START_HERE-human_config.yaml" --output_images "${base}/x.tsv" > "${base}/with_test.log" 2>&1
check "in a run, human depictions of a test recording are refused without the run's final_test approval" bash -c "grep -q 'TEST recordings' '${base}/with_test.log' && grep -q 'final_test' '${base}/with_test.log'"
check "a finished run is not run again" bash -c "bash '${run}/RUN-workflow.sh' | grep -q 'is not run again'"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
[ "${keep_scratch}" = 1 ] && echo "Scratch folder kept: ${base}" || { chmod -R u+w "${base}"; rm -rf "${base}"; }
[ "${failed}" = 0 ]
