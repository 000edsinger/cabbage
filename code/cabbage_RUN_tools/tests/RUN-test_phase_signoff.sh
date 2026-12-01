#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 28 | Purpose: tests of RUN-record_phase_signoff.sh in a scratch project with a made-up phase of two steps, in a scratch git repository
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/cabbage_RUN_tools/tests/RUN-test_phase_signoff.sh          exit 0 only if every check passes; --keep keeps the scratch folder
set -u
tests_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
repository_folder="$( cd "${tests_folder}/../../.." && pwd )"
keep_scratch=0
[ "${1:-}" = "--keep" ] && keep_scratch=1
base="$( mktemp -d /tmp/cabbage_phase_signoff_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}
project="${base}/project"
phase=phase_99-test_phase
mkdir -p "${project}/code/cabbage_RUN_tools"
cp "${repository_folder}/code/cabbage_RUN_tools/RUN-record_phase_signoff.sh" "${repository_folder}/code/cabbage_RUN_tools/RUN-record_step_signoff.sh" "${project}/code/cabbage_RUN_tools/"
tool="${project}/code/cabbage_RUN_tools/RUN-record_phase_signoff.sh"
step_tool="${project}/code/cabbage_RUN_tools/RUN-record_step_signoff.sh"
checksum() {   # the script checksum of a folder, as RUN-assign_run_identity.sh computes it
    python3 - "$1" <<'PYTHON'
import hashlib, os, sys
folder = sys.argv[ 1 ]
NOT_CODE = ( 'START_HERE-human_config.yaml', 'copied_from_template.tsv', 'run_identity.tsv', 'human_approvals.tsv' )
lines = []
for root, subfolders, names in os.walk( folder ):
    relative_root = os.path.relpath( root, folder )
    subfolders[ : ] = sorted( n for n in subfolders if not ( relative_root == '.' and n in ( 'output', 'logs', '.snakemake', '__pycache__' ) ) and n != '__pycache__' )
    for name in sorted( names ):
        if relative_root == '.' and name in NOT_CODE:
            continue
        lines.append( os.path.normpath( os.path.join( relative_root, name ) ) + '\t' + hashlib.sha256( open( os.path.join( root, name ), 'rb' ).read() ).hexdigest() )
print( hashlib.sha256( '\n'.join( lines ).encode() ).hexdigest() )
PYTHON
}
make_run() {   # $1 = step; makes a finished run copied from the template, with its identity
    local step="$1" run="${project}/analysis/${phase}/$1/$1___data_01-code_01-settings_01-a_test"
    mkdir -p "${run}/output/3-output"
    cp -r "${project}/code/${phase}/${step}/." "${run}/"
    echo "# run log" > "${run}/output/3-output/3-run_log.md"
    printf 'Item (part of the run identity)\tValue\tBasis (what decides it)\ndata\tdata_01\tinput datasets: x\ncode\tcode_01\tscript checksum %s\nsettings\tsettings_01\tconfiguration checksum y\nassigned\t2026-11-28 00:00:00 UTC\tgit commit z\n' "$( checksum "${project}/code/${phase}/${step}" )" > "${run}/run_identity.tsv"
    echo "${run}"
}
for step in step_01-first step_02-second; do
    mkdir -p "${project}/code/${phase}/${step}"
    echo "print( '${step}' )" > "${project}/code/${phase}/${step}/001-python-do.py"
    echo "setting: 1" > "${project}/code/${phase}/${step}/START_HERE-human_config.yaml"
done
git -C "${project}" init -q && git -C "${project}" add code && git -C "${project}" -c user.name=t -c user.email=t@t commit -q -m templates
run_1="$( make_run step_01-first )"
run_2="$( make_run step_02-second )"
table="${project}/analysis/${phase}/phase_signoff.tsv"

echo "== 1. Refused until every step is signed off"
bash "${step_tool}" "${run_1}" "A. Person" > /dev/null
check "a phase with a step not signed off is refused" bash -c "! bash '${tool}' ${phase} 'A. Person' 'yes'"
check "and nothing is recorded" test ! -e "${table}"
bash "${step_tool}" "${run_2}" "A. Person" > /dev/null

echo "== 2. Recorded when everything holds"
check "a phase whose steps are all signed off, on the committed code, is recorded" bash "${tool}" ${phase} "A. Person" "yes, lock it in"
check "the row names both runs, the commit and the human's words" bash -c "tail -n 1 '${table}' | awk -F'\t' '\$4 ~ /step_01-first___data_01/ && \$4 ~ /step_02-second___data_01/ && length(\$5) == 40 && \$6 == \"yes, lock it in\"' | grep -q ."
check "the table has its header once" bash -c "[ \$( grep -c '^Signed_Off_At' '${table}' ) -eq 1 ]"

echo "== 3. Refused when the template changed after the signoff"
echo "# changed" >> "${project}/code/${phase}/step_02-second/001-python-do.py"
check "an uncommitted change to a template is refused, naming the step" bash -c "bash '${tool}' ${phase} 'A. Person' 'yes' | grep -q 'step_02-second: the template'"
git -C "${project}" -c user.name=t -c user.email=t@t commit -q -am changed
check "a committed change, newer than the signed-off run, is refused too" bash -c "bash '${tool}' ${phase} 'A. Person' 'yes' | grep -q 'no longer the code of the signed-off run'"
git -C "${project}" -c user.name=t -c user.email=t@t revert --no-edit HEAD > /dev/null
check "back to the run's code, it is recorded again" bash "${tool}" ${phase} "A. Person" "yes"

echo "== 4. Refused when a handoff names another run"
mkdir -p "${project}/analysis/${phase}/output_to_input/step_02-second"
printf 'Dataset_Identifier\tRun_Folder\nx\tstep_02-second___data_01-code_02-settings_01-other\n' > "${project}/analysis/${phase}/output_to_input/step_02-second/handoff.tsv"
check "a handoff that names another run is refused" bash -c "bash '${tool}' ${phase} 'A. Person' 'yes' | grep -q 'handoff names other runs'"
printf 'Dataset_Identifier\tRun_Folder\nx\t%s\n' "$( basename "${run_2}" )" > "${project}/analysis/${phase}/output_to_input/step_02-second/handoff.tsv"
check "a handoff that names the signed-off run is accepted" bash "${tool}" ${phase} "A. Person" "yes"

echo "== 5. Wrong use"
check "a phase that does not exist is refused" bash -c "! bash '${tool}' phase_98-none 'A. Person' 'yes'"
check "missing words are refused" bash -c "! bash '${tool}' ${phase} 'A. Person' ''"
check "a name with a tab is refused" bash -c "! bash '${tool}' ${phase} \"\$( printf 'A.\tPerson' )\" 'yes'"
check "rows are added, never rewritten" bash -c "[ \$( wc -l < '${table}' ) -eq 4 ]"

echo
echo "Checks passed: ${passed}, failed: ${failed}."
[ "${keep_scratch}" -eq 1 ] && echo "Scratch folder kept: ${base}" || rm -rf "${base}"
[ "${failed}" -eq 0 ]
