#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: tests of RUN-record_human_approval.sh in a scratch project, with made-up session transcripts under a scratch home folder
# Human: Eric Edsinger
#
# Usage, from anywhere (writes only in a scratch folder under /tmp, removed at the end):
#     bash code/cabbage_RUN_tools/tests/RUN-test_human_approval.sh          exit 0 only if every check passes; --keep keeps the scratch folder
set -u
tests_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
repository_folder="$( cd "${tests_folder}/../../.." && pwd )"
keep_scratch=0
[ "${1:-}" = "--keep" ] && keep_scratch=1
base="$( mktemp -d /tmp/cabbage_approval_tests-XXXXXX )"
passed=0; failed=0
check() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@" > /dev/null 2>&1; then echo "  ASSERT ok: ${description}"; passed=$(( passed + 1 ))
    else echo "  ASSERT FAILED: ${description}"; failed=$(( failed + 1 )); fi
}
project="${base}/project"
home="${base}/home"
mkdir -p "${project}/code/cabbage_RUN_tools" "${home}"
cp "${repository_folder}"/code/cabbage_RUN_tools/RUN-*.sh "${project}/code/cabbage_RUN_tools/"
tool="${project}/code/cabbage_RUN_tools/RUN-record_human_approval.sh"
run="${project}/analysis/phase_02-segmentation/step_01-sam3/step_01-sam3___new-a_test"
mkdir -p "${run}"; touch "${run}/copied_from_template.tsv"
session=11111111-aaaa-bbbb-cccc-000000000001
say() { python3 "${tests_folder}/make_fake_session.py" "${home}" "${project}" "$1" "$2" "$3"; }   # session, question, answer
as_ai() { HOME="${home}" CLAUDECODE=1 CLAUDE_CODE_SESSION_ID="$1" bash "${tool}" "${@:2}"; }   # session, then the tool's arguments
table="${run}/human_approvals.tsv"

echo "== 1. Recording, from an AI session"
say "${session}" "May I send the 12 training images of run a_test to the rented machines?" "Yes, go ahead."
check "an answer right after its question is recorded" as_ai "${session}" "${run}" upload_to_rented_machines "A. Person" "May I send the 12 training images of run a_test to the rented machines?" "Yes, go ahead."
check "the row says where it was found, in which session, by whom" bash -c "tail -n 1 '${table}' | awk -F'\t' '\$5==\"${session}\" && \$8==\"ai_session\" && \$10 ~ /^found_in_transcript/ && \$11 ~ /^~\\/.claude\\/projects\\// && \$7 ~ /^[0-9]+\$/' | grep -q ."
check "part of the answer, and the question without its bold marks and with other spaces, are enough" as_ai "${session}" "${run}" upload_to_rented_machines "A. Person" "May I send the 12   training images of run a_test to the rented machines?" "go ahead"
check "a step's check finds it, and checks it again against the transcript" bash -c "HOME='${home}' bash '${tool}' --check '${run}' upload_to_rented_machines | grep -q 'checked against its transcript'"
check "an answer never given is refused" bash -c "! HOME='${home}' CLAUDECODE=1 CLAUDE_CODE_SESSION_ID='${session}' bash '${tool}' '${run}' final_test 'A. Person' 'May I send the 12 training images of run a_test to the rented machines?' 'Yes, this is the final test.'"
say "${session}" "Is this run the final test?" "Not yet, let me think."
say "${session}" "Shall I make the crop sheets now?" "yes"
check "a yes to another question is refused" bash -c "HOME='${home}' CLAUDECODE=1 CLAUDE_CODE_SESSION_ID='${session}' bash '${tool}' '${run}' final_test 'A. Person' 'Is this run the final test?' 'yes' 2>&1 | grep -q 'Found: the question in 1'"
check "an approval CABBAGE doesn't know is refused" bash -c "! HOME='${home}' CLAUDECODE=1 CLAUDE_CODE_SESSION_ID='${session}' bash '${tool}' '${run}' anything 'A. Person' 'Shall I make the crop sheets now?' 'yes'"
check "a folder that is not a run is refused" bash -c "mkdir -p '${base}/not_a_run' && ! HOME='${home}' CLAUDECODE=1 CLAUDE_CODE_SESSION_ID='${session}' bash '${tool}' '${base}/not_a_run' final_test 'A. Person' 'Shall I make the crop sheets now?' 'yes'"
check "a session whose transcript is not there is refused" bash -c "! HOME='${home}' CLAUDECODE=1 CLAUDE_CODE_SESSION_ID=22222222-0000 bash '${tool}' '${run}' final_test 'A. Person' 'Shall I make the crop sheets now?' 'yes'"
check "a name with a tab is refused" bash -c "! HOME='${home}' CLAUDECODE=1 CLAUDE_CODE_SESSION_ID='${session}' bash '${tool}' '${run}' final_test \"\$( printf 'A.\tPerson' )\" 'Shall I make the crop sheets now?' 'yes'"

echo "== 2. Checking"
check "a step's check refuses an approval the run doesn't have" bash -c "! HOME='${home}' bash '${tool}' --check '${run}' final_test"
cp "${table}" "${base}/table_kept"
sed -i '$ s/\tgo ahead\t/\tgo ahead, and also the test recordings\t/' "${table}"
check "a row changed by hand no longer stands" bash -c "HOME='${home}' bash '${tool}' --check '${run}' upload_to_rented_machines 2>&1 | grep -q 'does not stand'"
cp "${base}/table_kept" "${table}"
mkdir -p "${project}/ai_records/sessions"
gzip -c "${home}/.claude/projects/"*/"${session}.jsonl" > "${project}/ai_records/sessions/20261126_000000-claude_code-a_model-${session:0:8}.jsonl.gz"
mv "${home}/.claude/projects/"*/"${session}.jsonl" "${base}/live_kept.jsonl"
check "without the live transcript, the session's capture in ai_records/sessions/ is read" bash -c "HOME='${home}' bash '${tool}' --check '${run}' upload_to_rented_machines | grep -q 'ai_records/sessions/'"
rm "${project}/ai_records/sessions/"*.gz
check "with neither, the approval cannot be checked, and the step stops" bash -c "! HOME='${home}' bash '${tool}' --check '${run}' upload_to_rented_machines"
mv "${base}/live_kept.jsonl" "$( ls -d "${home}/.claude/projects/"*/ )${session}.jsonl"

echo "== 3. Recorded by a person, outside an AI session"
check "recorded, and said to be unchecked" bash -c "env -u CLAUDECODE -u CLAUDE_CODE_SESSION_ID HOME='${home}' bash '${tool}' '${run}' final_test 'A. Person' 'Is this run the final test?' 'Yes.' | grep -q 'recorded outside an AI session, not checked'"
check "the row says so" bash -c "tail -n 1 '${table}' | awk -F'\t' '\$8==\"person_outside_an_ai_session\" && \$10==\"not_checked_outside_an_ai_session\" && \$5==\"status_not_applicable\"' | grep -q ."
check "a step's check accepts it, and says it was not checked" bash -c "HOME='${home}' bash '${tool}' --check '${run}' final_test | grep -q 'not checked against a transcript'"

echo "== 4. A finished run is not changed"
mkdir -p "${run}/output/6-output"; echo "a run log" > "${run}/output/6-output/6-run_log.md"
check "nothing is added to a run with a run log" bash -c "HOME='${home}' CLAUDECODE=1 CLAUDE_CODE_SESSION_ID='${session}' bash '${tool}' '${run}' final_test 'A. Person' 'Shall I make the crop sheets now?' 'yes' 2>&1 | grep -q 'has finished'"
check "a finished run's approvals can still be checked" bash -c "HOME='${home}' bash '${tool}' --check '${run}' upload_to_rented_machines"

echo "== 5. The approvals count toward neither the code nor the settings number"
template="${project}/code/phase_09-a_phase/step_01-a_step"
mkdir -p "${template}" "${project}/human/input/added/outside_data" "${project}/human/input/added/cabbage_inputs"
printf 'datasets:\n  - dataset_identifier: cabbage_input_0000000001\n' > "${template}/START_HERE-human_config.yaml"
echo "print( 'a script' )" > "${template}/001-python-a_script.py"
echo "echo a driver" > "${template}/RUN-workflow.sh"
( cd "${project}" && bash code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh phase_09-a_phase/step_01-a_step > /dev/null 2>&1 && bash code/cabbage_RUN_tools/RUN-set_run_details.sh analysis/phase_09-a_phase/step_01-a_step/step_01-a_step___new-run_details_here first > /dev/null 2>&1 )
identity() { bash "${project}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh" "$1" 2> "${base}/identity.err" | tail -n 1; }
first="$( identity "${project}/analysis/phase_09-a_phase/step_01-a_step/step_01-a_step___new-first" )"
check "a run without approvals gets its identity" bash -c "[ -n '${first}' ] && [ -d '${first}' ]"
say "${session}" "Are the sheets of run first right?" "They are."
check "an approval is recorded in it" as_ai "${session}" "${first}" datasets_verified "A. Person" "Are the sheets of run first right?" "They are."
check "and the run keeps its identity: same code, same settings" bash -c "[ \"\$( bash '${project}/code/cabbage_RUN_tools/RUN-assign_run_identity.sh' '${first}' 2>&1 | tail -n 1 )\" = '${first}' ]"

echo
echo "${passed} passed, ${failed} failed"
if [ "${keep_scratch}" = 1 ]; then echo "Scratch folder kept: ${base}"; else rm -rf "${base}"; fi
[ "${failed}" = 0 ]
