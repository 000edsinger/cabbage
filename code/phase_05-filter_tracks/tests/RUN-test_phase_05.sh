#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 December 1 | Purpose: light tests of CABBAGE phase 5 (step 1, join the tracks; step 2, filter them) in a scratch project, with made-up handoffs of phase 2 step 4 and phase 4 that hold every case
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_05-filter_tracks/tests/RUN-test_phase_05.sh          exit 0 only if every check passes; --keep keeps the scratch folder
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
base="$( mktemp -d /tmp/cabbage_phase_05_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}

project="${base}/project"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/human/input/added/outside_data" "${project}/human/input/added/cabbage_inputs/phase_01" "${project}/protocols/current"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/code/phase_05-filter_tracks" "${project}/code/"
cp "${repository_folder}"/protocols/current/CABBAGE_Protocol-version_*.md "${project}/protocols/current/"
echo "a manifest" > "${project}/human/input/added/cabbage_inputs/phase_01/manifest.tsv"
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/import.log" 2>&1
manifest=cabbage_input_0000000001
python3 "${repository_folder}/code/phase_02-segmentation/tests/make_test_handoff.py" "${project}" "${manifest}" "${repository_folder}"
phase4_run=step_01-track_by_position___data_01-code_01-settings_01-a_test
python3 - "${project}" "${manifest}" "${phase4_run}" <<'PYTHON'
import math, os, sys
project, manifest, run = sys.argv[ 1 : ]
step4 = os.path.join( project, 'analysis', 'phase_02-segmentation', 'output_to_input', 'step_04-apply_yolo', manifest )
phase4 = os.path.join( project, 'analysis', 'phase_04-track_depictions', 'output_to_input', 'step_01-track_by_position' )
os.makedirs( step4 ); os.makedirs( os.path.join( phase4, manifest ) )
open( os.path.join( phase4, 'handoff.tsv' ), 'w' ).write( 'Dataset_Identifier\tRun_Folder\n%s\t%s\n' % ( manifest, run ) )
copies = os.path.join( 'analysis', 'phase_01-human_input', 'output_to_input', 'step_04-prepare_datasets', manifest, '3-' + manifest + '-prepared_datasets' )
datasets = { 'cabbage_outside_data_0000000001': ( 'a set (2.5K)/images', 'image_set', list( range( 2, 9 ) ) ), 'cabbage_outside_data_0000000002': ( 'plain.MOV', 'video', list( range( 1, 13 ) ) ) }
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
area = math.pi * 20 ** 2   # radius 20: a join of at most 0.5 radii is 10 pixels
# Pieces (phase 4's tracks) of dataset 2 (images 1 to 12); the test sets the longest join gap to 3 images and the shortest track to 5:
#   1: images 1-4 at (50, 50); 2: images 7-12 at (51, 50)        -> joined (2 images skipped, 1 pixel): one track of 10 images, accepted
#   3: images 1-3 at (150, 50); 4: images 8-9 at (150, 50)       -> not joined (4 images skipped)
#   5: images 1-3 at (250, 50); 6: image 5 at (280, 50)          -> not joined (1.5 radii)
#   7: images 1-4 at (50, 150); 8: images 6-7 at (52, 150); 9: images 6-8 at (56, 150)  -> 7 joined to 8, the nearer; 9 alone
pieces = [ ( 1, range( 1, 5 ), 50, 50 ), ( 2, range( 7, 13 ), 51, 50 ), ( 3, range( 1, 4 ), 150, 50 ), ( 4, range( 8, 10 ), 150, 50 ), ( 5, range( 1, 4 ), 250, 50 ), ( 6, range( 5, 6 ), 280, 50 ),
           ( 7, range( 1, 5 ), 50, 150 ), ( 8, range( 6, 8 ), 52, 150 ), ( 9, range( 6, 9 ), 56, 150 ) ]
for identifier, rows in ( ( 'cabbage_outside_data_0000000002', pieces ), ( 'cabbage_outside_data_0000000001', [ ( 1, range( 2, 9 ), 60, 60 ) ] ) ):
    with open( os.path.join( step4, '4-' + manifest + '-' + identifier + '-depictions.tsv' ), 'w' ) as depictions, open( os.path.join( phase4, manifest, '2-' + manifest + '-' + identifier + '-depiction_tracks.tsv' ), 'w' ) as tracks:
        depictions.write( '\t'.join( [ 'depictions_identifier', 'experiment_identifier', 'dataset_identifier', 'camera_number', 'image_number', 'depiction_number', 'class', 'confidence', 'centroid_x_in_pixels', 'centroid_y_in_pixels', 'area_in_pixels' ] ) + '\n' )
        tracks.write( '\t'.join( [ 'depictions_identifier', 'experiment_identifier', 'dataset_identifier', 'camera_number', 'image_number', 'depiction_number', 'track_number', 'link_distance_in_radii', 'images_skipped_before', 'linked_by' ] ) + '\n' )
        numbers = {}
        for track, images, x, y in rows:
            for image in images:
                numbers[ image ] = numbers.get( image, 0 ) + 1
                depictions.write( '\t'.join( [ 'depictions_yolo_test', 'test', identifier, '1', str( image ), str( numbers[ image ] ), 'animal', '0.9', str( x ), str( y ), '%.1f' % area ] ) + '\n' )
                tracks.write( '\t'.join( [ 'depictions_yolo_test', 'test', identifier, '1', str( image ), str( numbers[ image ] ), str( track ), '0', '0', 'python_rule' ] ) + '\n' )
PYTHON
phase="${project}/analysis/phase_05-filter_tracks"
new_run() {   # $1 = step, $2 = details, $3 = the run it reads (key), $4 = its value, $5 = a Python statement on config
    bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" "phase_05-filter_tracks/$1" > /dev/null
    bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${phase}/$1/$1___new-run_details_here" "$2" > /dev/null
    python3 - "${phase}/$1/$1___new-$2/START_HERE-human_config.yaml" "${manifest}" "$3" "$4" "$5" <<'PYTHON'
import sys, yaml
path, manifest, key, run, statement = sys.argv[ 1 : ]
config = yaml.safe_load( open( path ) )
config.update( { 'datasets': [ { 'dataset_identifier': manifest } ], key: run, 'cores': 2, 'overlays': { 'width_in_pixels': 320 } } )
exec( statement, { 'config': config } )
yaml.safe_dump( config, open( path, 'w' ) )
PYTHON
}

echo "== 1. Step 1: join the tracks"
new_run step_01-join_tracks other_run tracks_from_run step_01-track_by_position___data_01-code_01-settings_01-other "pass"
bash "${phase}/step_01-join_tracks/step_01-join_tracks___new-other_run/RUN-workflow.sh" > "${base}/other_run.log" 2>&1
check "tracks from a run that phase 4's handoff does not name are refused, before any identity" bash -c "grep -q 'not from step_01-track_by_position___data_01-code_01-settings_01-other' '${base}/other_run.log' && [ ! -f '${phase}/step_01-join_tracks/step_01-join_tracks___new-other_run/run_identity.tsv' ]"
new_run step_01-join_tracks joining tracks_from_run "${phase4_run}" "config[ 'joining' ][ 'longest_join_gap_in_images' ] = 3"
bash "${phase}/step_01-join_tracks/step_01-join_tracks___new-joining/RUN-workflow.sh" > "${base}/joining.log" 2>&1
join_exit=$?
join_run="$( ls -d "${phase}"/step_01-join_tracks/step_01-join_tracks___data_01-code_01-settings_*-joining 2> /dev/null | head -n 1 )"
joins="${join_run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000002-track_joins.tsv"
joined_of() { awk -F'\t' -v piece="$1" '$4==piece { print $2 }' "${joins}"; }
export -f joined_of; export joins
check "the run succeeds" bash -c "[ ${join_exit} = 0 ] && [ -s '${join_run}/output/4-output/4-run_log.md' ]"
check "pieces 1 and 2 (2 images skipped, 1 pixel apart) are one joined track, with the join's distance and gap" bash -c "[ \"\$( joined_of 1 )\" = \"\$( joined_of 2 )\" ] && awk -F'\t' '\$4==2 { print \$3, \$8, \$9 }' '${joins}' | grep -qx '2 0.0500 2'"
check "pieces 3 and 4 (4 images skipped, more than 3) are not joined" bash -c "[ \"\$( joined_of 3 )\" != \"\$( joined_of 4 )\" ]"
check "pieces 5 and 6 (1.5 radii apart) are not joined" bash -c "[ \"\$( joined_of 5 )\" != \"\$( joined_of 6 )\" ]"
check "piece 7 is joined to the nearer of two starts (8), not to 9" bash -c "[ \"\$( joined_of 7 )\" = \"\$( joined_of 8 )\" ] && [ \"\$( joined_of 7 )\" != \"\$( joined_of 9 )\" ]"
check "7 joined tracks of 9 pieces (2 joins); every depiction carries its joined track" bash -c "[ \$( tail -n +2 '${join_run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000002-joined_tracks.tsv' | wc -l ) = 7 ] && [ \$( tail -n +2 '${join_run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000002-depiction_joined_tracks.tsv' | wc -l ) = 28 ]"
check "pictures per dataset, and the handoff" bash -c "[ \$( ls '${join_run}/output/3-output/3-${manifest}-joined_track_pictures' | wc -l ) = 4 ] && [ -e '${phase}/output_to_input/step_01-join_tracks/${manifest}/2-${manifest}-cabbage_outside_data_0000000002-joined_tracks.tsv' ]"

echo "== 2. Step 2: filter the tracks"
new_run step_02-filter_tracks filtering joins_from_run "$( basename "${join_run}" )" "config[ 'rules' ][ 'shortest_track_in_images' ] = 5"
bash "${phase}/step_02-filter_tracks/step_02-filter_tracks___new-filtering/RUN-workflow.sh" > "${base}/filtering.log" 2>&1
filter_exit=$?
filter_run="$( ls -d "${phase}"/step_02-filter_tracks/step_02-filter_tracks___data_01-code_01-settings_*-filtering 2> /dev/null | head -n 1 )"
decisions="${filter_run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000002-track_filter_decisions.tsv"
check "the run succeeds" bash -c "[ ${filter_exit} = 0 ] && [ -s '${filter_run}/output/4-output/4-run_log.md' ]"
check "the joined track of pieces 1 and 2 (10 images) is accepted; the joined 7 and 8 (6 images) too" bash -c "awk -F'\t' -v t=\"\$( joined_of 1 )\" '\$2==t { print \$5, \$6 }' '${decisions}' | grep -qx '10 accepted' && awk -F'\t' -v t=\"\$( joined_of 7 )\" '\$2==t { print \$5, \$6 }' '${decisions}' | grep -qx '6 accepted'"
check "the shorter ones are rejected: track_shorter_than_allowed" bash -c "[ \$( grep -c 'rejected	track_shorter_than_allowed	python_rule' '${decisions}' ) = 5 ]"
check "the depictions of the accepted tracks only (10 and 6)" bash -c "[ \$( tail -n +2 '${filter_run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000002-accepted_track_depictions.tsv' | wc -l ) = 16 ]"
check "values are lowercase and in the vocabulary" bash -c "for value in \$( tail -n +2 '${decisions}' | cut -f 6,7,8 | tr '\t' '\n' | sort -u | grep -v status_not_applicable ); do grep -qP \"^\${value}\t\" '${repository_folder}/vocabulary/cabbage_terms.tsv' || exit 1; done"
check "pictures, the handoff, and the evaluation points last in the run log" bash -c "[ \$( ls '${filter_run}/output/3-output/3-${manifest}-accepted_track_pictures' | wc -l ) = 4 ] && [ -e '${phase}/output_to_input/step_02-filter_tracks/${manifest}/2-${manifest}-cabbage_outside_data_0000000002-accepted_track_depictions.tsv' ] && [ \"\$( grep '^## ' '${filter_run}/output/4-output/4-run_log.md' | tail -n 1 )\" = '## Evaluation points (for the human)' ]"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
[ "${keep_scratch}" = 1 ] && echo "Scratch folder kept: ${base}" || { chmod -R u+w "${base}"; rm -rf "${base}"; }
[ "${failed}" = 0 ]
