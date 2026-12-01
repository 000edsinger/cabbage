#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 December 1 | Purpose: light tests of CABBAGE phase 4 step 1 (track by position) in a scratch project, with made-up handoffs of phase 2 step 4 and phase 3 that hold every case of the linking
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_04-track_depictions/tests/RUN-test_step_01-track_by_position.sh          exit 0 only if every check passes; --keep keeps the scratch folder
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
base="$( mktemp -d /tmp/cabbage_phase_04_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}

project="${base}/project"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/human/input/added/outside_data" "${project}/human/input/added/cabbage_inputs/phase_01" "${project}/protocols/current"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/code/phase_04-track_depictions" "${project}/code/"
cp "${repository_folder}"/protocols/current/CABBAGE_Protocol-version_*.md "${project}/protocols/current/"
echo "a manifest" > "${project}/human/input/added/cabbage_inputs/phase_01/manifest.tsv"
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/import.log" 2>&1
manifest=cabbage_input_0000000001
python3 "${repository_folder}/code/phase_02-segmentation/tests/make_test_handoff.py" "${project}" "${manifest}" "${repository_folder}"
phase3_run=step_01-filter_depictions___data_01-code_02-settings_01-a_test
python3 - "${project}" "${manifest}" "${phase3_run}" <<'PYTHON'
import math, os, sys
project, manifest, run = sys.argv[ 1 : ]
step4 = os.path.join( project, 'analysis', 'phase_02-segmentation', 'output_to_input', 'step_04-apply_yolo', manifest )
phase3 = os.path.join( project, 'analysis', 'phase_03-filter_depictions', 'output_to_input', 'step_01-filter_depictions' )
os.makedirs( step4 ); os.makedirs( os.path.join( phase3, manifest ) )
open( os.path.join( phase3, 'handoff.tsv' ), 'w' ).write( 'Dataset_Identifier\tRun_Folder\n%s\t%s\n' % ( manifest, run ) )
copies = os.path.join( 'analysis', 'phase_01-human_input', 'output_to_input', 'step_04-prepare_datasets', manifest, '3-' + manifest + '-prepared_datasets' )
datasets = { 'cabbage_outside_data_0000000001': ( 'a set (2.5K)/images', 'image_set', list( range( 2, 9 ) ) ), 'cabbage_outside_data_0000000002': ( 'plain.MOV', 'video', [ 1, 2 ] ) }
with open( os.path.join( step4, '1-' + manifest + '-datasets_to_segment.tsv' ), 'w' ) as output_file:
    output_file.write( '\t'.join( [ 'dataset_identifier', 'added_file_name', 'dataset_kind', 'number_of_images_to_segment', 'first_image', 'last_image', 'width_in_pixels', 'height_in_pixels', 'camera_number',
                                    'expected_individuals', 'interval_between_images_in_seconds', 'interval_status', 'data_quality', 'data_split', 'individuals_set' ] ) + '\n' )
    for identifier, ( name, kind, numbers ) in datasets.items():
        output_file.write( '\t'.join( [ identifier, name, kind, str( len( numbers ) ), str( numbers[ 0 ] ), str( numbers[ -1 ] ), '320', '240', '1', '3', '7', 'nominal', 'high', 'train', 'individuals_set_smith_1' ] ) + '\n' )
with open( os.path.join( step4, '1-' + manifest + '-images_to_segment.tsv' ), 'w' ) as output_file:
    output_file.write( 'dataset_identifier\timage_number\tprepared_file\n' )
    for identifier, ( name, kind, numbers ) in datasets.items():
        for number in numbers:
            path = os.path.join( copies, identifier + '-prepared', identifier + '_image_%d-prepared.jpg' % number ) if kind == 'image_set' else os.path.join( copies, identifier + '-prepared.MOV' )
            output_file.write( '%s\t%d\t%s\n' % ( identifier, number, path ) )
area = math.pi * 20 ** 2   # radius 20: a link of at most 0.5 radii is 10 pixels
# ( image, x, y, accepted ). Dataset 1, images 2 to 8, longest gap set to 2 in the test:
#   A at (50, 50) moving 1 pixel an image, in every image                                     -> one track
#   B at (150, 50), in images 2, 3, then 6, 7, 8 (2 images skipped)                          -> one track, a gap of 2
#   C at (250, 50), in image 2, then 6 (3 images skipped)                                    -> two tracks
#   D at (50, 150) in images 2 to 4, then at (70, 150) in 5 (a jump of 20 pixels: 1 radius)   -> two tracks
#   E at (150, 150), rejected by phase 3 in every image                                      -> not tracked
#   F at (240, 150) and G at (247, 150), 7 pixels apart, in images 2 and 3; in 3 both moved 3 pixels right: each stays on its own track
cases = []
for image in range( 2, 9 ):
    cases.append( ( image, 50 + image, 50, True ) )
    if image in ( 2, 3, 6, 7, 8 ): cases.append( ( image, 150, 50, True ) )
    if image in ( 2, 6 ): cases.append( ( image, 250, 50, True ) )
    if image in ( 2, 3, 4 ): cases.append( ( image, 50, 150, True ) )
    if image == 5: cases.append( ( image, 70, 150, True ) )
    cases.append( ( image, 150, 150, False ) )
    if image == 2: cases += [ ( 2, 240, 150, True ), ( 2, 247, 150, True ) ]
    if image == 3: cases += [ ( 3, 243, 150, True ), ( 3, 250, 150, True ) ]
for identifier, rows in ( ( 'cabbage_outside_data_0000000001', cases ), ( 'cabbage_outside_data_0000000002', [ ( 1, 60, 60, True ), ( 2, 61, 60, True ) ] ) ):
    with open( os.path.join( step4, '4-' + manifest + '-' + identifier + '-depictions.tsv' ), 'w' ) as depictions, open( os.path.join( phase3, manifest, '2-' + manifest + '-' + identifier + '-depiction_filter_decisions.tsv' ), 'w' ) as decisions:
        depictions.write( '\t'.join( [ 'depictions_identifier', 'experiment_identifier', 'dataset_identifier', 'camera_number', 'image_number', 'depiction_number', 'class', 'confidence', 'centroid_x_in_pixels', 'centroid_y_in_pixels', 'area_in_pixels' ] ) + '\n' )
        decisions.write( '\t'.join( [ 'depictions_identifier', 'experiment_identifier', 'dataset_identifier', 'camera_number', 'image_number', 'depiction_number', 'class', 'decision', 'rejection_reason', 'content_type', 'belongs_to_depiction_number', 'decided_by' ] ) + '\n' )
        numbers = {}
        for image, x, y, accepted in rows:
            numbers[ image ] = numbers.get( image, 0 ) + 1
            depictions.write( '\t'.join( [ 'depictions_yolo_test', 'test', identifier, '1', str( image ), str( numbers[ image ] ), 'animal', '0.9', str( x ), str( y ), '%.1f' % area ] ) + '\n' )
            decisions.write( '\t'.join( [ 'depictions_yolo_test', 'test', identifier, '1', str( image ), str( numbers[ image ] ), 'animal', 'accepted' if accepted else 'rejected', 'status_not_applicable' if accepted else 'no_tag', 'individual' if accepted else 'not_determined', 'status_not_applicable', 'python_rule' ] ) + '\n' )
PYTHON
step="${project}/analysis/phase_04-track_depictions/step_01-track_by_position"
new_run() {   # $1 = details, $2 = a Python statement on config
    bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_04-track_depictions/step_01-track_by_position > /dev/null
    bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_01-track_by_position___new-run_details_here" "$1" > /dev/null
    python3 - "${step}/step_01-track_by_position___new-$1/START_HERE-human_config.yaml" "${manifest}" "${phase3_run}" "$2" <<'PYTHON'
import sys, yaml
path, manifest, run, statement = sys.argv[ 1 : ]
config = yaml.safe_load( open( path ) )
config.update( { 'datasets': [ { 'dataset_identifier': manifest } ], 'decisions_from_run': run, 'cores': 2, 'overlays': { 'width_in_pixels': 320 } } )
config[ 'linking' ][ 'longest_gap_in_images' ] = 2
exec( statement, { 'config': config } )
yaml.safe_dump( config, open( path, 'w' ) )
PYTHON
}

echo "== 1. Refusals, before any identity"
refused() {   # $1 = what is checked, $2 = details, $3 = statement, $4 = text expected
    new_run "$2" "$3"
    bash "${step}/step_01-track_by_position___new-$2/RUN-workflow.sh" > "${base}/$2.log" 2>&1
    check "$1" bash -c "grep -q -- '$4' '${base}/$2.log' && [ ! -f '${step}/step_01-track_by_position___new-$2/run_identity.tsv' ]"
}
refused "decisions from a run that phase 3's handoff does not name" other_run "config[ 'decisions_from_run' ] = 'step_01-filter_depictions___data_01-code_01-settings_01-other'" "not from step_01-filter_depictions___data_01-code_01-settings_01-other"
refused "a link distance that is not a number above 0" bad_distance "config[ 'linking' ][ 'farthest_link_in_radii' ] = 0" "farthest_link_in_radii is a number above 0"

echo "== 2. A run"
new_run first "pass"
bash "${step}/step_01-track_by_position___new-first/RUN-workflow.sh" > "${base}/first.log" 2>&1
first_exit=$?
run="$( ls -d "${step}"/step_01-track_by_position___data_01-code_01-settings_*-first 2> /dev/null | head -n 1 )"
linked="${run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000001-depiction_tracks.tsv"
tracks="${run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000001-tracks.tsv"
export linked tracks
track_of() { python3 - "${linked}" "$1" "$2" "${run}" <<'PYTHON'
import sys
linked, image, x, run = sys.argv[ 1 : ]
import glob
depictions = glob.glob( run + '/../../../phase_02-segmentation/output_to_input/step_04-apply_yolo/*/4-*0000000001-depictions.tsv' )[ 0 ]
number = [ line.split( '\t' )[ 5 ] for line in open( depictions ).read().splitlines()[ 1 : ] if line.split( '\t' )[ 4 ] == image and line.split( '\t' )[ 8 ] == x ][ 0 ]
print( [ line.split( '\t' )[ 6 ] for line in open( linked ).read().splitlines()[ 1 : ] if line.split( '\t' )[ 4 ] == image and line.split( '\t' )[ 5 ] == number ][ 0 ] )
PYTHON
}
export -f track_of; export run
check "the run succeeds" bash -c "[ ${first_exit} = 0 ] && [ -s '${run}/output/4-output/4-run_log.md' ]"
check "only accepted depictions are tracked (E, rejected, is not)" bash -c "[ \$( tail -n +2 '${linked}' | wc -l ) = 22 ]"
check "A, moving 1 pixel an image: one track over all 7 images" bash -c "[ \"\$( track_of 2 52 )\" = \"\$( track_of 8 58 )\" ] && grep -P \"^cabbage_outside_data_0000000001\t\$( track_of 2 52 )\t2\t8\t7\t7\t0\t0\$\" '${tracks}'"
check "B, 2 images skipped: one track, with a gap of 2" bash -c "[ \"\$( track_of 2 150 )\" = \"\$( track_of 8 150 )\" ] && grep -P \"^cabbage_outside_data_0000000001\t\$( track_of 2 150 )\t2\t8\t5\t7\t1\t2\$\" '${tracks}'"
check "C, 3 images skipped (more than the longest gap): two tracks" bash -c "[ \"\$( track_of 2 250 )\" != \"\$( track_of 6 250 )\" ]"
check "D, a jump of 1 radius (more than 0.5): two tracks" bash -c "[ \"\$( track_of 4 50 )\" != \"\$( track_of 5 70 )\" ]"
check "F and G, close together, each stays on its own track (nearest pairs first)" bash -c "[ \"\$( track_of 2 240 )\" = \"\$( track_of 3 243 )\" ] && [ \"\$( track_of 2 247 )\" = \"\$( track_of 3 250 )\" ]"
check "the summary: 8 tracks in dataset 1 (A, B, C twice, D twice, F, G)" bash -c "grep -P '^cabbage_outside_data_0000000001\t7\t22\t8\t' '${run}/output/2-output/2-${manifest}-track_summary.tsv'"
check "pictures: tracks as lines and paths, per dataset" bash -c "[ \$( ls '${run}/output/3-output/3-${manifest}-track_pictures' | wc -l ) = 4 ]"
check "the handoff has the tracks and the run log" bash -c "[ -e '${project}/analysis/phase_04-track_depictions/output_to_input/step_01-track_by_position/${manifest}/2-${manifest}-cabbage_outside_data_0000000002-tracks.tsv' ] && [ -e '${project}/analysis/phase_04-track_depictions/output_to_input/step_01-track_by_position/${manifest}/4-run_log.md' ]"
check "the run log names D65 and the linking, and ends with the evaluation points" bash -c "grep -q 'D65' '${run}/output/4-output/4-run_log.md' && grep -q 'farthest_link_in_radii 0.5' '${run}/output/4-output/4-run_log.md' && [ \"\$( grep '^## ' '${run}/output/4-output/4-run_log.md' | tail -n 1 )\" = '## Evaluation points (for the human)' ]"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
[ "${keep_scratch}" = 1 ] && echo "Scratch folder kept: ${base}" || { chmod -R u+w "${base}"; rm -rf "${base}"; }
[ "${failed}" = 0 ]
