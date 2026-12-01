#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: light tests of CABBAGE phase 2 step 4 (apply step 3's YOLO model to every usable image on rented GPU machines, and the final test) in a scratch project, with stand-ins for the GPU machine and for Ultralytics
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_02-segmentation/tests/RUN-test_step_04-apply_yolo.sh          exit 0 only if every check passes; --keep keeps the scratch folder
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
base="$( mktemp -d /tmp/cabbage_step_04_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}

# --- A scratch project with a made-up handoff of phase 1 (an image set, a turned video, a test video that holds a location) ---
project="${base}/project"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/code/phase_02-segmentation" "${project}/human/input/added/outside_data" "${project}/human/input/added/cabbage_inputs/phase_01" "${project}/human/input/added/cabbage_inputs/phase_02" "${project}/protocols/current"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/code/phase_02-segmentation/step_04-apply_yolo" "${project}/code/phase_02-segmentation/"
cp "${repository_folder}"/protocols/current/CABBAGE_Protocol-version_*.md "${project}/protocols/current/"
echo "a manifest" > "${project}/human/input/added/cabbage_inputs/phase_01/manifest.tsv"
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/import.log" 2>&1
manifest=cabbage_input_0000000001
python3 "${tests_folder}/make_test_handoff.py" "${project}" "${manifest}" "${repository_folder}"
# Step 3's model and step 2's classes, as their handoffs hold them
trained_on=cabbage_input_0000000009
mkdir -p "${project}/analysis/phase_02-segmentation/output_to_input/step_03-train_yolo/${trained_on}/2-${trained_on}-results/train/weights" "${project}/analysis/phase_02-segmentation/output_to_input/step_02-correct_segmentation/${trained_on}/2-${trained_on}-training_set"
echo "a model" > "${project}/analysis/phase_02-segmentation/output_to_input/step_03-train_yolo/${trained_on}/2-${trained_on}-results/train/weights/best.pt"
printf 'Dataset_Identifier\tRun_Folder\n%s\tstep_03-train_yolo___data_01-code_01-settings_01-a_model\n' "${trained_on}" > "${project}/analysis/phase_02-segmentation/output_to_input/step_03-train_yolo/handoff.tsv"
printf 'names:\n  0: animal\n  1: tag\n' > "${project}/analysis/phase_02-segmentation/output_to_input/step_02-correct_segmentation/${trained_on}/2-${trained_on}-training_set/classes.yaml"

# --- Stand-ins: the GPU machine, and Ultralytics (each dark disc is an animal, a square around it; a small square at its center is a tag) ---
python3 -m venv "${base}/python"
"${base}/python/bin/pip" install --quiet numpy pillow imageio-ffmpeg > "${base}/pip.log" 2>&1
check "the stand-ins' Python has its packages" "${base}/python/bin/python" -c "import numpy, PIL, imageio_ffmpeg"
python3 "${tests_folder}/make_fake_gpu_machine.py" "${base}" "${base}/python/bin/python"
cat > "${base}/modules/ultralytics.py" <<'PYTHON'
import numpy
class Values( list ):
    def tolist( self ): return list( self )
class Found:
    def __init__( self, squares, classes ):
        self.masks = type( 'Masks', (), {} )() if squares else None
        if squares:
            self.masks.xy = [ [ ( l, t ), ( r, t ), ( r, b ), ( l, b ) ] for l, t, r, b in squares ]
        self.boxes = type( 'Boxes', (), {} )()
        self.boxes.xyxy, self.boxes.cls, self.boxes.conf = Values( squares ), Values( classes ), Values( [ 0.9 if c == 0 else 0.6 for c in classes ] )
class YOLO:
    def __init__( self, model ):
        assert open( model ).read().strip() == 'a model'
        self.names = { 0: 'animal', 1: 'tag' }
    def predict( self, images, imgsz, conf, retina_masks, verbose ):
        assert retina_masks and conf == 0.25, ( retina_masks, conf )
        results = []
        for image in images:
            dark = numpy.asarray( image ).mean( axis = 2 ) < 128
            squares, classes, seen = [], [], numpy.zeros_like( dark )
            for y, x in zip( *dark.nonzero() ):
                if seen[ y, x ]:
                    continue
                rows, columns = dark[ :, x ].nonzero()[ 0 ], dark[ y, : ].nonzero()[ 0 ]
                top, left = y, x
                while top + 1 < dark.shape[ 0 ] and dark[ top + 1, x ]: top += 1
                bottom = top; top = y
                right = x
                while right + 1 < dark.shape[ 1 ] and dark[ y, right + 1 ]: right += 1
                cx = ( x + right ) // 2
                bottom = y
                while bottom + 1 < dark.shape[ 0 ] and dark[ bottom + 1, cx ]: bottom += 1
                l, r = cx - ( bottom - y ) // 2 - 1, cx + ( bottom - y ) // 2 + 1
                seen[ max( 0, y - 2 ) : bottom + 3, max( 0, l - 3 ) : r + 4 ] = True
                if bottom - y > 10:
                    squares.append( ( float( l ), float( y ), float( r ), float( bottom ) ) ); classes.append( 0 )
                    cy = ( y + bottom ) / 2
                    squares.append( ( cx - 4.0, cy - 4.0, cx + 4.0, cy + 4.0 ) ); classes.append( 1 )
            results.append( Found( squares, classes ) )
        return results
PYTHON
mkdir -p "${base}/modules/ultralytics-8.4.219.dist-info"; printf 'Metadata-Version: 2.1\nName: ultralytics\nVersion: 8.4.219\n' > "${base}/modules/ultralytics-8.4.219.dist-info/METADATA"
echo key > "${base}/key"
export HOME="${base}/home"; mkdir -p "${HOME}"
test_session=11111111-aaaa-bbbb-cccc-000000000041
approvals=upload_to_rented_machines
export PATH="${base}/commands:${PATH}" CABBAGE_SECONDS_BETWEEN_LOOKS=1
step="${project}/analysis/phase_02-segmentation/step_04-apply_yolo"
new_run() {   # $1 = details, $2 = a Python statement on config
    bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_02-segmentation/step_04-apply_yolo > /dev/null
    bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_04-apply_yolo___new-run_details_here" "$1" > /dev/null
    python3 - "${step}/step_04-apply_yolo___new-$1/START_HERE-human_config.yaml" "${base}" "${manifest}" "${trained_on}" "$2" <<'PYTHON'
import sys, yaml
path, base, manifest, trained_on, statement = sys.argv[ 1 : ]
config = yaml.safe_load( open( path ) )
config.update( { 'datasets': [ { 'dataset_identifier': manifest } ], 'model_trained_on': trained_on, 'model_from_run': 'step_03-train_yolo___data_01-code_01-settings_01-a_model', 'experiment_identifier': 'test', 'private_key_file': base + '/key', 'remote_folder': base + '/pod', 'cores': 4,
                 'which_datasets': [ 'cabbage_outside_data_0000000001', 'cabbage_outside_data_0000000002' ], 'overlays': { 'number_per_dataset': 2, 'width_in_pixels': 320 } } )
config[ 'yolo' ][ 'batch_size' ] = 4
exec( statement, { 'config': config } )
yaml.safe_dump( config, open( path, 'w' ) )
PYTHON
    for approval in ${approvals}; do
        question="May I record ${approval} for run $1?"
        python3 "${repository_folder}/code/cabbage_RUN_tools/tests/make_fake_session.py" "${HOME}" "${project}" "${test_session}" "${question}" "Yes."
        CLAUDECODE=1 CLAUDE_CODE_SESSION_ID="${test_session}" bash "${project}/code/cabbage_RUN_tools/RUN-record_human_approval.sh" "${step}/step_04-apply_yolo___new-$1" "${approval}" "A. Person" "${question}" "Yes." > /dev/null
    done
}

echo "== 1. Refusals, before any identity"
refused() {   # $1 = what is checked, $2 = details, $3 = statement, $4 = text expected
    new_run "$2" "$3"
    CLAUDECODE= CLAUDE_CODE_SESSION_ID= bash "${step}/step_04-apply_yolo___new-$2/RUN-workflow.sh" root@somewhere:1001 > "${base}/$2.log" 2>&1
    check "$1" bash -c "grep -q -- '$4' '${base}/$2.log' && [ ! -f '${step}/step_04-apply_yolo___new-$2/run_identity.tsv' ] && [ ! -d '${base}/pod_1001/runs' ]"
}
approvals=""
refused "upload not approved: nothing is sent" not_approved "pass" "has not approved sending these unpublished images"
approvals=upload_to_rented_machines
refused "a test recording without the final_test approval" no_final_test "config[ 'which_datasets' ] = 'all'" "TEST recordings are chosen"
refused "a model that step 3 has not made" no_model "config[ 'model_trained_on' ] = 'cabbage_input_0000000099'" "step 3 has no model trained on cabbage_input_0000000099"
refused "a model from a run that step 3's handoff does not name" other_run "config[ 'model_from_run' ] = 'step_03-train_yolo___data_01-code_02-settings_01-another'" "not from step_03-train_yolo___data_01-code_02-settings_01-another"
refused "test depictions without the final_test approval" test_not_approved "config[ 'final_test' ][ 'human_test_depictions' ] = 'cabbage_input_0000000001'" "human test depictions are given, and the human has not approved"

echo "== 2. A run on the image set and the turned video"
new_run first "pass"
bash "${step}/step_04-apply_yolo___new-first/RUN-workflow.sh" root@somewhere:1001 > "${base}/first.log" 2>&1
first_exit=$?
run="$( ls -d "${step}"/step_04-apply_yolo___data_01-code_01-settings_*-first 2> /dev/null | head -n 1 )"
out="${run}/output"
check "the run succeeds" bash -c "[ ${first_exit} = 0 ] && [ -s '${out}/7-output/7-run_log.md' ]"
check "the model and the images went to the machine; the image set without its location" bash -c "[ -f '${base}/pod_1001/runs/'*/model/best.pt ] && ! exiftool -GPS:all '${base}/pod_1001/runs/'*/inputs/cabbage_outside_data_0000000001/*image_3-prepared.jpg | grep -q GPS"
dep="${out}/4-output/4-${manifest}-cabbage_outside_data_0000000001-depictions.tsv"
check "depictions of every usable image (2 to 8), with the set's identifier depictions_yolo_<numbers>_<details>" bash -c "[ \$( tail -n +2 '${out}/4-output/4-${manifest}-cabbage_outside_data_0000000001-images.tsv' | wc -l ) = 7 ] && tail -n 1 '${dep}' | grep -q '^depictions_yolo_data_01_code_01_settings_01_first	'"
check "image 5 of the set has 2 animals and 2 tags; others 3 and 3" bash -c "awk -F'\t' '\$5==5{print \$7, \$8}' '${out}/4-output/4-${manifest}-cabbage_outside_data_0000000001-images.tsv' | grep -qx '2 2' && awk -F'\t' '\$5==4{print \$7, \$8}' '${out}/4-output/4-${manifest}-cabbage_outside_data_0000000001-images.tsv' | grep -qx '3 3'"
check "image 6, stored turned with an orientation tag, is read as shown: its discs where they are in image 7, shifted by one pixel" python3 - "${out}/4-output/4-${manifest}-cabbage_outside_data_0000000001-depictions.tsv" <<'PYTHON'
import sys
rows = [ line.rstrip( '\n' ).split( '\t' ) for line in open( sys.argv[ 1 ] ) ][ 1 : ]
centers = lambda number: sorted( ( float( row[ 8 ] ), float( row[ 9 ] ) ) for row in rows if row[ 4 ] == str( number ) and row[ 6 ] == 'animal' )
assert all( abs( ( b[ 0 ] - a[ 0 ] ) - 1 ) <= 2 and abs( b[ 1 ] - a[ 1 ] ) <= 2 for a, b in zip( centers( 6 ), centers( 7 ) ) ), ( centers( 6 ), centers( 7 ) )
PYTHON
check "a frame of the turned video is read as shown (its discs move right, frame by frame)" python3 - "${out}/4-output/4-${manifest}-cabbage_outside_data_0000000002-depictions.tsv" <<'PYTHON'
import sys
rows = [ line.rstrip( '\n' ).split( '\t' ) for line in open( sys.argv[ 1 ] ) ][ 1 : ]
first = min( float( row[ 8 ] ) for row in rows if row[ 4 ] == '1' and row[ 6 ] == 'animal' )
tenth = min( float( row[ 8 ] ) for row in rows if row[ 4 ] == '10' and row[ 6 ] == 'animal' )
assert abs( ( tenth - first ) - 9 ) <= 2, ( first, tenth )
PYTHON
check "every depiction has its outline, as the human depictions are written (x,y;x,y;...)" bash -c "[ \$( tail -n +2 '${dep}' | wc -l ) = \$( tail -n +2 '${out}/4-output/4-${manifest}-cabbage_outside_data_0000000001-outlines.tsv' | wc -l ) ] && tail -n 1 '${out}/4-output/4-${manifest}-cabbage_outside_data_0000000001-outlines.tsv' | cut -f 5 | grep -qE '^[0-9.]+,[0-9.]+(;[0-9.]+,[0-9.]+){3}$'"
check "a count plot per dataset, overlays, and the counts table (3 individuals; image 5 has 2)" bash -c "[ \$( ls '${out}/6-output/6-${manifest}-count_plots' | wc -l ) = 2 ] && [ \$( ls '${out}/6-output/6-${manifest}-overlays' | wc -l ) = 4 ] && grep -P '^cabbage_outside_data_0000000001\t' '${out}/6-output/6-${manifest}-counts.tsv' | cut -f 5,6,7 | grep -qx '3	2.86	0.857'"
check "no final test in this run, said so" bash -c "grep -q status_no_final_test_in_this_run '${out}/5-output/5-${manifest}-final_test_summary.tsv' && grep -q 'status_no_final_test' '${out}/7-output/7-run_log.md'"
check "the handoff has the depictions of each dataset and the run log" bash -c "[ -e '${project}/analysis/phase_02-segmentation/output_to_input/step_04-apply_yolo/${manifest}/4-${manifest}-cabbage_outside_data_0000000002-outlines.tsv' ] && [ -e '${project}/analysis/phase_02-segmentation/output_to_input/step_04-apply_yolo/${manifest}/7-run_log.md' ]"
check "the run log has the model's checksum and the evaluation points, last" bash -c "grep -qE 'SHA-256 [0-9a-f]{64}' '${out}/7-output/7-run_log.md' && [ \"\$( grep '^## ' '${out}/7-output/7-run_log.md' | tail -n 1 )\" = '## Evaluation points (for the human)' ]"
check "a finished run is not run again" bash -c "bash '${run}/RUN-workflow.sh' root@somewhere:1001 | grep -q 'is not run again'"

echo "== 3. Carrying on after the machine stops"
new_run again "config[ 'final_test' ][ 'overlap_needed' ] = 0.6"
touch "${base}/down_1003"
bash "${step}/step_04-apply_yolo___new-again/RUN-workflow.sh" root@somewhere:1003 > "${base}/down.log" 2>&1
check "a machine that does not answer: the run fails, saying so" bash -c "grep -q 'Cannot reach it' '${base}/down.log'"
rm "${base}/down_1003"
again="$( ls -d "${step}"/step_04-apply_yolo___data_01-code_01-settings_*-again 2> /dev/null | head -n 1 )"
bash "${again}/RUN-workflow.sh" root@somewhere:1003 > "${base}/again.log" 2>&1
check "run again with a machine that answers, it finishes" bash -c "[ -s '${again}/output/7-output/7-run_log.md' ]"

echo "== 4. The final test"
python3 - "${project}/analysis/phase_01-human_input/output_to_input/step_04-prepare_datasets/${manifest}/4-${manifest}-prepared_datasets.tsv" <<'PYTHON'
import sys
lines = open( sys.argv[ 1 ] ).read().splitlines()
open( sys.argv[ 1 ], 'w' ).write( '\n'.join( [ lines[ 0 ] ] + [ line.replace( '\ttrain\t', '\ttest\t' ) if line.startswith( 'cabbage_outside_data_0000000002' ) else line for line in lines[ 1 : ] ] ) + '\n' )
PYTHON
square() { echo "$1,$2;$3,$2;$3,$4;$1,$4"; }
table="${project}/human/research_notebook/cabbage-phase_02-human_test_depictions-a_test.tsv"
mkdir -p "$( dirname "${table}" )"
{
    printf 'depiction_name\tdataset_identifier\timage_number\timage_use (train or validation)\tclass\tshape_type\tpoints_in_pixels\tdescription\timage_width_in_pixels\timage_height_in_pixels\tdrawn_by\tsource_file\n'
    # frame 5 of the test video: the human outlines two of the three discs (one missed by the human makes a false find of the model), and draws one tag
    awk -F'\t' '$5==5 && $7=="animal"' "${out}/4-output/4-${manifest}-cabbage_outside_data_0000000002-depictions.tsv" | head -n 2 | while IFS=$'\t' read -r _ _ _ _ _ number _ _ x y _ left top right bottom _; do
        printf 'cabbage_outside_data_0000000002_image_5_depiction_%03d\tcabbage_outside_data_0000000002\t5\ttest\tanimal\tpolygon\t%s\tstatus_none_given\t320\t240\tA. Person\tf.json\n' "${number}" "$( square "${left}" "${top}" "${right}" "${bottom}" )"
    done
    printf 'cabbage_outside_data_0000000002_image_5_depiction_009\tcabbage_outside_data_0000000002\t5\ttest\ttag\tpolygon\t%s\tstatus_none_given\t320\t240\tA. Person\tf.json\n' "$( square 300 200 310 210 )"
} > "${table}"
check "the add tool's check accepts a table of human test depictions" python3 "${project}/code/phase_02-segmentation/step_04-apply_yolo/000-python-check_human_test_depictions.py" --input_human_test_depictions "${table}" --input_project_root "${project}"
sed 's/\ttest\tanimal/\ttrain\tanimal/' "${table}" > "${base}/bad_test.tsv"
check "and refuses one whose image_use is not test" bash -c "python3 '${project}/code/phase_02-segmentation/step_04-apply_yolo/000-python-check_human_test_depictions.py' --input_human_test_depictions '${base}/bad_test.tsv' --input_project_root '${project}' 2>&1 | grep -q 'not test'"
chmod u+w "${project}/human/input/added/cabbage_inputs/phase_02"
cp "${table}" "${project}/human/input/added/cabbage_inputs/phase_02/"
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/import2.log" 2>&1
test_table="$( grep -l 'human_test_depictions' "${project}"/human/input/imported/human_input_identifiers.tsv > /dev/null && awk -F'\t' '$3 ~ /human_test_depictions/{print $1}' "${project}/human/input/imported/human_input_identifiers.tsv" | tail -n 1 )"
approvals="upload_to_rented_machines final_test"
new_run final "config[ 'final_test' ][ 'human_test_depictions' ] = '${test_table}'; config[ 'which_datasets' ] = [ 'cabbage_outside_data_0000000002' ]"
bash "${step}/step_04-apply_yolo___new-final/RUN-workflow.sh" root@somewhere:1001 > "${base}/final.log" 2>&1
final="$( ls -d "${step}"/step_04-apply_yolo___data_01-code_01-settings_*-final 2> /dev/null | head -n 1 )"
check "with the final_test approval, a test recording is applied to, and the final test is scored" bash -c "[ -s '${final}/output/7-output/7-run_log.md' ]"
check "the final test: animals 2 right, 1 false find; the tag a miss and 3 false finds" bash -c "grep -P '^animal\t1\t2\t3\t2\t0.667\t1.000\t' '${final}/output/5-output/5-${manifest}-final_test_summary.tsv' && grep -P '^tag\t1\t1\t3\t0\t0.000\t0.000\tstatus_none_paired' '${final}/output/5-output/5-${manifest}-final_test_summary.tsv'"
check "an overlay of the test image" bash -c "[ -f '${final}/output/5-output/5-${manifest}-final_test_overlays/cabbage_outside_data_0000000002_image_5.png' ]"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
[ "${keep_scratch}" = 1 ] && echo "Scratch folder kept: ${base}" || { chmod -R u+w "${base}"; rm -rf "${base}"; }
[ "${failed}" = 0 ]
