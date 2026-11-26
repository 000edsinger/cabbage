#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 22 | Purpose: record the human's signoff of a CABBAGE step in the step's folder in analysis/ (step_signoff.tsv): which finished run was signed off, its identity, the git commit, the evaluation points checked, by whom and when
# Human: Eric Edsinger
#
# Usage (run by the AI once the human has signed the step off in the conversation; CONVENTIONS.md convention 37):
#     bash code/cabbage_RUN_tools/RUN-record_step_signoff.sh <run_folder> "<signed off by>" ["<note>"]
# Example:
#     bash code/cabbage_RUN_tools/RUN-record_step_signoff.sh analysis/phase_01-human_input/step_01-select_datasets/step_01-select_datasets___data_01-code_01-settings_01-all_imported_input "Eric Edsinger" "evaluation points checked"
#
# Rules (Eric, 2026-11-22): a step is signed off on one finished run (its run log exists). The record goes in
# analysis/<phase>/<step>/step_signoff.tsv, one row per signoff, never rewritten; the table of phases in code/README.md
# then gets a "locked in" note naming the run and the commit, so GitHub shows it too. Not the step template's own README:
# it counts toward the template's code checksum, so editing it would give the next copy a new code number although no
# script changed. A phase is signed off in the phase folder (phase_signoff.tsv) once all its steps are.

set -euo pipefail

if [ "$#" -lt 2 ] || [ "$#" -gt 3 ] || [ ! -d "$1" ] || [ -z "$2" ]; then
    echo "Usage: bash $0 <run_folder> \"<signed off by>\" [\"<note>\"]"
    exit 1
fi
run_folder="$( cd "$1" && pwd )"
signed_off_by="$2"
note="${3:-}"
step_folder="$( dirname "${run_folder}" )"
run_log="$( ls "${run_folder}"/output/*-output/*-run_log.md 2> /dev/null | tail -n 1 || true )"

if [ -z "${run_log}" ]; then
    echo "ERROR: ${run_folder} has no run log (output/N-output/N-run_log.md): only a finished run can be signed off."
    exit 1
fi
if [ ! -f "${run_folder}/run_identity.tsv" ]; then
    echo "ERROR: ${run_folder} has no run_identity.tsv."
    exit 1
fi
if [[ "${signed_off_by}${note}" == *$'\t'* ]] || [[ "${signed_off_by}${note}" == *$'\n'* ]]; then
    echo "ERROR: the name and the note may not hold tabs or line breaks."
    exit 1
fi

python3 - "${run_folder}" "${step_folder}" "${run_log}" "${signed_off_by}" "${note}" <<'PYTHON'
import datetime
import os
import sys

run_folder, step_folder, run_log, signed_off_by, note = sys.argv[ 1 : ]
identity = {}
with open( os.path.join( run_folder, 'run_identity.tsv' ), 'r' ) as input_file:
    input_file.readline()
    for line in input_file:
        parts = line.rstrip( '\n' ).split( '\t' )
        if len( parts ) == 3:
            identity[ parts[ 0 ] ] = parts
with open( run_log, 'r' ) as input_file:
    text = input_file.read()
points = [ line.split( '. ', 1 )[ 1 ].split( ':' )[ 0 ] for line in text.split( '## Evaluation points', 1 )[ -1 ].splitlines()
           if line[ : 1 ].isdigit() and '. ' in line ] if '## Evaluation points' in text else []
row = [
    datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' ),
    signed_off_by,
    os.path.basename( run_folder ),
    '-'.join( identity.get( part, [ '', part + '_unknown' ] )[ 1 ] for part in ( 'data', 'code', 'settings' ) ),
    identity.get( 'code', [ '', '', '' ] )[ 2 ].replace( 'script checksum ', '' ),
    identity.get( 'assigned', [ '', '', '' ] )[ 2 ].replace( 'git commit ', '' ),
    str( len( points ) ) + ( ': ' + '; '.join( points ) if points else '' ),
    note,
]
headers = [
    'Signed_Off_At (date and time, UTC)', 'Signed_Off_By (the human who signed the step off)', 'Run_Folder (the finished run signed off)',
    'Run_Identity (data, code and settings numbers)', 'Code_Checksum (of the run\'s scripts, from run_identity.tsv)',
    'Git_Commit (when the run\'s identity was assigned)', 'Evaluation_Points (how many the run log lists, and their titles)', 'Note',
]
path = os.path.join( step_folder, 'step_signoff.tsv' )
new_file = not os.path.exists( path )
with open( path, 'a' ) as output_file:
    if new_file:
        output_file.write( '\t'.join( headers ) + '\n' )
    output_file.write( '\t'.join( row ) + '\n' )
print( 'Signoff recorded in ' + path + ': ' + row[ 2 ] + ' (' + row[ 3 ] + '), by ' + signed_off_by + ', ' + row[ 0 ] )
print( 'Next: note the lock-in in the table of phases in code/README.md (not in the step template\'s README, which counts toward its code checksum), naming the run and the commit ' + row[ 5 ] + ', and commit it.' )
PYTHON
