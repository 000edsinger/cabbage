#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: light tests of CABBAGE phase 3 step 1 (filter the depictions) in a scratch project, with a made-up handoff of phase 2 step 4 that holds every case of the rules
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/phase_03-filter_depictions/tests/RUN-test_step_01-filter_depictions.sh          exit 0 only if every check passes; --keep keeps the scratch folder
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
base="$( mktemp -d /tmp/cabbage_phase_03_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}

# --- A scratch project: phase 1's prepared datasets (for the overlays) and a made-up handoff of phase 2 step 4 ---
project="${base}/project"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/human/input/added/outside_data" "${project}/human/input/added/cabbage_inputs/phase_01" "${project}/protocols/current"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/code/phase_03-filter_depictions" "${project}/code/"
cp "${repository_folder}"/protocols/current/CABBAGE_Protocol-version_*.md "${project}/protocols/current/"
echo "a manifest" > "${project}/human/input/added/cabbage_inputs/phase_01/manifest.tsv"
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/import.log" 2>&1
manifest=cabbage_input_0000000001
python3 "${repository_folder}/code/phase_02-segmentation/tests/make_test_handoff.py" "${project}" "${manifest}" "${repository_folder}"
step4_run=step_04-apply_yolo___data_01-code_02-settings_01-a_test
python3 - "${project}" "${manifest}" "${step4_run}" <<'PYTHON'
import os, sys
project, manifest, run = sys.argv[ 1 : ]
handoff = os.path.join( project, 'analysis', 'phase_02-segmentation', 'output_to_input', 'step_04-apply_yolo' )
folder = os.path.join( handoff, manifest )
os.makedirs( folder )
open( os.path.join( handoff, 'handoff.tsv' ), 'w' ).write( 'Dataset_Identifier\tRun_Folder\n%s\t%s\n' % ( manifest, run ) )
copies = os.path.join( 'analysis', 'phase_01-human_input', 'output_to_input', 'step_04-prepare_datasets', manifest, '3-' + manifest + '-prepared_datasets' )
datasets = { 'cabbage_outside_data_0000000001': ( 'a set (2.5K)/images', 'image_set', [ 2, 3, 4 ] ), 'cabbage_outside_data_0000000002': ( 'plain.MOV', 'video', [ 1, 2 ] ) }
with open( os.path.join( folder, '1-' + manifest + '-datasets_to_segment.tsv' ), 'w' ) as output_file:
    output_file.write( '\t'.join( [ 'dataset_identifier', 'added_file_name', 'dataset_kind', 'number_of_images_to_segment', 'first_image', 'last_image', 'width_in_pixels', 'height_in_pixels', 'camera_number',
                                    'expected_individuals', 'interval_between_images_in_seconds', 'interval_status', 'data_quality', 'data_split', 'individuals_set' ] ) + '\n' )
    for identifier, ( name, kind, numbers ) in datasets.items():
        output_file.write( '\t'.join( [ identifier, name, kind, str( len( numbers ) ), str( numbers[ 0 ] ), str( numbers[ -1 ] ), '320', '240', '1', '3', '7', 'nominal', 'high', 'train', 'individuals_set_smith_1' ] ) + '\n' )
with open( os.path.join( folder, '1-' + manifest + '-images_to_segment.tsv' ), 'w' ) as output_file:
    output_file.write( 'dataset_identifier\timage_number\tprepared_file\n' )
    for identifier, ( name, kind, numbers ) in datasets.items():
        for number in numbers:
            path = os.path.join( copies, identifier + '-prepared', identifier + '_image_%d-prepared.jpg' % number ) if kind == 'image_set' else os.path.join( copies, identifier + '-prepared.MOV' )
            output_file.write( '%s\t%d\t%s\n' % ( identifier, number, path ) )
def square( left, top, side ):
    return [ ( left, top ), ( left + side, top ), ( left + side, top + side ), ( left, top + side ) ]
# Each case of the rules: ( image, class, area, outline, confidence ). The median area of the animals of dataset 1 is 1000.
cases = { 'cabbage_outside_data_0000000001': [
    ( 2, 'animal', 1000, square( 10, 10, 30 ), 0.9 ),     # 1: an individual, with one tag -> accepted, individual
    ( 2, 'tag', 50, square( 20, 20, 5 ), 0.8 ),           # 2: its tag -> accepted, belongs to 1
    ( 2, 'animal', 100, square( 100, 10, 10 ), 0.9 ),     # 3: too small (0.1 of the median) -> rejected, size
    ( 2, 'tag', 50, square( 102, 12, 4 ), 0.8 ),          # 4: on 3 -> rejected, on a rejected depiction
    ( 2, 'animal', 2000, square( 150, 10, 60 ), 0.9 ),    # 5: twice the median -> accepted, group
    ( 2, 'tag', 50, square( 160, 20, 5 ), 0.8 ),          # 6: on the group -> accepted
    ( 2, 'tag', 50, square( 190, 50, 5 ), 0.7 ),          # 7: on the group too -> accepted
    ( 2, 'animal', 1000, square( 10, 100, 30 ), 0.9 ),    # 8: an individual with two tags -> rejected, more than one tag
    ( 2, 'tag', 50, square( 15, 105, 5 ), 0.8 ),          # 9: on 8 -> rejected
    ( 2, 'tag', 50, square( 30, 120, 5 ), 0.8 ),          # 10: on 8 -> rejected
    ( 2, 'tag', 50, square( 5, 200, 5 ), 0.8 ),           # 11: on nothing -> rejected, not on an individual
    ( 2, 'animal', 4000, square( 200, 120, 100 ), 0.9 ),  # 12: four times the median -> rejected, size
    ( 3, 'animal', 1000, square( 10, 10, 30 ), 0.9 ), ( 3, 'tag', 50, square( 20, 20, 5 ), 0.8 ),
    ( 3, 'animal', 1000, square( 100, 10, 30 ), 0.9 ), ( 3, 'animal', 1000, square( 200, 10, 30 ), 0.9 ) ],   # image 4: nothing found
  'cabbage_outside_data_0000000002': [ ( 1, 'animal', 900, square( 10, 10, 30 ), 0.9 ), ( 2, 'animal', 900, square( 12, 10, 30 ), 0.9 ) ] }
for identifier, rows in cases.items():
    stem = os.path.join( folder, '4-' + manifest + '-' + identifier )
    with open( stem + '-depictions.tsv', 'w' ) as depictions, open( stem + '-outlines.tsv', 'w' ) as outlines, open( stem + '-images.tsv', 'w' ) as images:
        depictions.write( '\t'.join( [ 'depictions_identifier', 'experiment_identifier', 'dataset_identifier', 'camera_number', 'image_number', 'depiction_number', 'class', 'confidence', 'centroid_x_in_pixels', 'centroid_y_in_pixels',
                                       'area_in_pixels', 'box_left_in_pixels', 'box_top_in_pixels', 'box_right_in_pixels', 'box_bottom_in_pixels', 'number_of_outline_points', 'outline_file_path', 'segmentation_tool_name', 'segmentation_tool_version', 'content_type' ] ) + '\n' )
        outlines.write( 'image_number\tdepiction_number\timage_width_in_pixels\timage_height_in_pixels\tpoints_in_pixels\n' )
        images.write( 'depictions_identifier\texperiment_identifier\tdataset_identifier\tcamera_number\timage_number\tnumber_of_depictions\tnumber_of_animal_depictions\tnumber_of_tag_depictions\n' )
        numbers = {}
        for image, kind, area, points, confidence in rows:
            numbers[ image ] = numbers.get( image, 0 ) + 1
            x, y = sum( p[ 0 ] for p in points ) / 4, sum( p[ 1 ] for p in points ) / 4
            depictions.write( '\t'.join( [ 'depictions_yolo_test', 'test', identifier, '1', str( image ), str( numbers[ image ] ), kind, str( confidence ), '%.2f' % x, '%.2f' % y, str( area ), '0', '0', '1', '1', '4', 'x', 'YOLO', '0', 'status_to_be_determined' ] ) + '\n' )
            outlines.write( '%d\t%d\t320\t240\t%s\n' % ( image, numbers[ image ], ';'.join( '%.2f,%.2f' % point for point in points ) ) )
        for image in datasets[ identifier ][ 2 ]:
            images.write( 'depictions_yolo_test\ttest\t%s\t1\t%d\t%d\t0\t0\n' % ( identifier, image, numbers.get( image, 0 ) ) )
PYTHON
step="${project}/analysis/phase_03-filter_depictions/step_01-filter_depictions"
new_run() {   # $1 = details, $2 = a Python statement on config
    bash "${project}/code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh" phase_03-filter_depictions/step_01-filter_depictions > /dev/null
    bash "${project}/code/cabbage_RUN_tools/RUN-set_run_details.sh" "${step}/step_01-filter_depictions___new-run_details_here" "$1" > /dev/null
    python3 - "${step}/step_01-filter_depictions___new-$1/START_HERE-human_config.yaml" "${manifest}" "${step4_run}" "$2" <<'PYTHON'
import sys, yaml
path, manifest, run, statement = sys.argv[ 1 : ]
config = yaml.safe_load( open( path ) )
config.update( { 'datasets': [ { 'dataset_identifier': manifest } ], 'depictions_from_run': run, 'cores': 2, 'overlays': { 'number_per_dataset': 2, 'width_in_pixels': 320 } } )
exec( statement, { 'config': config } )
yaml.safe_dump( config, open( path, 'w' ) )
PYTHON
}

echo "== 1. Refusals, before any identity"
refused() {   # $1 = what is checked, $2 = details, $3 = statement, $4 = text expected
    new_run "$2" "$3"
    bash "${step}/step_01-filter_depictions___new-$2/RUN-workflow.sh" > "${base}/$2.log" 2>&1
    check "$1" bash -c "grep -q -- '$4' '${base}/$2.log' && [ ! -f '${step}/step_01-filter_depictions___new-$2/run_identity.tsv' ]"
}
refused "depictions from a run that step 4's handoff does not name" other_run "config[ 'depictions_from_run' ] = 'step_04-apply_yolo___data_01-code_01-settings_01-other'" "not from step_04-apply_yolo___data_01-code_01-settings_01-other"
refused "size limits in the wrong order" wrong_order "config[ 'rules' ][ 'group_above_share_of_median_area' ] = 5" "smallest_share_of_median_area < group_above_share_of_median_area"
refused "fewest tags above most tags" fewest_above "config[ 'rules' ][ 'fewest_tags_on_an_individual' ] = 2" "fewest_tags_on_an_individual is a whole number from 0"
refused "a class the depictions do not have" wrong_class "config[ 'individual_class' ] = 'urchin'" "classes other than individual_class and tag_class"

echo "== 2. A run"
new_run kept_groups "config[ 'rules' ][ 'keep_groups' ] = True; config[ 'rules' ][ 'fewest_tags_on_an_individual' ] = 0"
bash "${step}/step_01-filter_depictions___new-kept_groups/RUN-workflow.sh" > "${base}/kept_groups.log" 2>&1
kept="$( ls -d "${step}"/step_01-filter_depictions___data_01-code_01-settings_*-kept_groups 2> /dev/null | head -n 1 )/output/2-output/2-${manifest}-cabbage_outside_data_0000000001-depiction_filter_decisions.tsv"
check "with keep_groups and no fewest tags: the group accepted with both its tags; an individual without a tag accepted" bash -c "awk -F'\t' '\$5==2 && \$6==5 { print \$8, \$10 }' '${kept}' | grep -qx 'accepted group' && [ \$( awk -F'\t' '\$5==2 && \$11==5 && \$8==\"accepted\"' '${kept}' | wc -l ) = 2 ] && awk -F'\t' '\$5==3 && \$6==3 { print \$8 }' '${kept}' | grep -qx accepted"
new_run first "pass"
bash "${step}/step_01-filter_depictions___new-first/RUN-workflow.sh" > "${base}/first.log" 2>&1
first_exit=$?
run="$( ls -d "${step}"/step_01-filter_depictions___data_01-code_01-settings_*-first 2> /dev/null | head -n 1 )"
decisions="${run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000001-depiction_filter_decisions.tsv"
row() { awk -F'\t' -v image="$1" -v number="$2" '$5==image && $6==number { print $8, $9, $10, $11, $12 }' "${decisions}"; }
export -f row; export decisions
check "the run succeeds" bash -c "[ ${first_exit} = 0 ] && [ -s '${run}/output/4-output/4-run_log.md' ]"
check "every depiction has one row (16 of dataset 1)" bash -c "[ \$( tail -n +2 '${decisions}' | wc -l ) = 16 ]"
check "an individual with one tag: accepted, individual; its tag accepted and linked to it" bash -c "[ \"\$( row 2 1 )\" = 'accepted status_not_applicable individual status_not_applicable python_rule' ] && [ \"\$( row 2 2 )\" = 'accepted status_not_applicable status_not_applicable 1 python_rule' ]"
check "too small: rejected for its size; the tag on it rejected, still naming it" bash -c "[ \"\$( row 2 3 )\" = 'rejected size_outside_allowed_range not_determined status_not_applicable python_rule' ] && [ \"\$( row 2 4 )\" = 'rejected on_a_rejected_depiction status_not_applicable 3 python_rule' ]"
check "twice the median: a group, rejected (group_of_individuals), and its tags with it" bash -c "[ \"\$( row 2 5 )\" = 'rejected group_of_individuals group status_not_applicable python_rule' ] && row 2 6 | grep -q '^rejected on_a_rejected_depiction .* 5 python_rule' && row 2 7 | grep -q '^rejected on_a_rejected_depiction .* 5 python_rule'"
check "an individual without a tag: rejected (no_tag)" bash -c "awk -F'\t' '\$5==3 && \$6==3 { print \$8, \$9 }' '${decisions}' | grep -qx 'rejected no_tag'"
check "an individual with two tags: rejected (more_than_one_tag), and its tags with it" bash -c "row 2 8 | grep -q '^rejected more_than_one_tag not_determined' && row 2 9 | grep -q '^rejected on_a_rejected_depiction .* 8 python_rule' && row 2 10 | grep -q '^rejected on_a_rejected_depiction'"
check "a tag on nothing: rejected, not_on_an_individual; four times the median: rejected for its size" bash -c "row 2 11 | grep -q '^rejected not_on_an_individual' && row 2 12 | grep -q '^rejected size_outside_allowed_range'"
check "the images table: image 2 has 1 individual, 0 groups, 1 tag, 10 rejected; image 4, with nothing, is there" bash -c "awk -F'\t' '\$2==2{print \$3,\$4,\$5,\$6}' '${run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000001-images.tsv' | grep -qx '1 0 1 10' && awk -F'\t' '\$2==4{print \$3,\$4,\$5,\$6}' '${run}/output/2-output/2-${manifest}-cabbage_outside_data_0000000001-images.tsv' | grep -qx '0 0 0 0'"
check "the summary: the median area 1000, and the counts of each reason" bash -c "grep -P '^cabbage_outside_data_0000000001\t3\t16\t1000\t' '${run}/output/2-output/2-${manifest}-filter_summary.tsv' | cut -f 8-13 | grep -qx '2	1	1	2	1	5'"
check "values are lowercase and in the vocabulary" bash -c "for value in \$( tail -n +2 '${decisions}' | cut -f 8,9,10,12 | tr '\t' '\n' | sort -u | grep -v status_not_applicable ); do grep -qP \"^\${value}\t\" '${repository_folder}/vocabulary/cabbage_terms.tsv' || exit 1; done"
check "a plot per dataset and the overlays" bash -c "[ \$( ls '${run}/output/3-output/3-${manifest}-accepted_count_plots' | wc -l ) = 2 ] && [ \$( ls '${run}/output/3-output/3-${manifest}-overlays' | wc -l ) = 4 ]"
check "the handoff has the decisions and the run log" bash -c "[ -e '${project}/analysis/phase_03-filter_depictions/output_to_input/step_01-filter_depictions/${manifest}/2-${manifest}-cabbage_outside_data_0000000002-depiction_filter_decisions.tsv' ] && [ -e '${project}/analysis/phase_03-filter_depictions/output_to_input/step_01-filter_depictions/${manifest}/4-run_log.md' ]"
check "the run log has the rules, the decisions and the evaluation points, last" bash -c "grep -q 'group_above_share_of_median_area 1.6' '${run}/output/4-output/4-run_log.md' && [ \"\$( grep '^## ' '${run}/output/4-output/4-run_log.md' | tail -n 1 )\" = '## Evaluation points (for the human)' ]"
check "a finished run is not run again" bash -c "bash '${run}/RUN-workflow.sh' | grep -q 'is not run again'"

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
[ "${keep_scratch}" = 1 ] && echo "Scratch folder kept: ${base}" || { chmod -R u+w "${base}"; rm -rf "${base}"; }
[ "${failed}" = 0 ]
