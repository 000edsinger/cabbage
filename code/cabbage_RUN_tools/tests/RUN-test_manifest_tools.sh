#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: tests of RUN-fill_in_manifest.sh, RUN-carry_over_selection.sh (2026-11-26) and RUN-add_human_input.sh in a scratch project
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/cabbage_RUN_tools/tests/RUN-test_manifest_tools.sh          exit 0 only if every check passes; --keep keeps the scratch folder
set -u
repository_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../../.." && pwd )"
keep_scratch=0
[ "${1:-}" = "--keep" ] && keep_scratch=1
if ! command -v snakemake > /dev/null 2>&1; then
    conda_base="$( conda info --base 2> /dev/null || echo "${HOME}/miniforge3" )"
    # shellcheck disable=SC1091
    set +u; source "${conda_base}/etc/profile.d/conda.sh"; conda activate movement_primitives_ethogram; set -u
fi
base="$( mktemp -d /tmp/cabbage_manifest_tools_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}
project="${base}/project"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/code/phase_01-human_input" "${project}/human/input/added/outside_data" "${project}/human/input/added/cabbage_inputs/phase_01" "${project}/human/input/added/cabbage_inputs/phase_02"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
cp -r "${repository_folder}/code/phase_01-human_input/step_02-describe_datasets" "${repository_folder}/code/phase_01-human_input/step_03-verify_datasets" "${project}/code/phase_01-human_input/"
for name in a b c; do echo "${name}" > "${project}/human/input/added/outside_data/${name}.MOV"; done
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/import.log" 2>&1
phase_01="${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_01"
mkdir -p "${phase_01}" "${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_02"
fill_in() { bash "${project}/code/cabbage_RUN_tools/RUN-fill_in_manifest.sh" "$@"; }
add() { bash "${project}/code/cabbage_RUN_tools/RUN-add_human_input.sh" "$@"; }

echo "== RUN-carry_over_selection.sh"
carry() { bash "${project}/code/cabbage_RUN_tools/RUN-carry_over_selection.sh" "$@"; }
selection="${phase_01}/cabbage-phase_01-human_dataset_selection-import_20260101_000000-updated_00.tsv"
printf 'Added_Path (where)\tHuman Input Required: Include (Yes or No)\nadded/outside_data/a.MOV\tNo\nadded/outside_data/b.MOV\tNo\nadded/outside_data/c.MOV\tNo\n' > "${selection}"
printf 'Added_Path (old)\tHuman Input Required: Include (old)\r\nadded/outside_data/a.MOV\t" Yes"\r\nadded/outside_data/c.MOV\tYes\r\nadded/outside_data/b.MOV\tNo\r\n' > "${base}/earlier.tsv"
carry "${selection}" "${base}/earlier.tsv" > "${base}/carry.log" 2>&1
carried="${phase_01}/cabbage-phase_01-human_dataset_selection-import_20260101_000000-updated_01.tsv"
check "the earlier Yes rows are carried over by path into the next version, with a record of each" bash -c "[ \"\$( awk -F'\t' 'NR>1{print \$2}' '${carried}' | tr '\n' ' ' )\" = 'Yes No Yes ' ] && [ \$( tail -n +3 '${carried%.tsv}-record.tsv' | wc -l ) = 2 ] && grep -q SHA-256 '${carried%.tsv}-record.tsv'"
printf 'Added_Path\tInclude\nadded/outside_data/z.MOV\tYes\n' > "${base}/missing.tsv"
check "a path chosen earlier and missing from the new list stops it, writing nothing" bash -c "! bash '${project}/code/cabbage_RUN_tools/RUN-carry_over_selection.sh' '${selection}' '${base}/missing.tsv' && [ ! -e '${phase_01}/cabbage-phase_01-human_dataset_selection-import_20260101_000000-updated_02.tsv' ]"
printf 'Identifier\tRotation\ncabbage_outside_data_0000000001\t90\n' > "${base}/not_a_selection.tsv"
check "a table that is not a selection list is refused" bash -c "bash '${project}/code/cabbage_RUN_tools/RUN-carry_over_selection.sh' '${selection}' '${base}/not_a_selection.tsv' 2>&1 | grep -q 'Not a selection list'"

echo "== 1. RUN-fill_in_manifest.sh"
manifest="${phase_01}/m-human_manifest_template-selection_cabbage_input_0000000002-updated_00.tsv"
{ printf 'Added_File_Name (the name)\tAdded_Path (where)\tHuman Input Required: Include (Yes or No)\tHuman Input Required: Rotation (degrees)\tHuman Input Optional: Quality (by eye)\tIdentifier (its own)\tFact (found)\n'
  printf 'a.MOV\tp/a.MOV\tYes\t\t\tcabbage_outside_data_0000000001\t1\nb.MOV\tp/b.MOV\tYes\t90\t\tcabbage_outside_data_0000000002\t2\nc.MOV\tp/c.MOV\tYes\t\t\tcabbage_outside_data_0000000003\t3\n'; } > "${manifest}"
old="${base}/old.tsv"
printf 'Identifier\tAdded_File_Name\tHuman Input Required: Rotation (old text)\tFact\tGone\r\ncabbage_outside_data_0000000001\ta.MOV\t180\t1\tx\r\ncabbage_outside_data_0000000002\tb.MOV\t270\t22\t\r\ncabbage_outside_data_0000000009\tz.MOV\t0\t9\t\r\n' > "${old}"
quality="${base}/quality.tsv"
printf 'Added_File_Name\tQuality\na.MOV\tHigh\nb.MOV\t"Low"\nc.MOV\t\n' > "${quality}"
before="$( sha256sum "${manifest}" )"
fill_in "${manifest}" "${old}" "${quality}" > "${base}/fill.log" 2>&1
check "it succeeds, and writes the next version and its record" bash -c "[ -s '${manifest/updated_00/updated_01}' ] && [ -s '${manifest/updated_00.tsv/updated_01-record.tsv}' ]"
check "values are carried by identifier and by name, through other header texts, Windows line endings and quotes" bash -c "[ \"\$( cut -f3-5 '${manifest/updated_00/updated_01}' | tail -n +2 | tr '\t\n' ',;' )\" = 'Yes,180,High;Yes,270,Low;Yes,,;' ]"
check "the manifest it started from is as it was, and the facts and headers are the manifest's own" bash -c "[ \"${before}\" = \"\$( sha256sum '${manifest}' )\" ] && [ \"\$( head -1 '${manifest}' )\" = \"\$( head -1 '${manifest/updated_00/updated_01}' )\" ] && [ \"\$( cut -f6-7 '${manifest}' )\" = \"\$( cut -f6-7 '${manifest/updated_00/updated_01}' )\" ]"
check "it says what it changed, the other fact, the row and the column it did not use, and the dataset without a row" bash -c "grep -q 'changed: b.MOV, Rotation: \"90\" to \"270\"' '${base}/fill.log' && grep -q 'another fact.*Fact: \"22\", manifest \"2\"' '${base}/fill.log' && grep -q 'not in the manifest, not used: z.MOV' '${base}/fill.log' && grep -q 'does not have, not used: Gone' '${base}/fill.log' && grep -q 'has no row for 1 of' '${base}/fill.log'"
check "the record has every cell, with the checksum of its table" bash -c "[ \$( grep -c \$'\tcabbage_outside_data_' '${manifest/updated_00.tsv/updated_01-record.tsv}' ) = 4 ] && grep -q \"\$( sha256sum '${old}' | cut -d' ' -f1 )\" '${manifest/updated_00.tsv/updated_01-record.tsv}' && grep -q \"\$( sha256sum '${manifest}' | cut -d' ' -f1 )\" '${manifest/updated_00.tsv/updated_01-record.tsv}'"
fill_in "${manifest}" "${quality}" > "${base}/fill_2.log" 2>&1
check "started from 00 again, it writes 02, not over 01" bash -c "[ -s '${manifest/updated_00/updated_02}' ] && [ \"\$( cut -f4 '${manifest/updated_00/updated_02}' | tail -n +2 | tr '\n' , )\" = ',90,,' ]"
refuses() {   # $1 = what, $2 = text expected; the rest = arguments
    local description="$1" text="$2"; shift 2
    local number; number="$( ls "${phase_01}" | wc -l )"
    fill_in "$@" > "${base}/refused.log" 2>&1
    check "${description}" bash -c "grep -q -- '${text}' '${base}/refused.log' && [ ${number} = \$( ls '${phase_01}' | wc -l ) ]"
}
printf 'Added_File_Name\tQuality\na.MOV\tHigh\na.MOV\tLow\n' > "${base}/twice.tsv"
refuses "a dataset twice in a table" "is on more than one row" "${manifest}" "${base}/twice.tsv"
printf 'Name\tQuality\na.MOV\tHigh\n' > "${base}/no_key.tsv"
refuses "a table that does not say which dataset" "has none of the columns Identifier" "${manifest}" "${base}/no_key.tsv"
printf 'Added_File_Name\tOther\na.MOV\tHigh\n' > "${base}/no_values.tsv"
refuses "a table with no Human Input column" "has none of the manifest" "${manifest}" "${base}/no_values.tsv"
refuses "values that are there already" "nothing to fill in or change" "${manifest/updated_00/updated_01}" "${quality}"
sed 's/^c.MOV/a.MOV/' "${manifest}" > "${phase_01}/same_name-updated_00.tsv"
refuses "a name on two rows of the manifest" "use Identifier instead" "${phase_01}/same_name-updated_00.tsv" "${quality}"
cp "${manifest}" "${base}/elsewhere-updated_00.tsv"
refuses "a manifest outside input_preparation" "is not in human/research_notebook/input_preparation/" "${base}/elsewhere-updated_00.tsv" "${quality}"

echo "== 2. RUN-add_human_input.sh"
phase_02="${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_02"
added="${project}/human/input/added/cabbage_inputs"
locked() { [ -z "$( find "${project}/human/input/added" "${project}/human/input/imported" -type d -perm /222 )" ]; }
echo "a list" > "${phase_02}/list.tsv"
add "${phase_02}/list.tsv" > "${base}/add.log" 2>&1
check "a file is added and imported, its identifier is said, and everything is locked" bash -c "cmp -s '${phase_02}/list.tsv' '${added}/phase_02/list.tsv' && tail -n 1 '${base}/add.log' | grep -q 'Added and imported: list.tsv is cabbage_input_0000000001'"
check "  and every folder is locked" locked
add "${phase_02}/list.tsv" > "${base}/again.log" 2>&1
check "the same file again is refused" grep -q "already, the same file" "${base}/again.log"
echo "another list" > "${phase_02}/list.tsv"
add "${phase_02}/list.tsv" > "${base}/other.log" 2>&1
check "other contents under the same name are refused, and the added file is as it was" bash -c "grep -q 'with other contents' '${base}/other.log' && grep -qx 'a list' '${added}/phase_02/list.tsv'"
add "${project}/human/input/added/outside_data/a.MOV" > "${base}/outside.log" 2>&1
check "a file that is not in input_preparation is refused" grep -q "not in human/research_notebook/input_preparation" "${base}/outside.log"
mkdir -p "${project}/human/research_notebook/input_preparation/outside_data"; echo x > "${project}/human/research_notebook/input_preparation/outside_data/x.MOV"
add "${project}/human/research_notebook/input_preparation/outside_data/x.MOV" > "${base}/outside_2.log" 2>&1
check "so is outside data, even from there" grep -q "not in human/research_notebook/input_preparation/cabbage_inputs" "${base}/outside_2.log"
ln -s "${phase_02}/list.tsv" "${phase_02}/link.tsv"
add "${phase_02}/link.tsv" > "${base}/link.log" 2>&1
check "so is a link" grep -q "not a file" "${base}/link.log"
add "${manifest}" > "${base}/manifest.log" 2>&1
check "a manifest with problems is stopped by its check, and nothing is added" bash -c "grep -q 'the check found problems' '${base}/manifest.log' && [ -z \"\$( ls '${added}/phase_01' )\" ]"
chmod u+w "${added}/phase_03"; echo waiting > "${added}/phase_03/waiting.tsv"
echo "a third" > "${phase_02}/third.tsv"
add "${phase_02}/third.tsv" > "${base}/waiting.log" 2>&1
check "with something else waiting to be imported, it stops and adds nothing" bash -c "grep -q 'the import is not up to date' '${base}/waiting.log' && [ ! -e '${added}/phase_02/third.tsv' ]"
rm -f "${added}/phase_03/waiting.tsv"; chmod a-w "${added}/phase_03"
sed -i 's#^if ! bash "${import_tool}" --check; then#if false; then#' "${project}/code/cabbage_RUN_tools/RUN-add_human_input.sh"   # as if something came between the check and the copy
chmod u+w "${added}/phase_03"; echo waiting > "${added}/phase_03/waiting.tsv"; chmod a-w "${added}/phase_03"
add "${phase_02}/third.tsv" > "${base}/between.log" 2>&1
check "if the dry run shows anything else, the copy is taken back and nothing is imported" bash -c "grep -q 'the copy was taken back' '${base}/between.log' && [ ! -e '${added}/phase_02/third.tsv' ] && ! grep -q third.tsv '${project}/human/input/imported/human_input_identifiers.tsv'"
check "  and every folder is locked" locked

echo ""
echo "Checks passed: ${passed}, failed: ${failed}."
if [ "${keep_scratch}" = 1 ]; then
    echo "Scratch folder kept: ${base}"
else
    chmod -R u+w "${base}" 2> /dev/null; rm -rf "${base}"
fi
[ "${failed}" = 0 ]
