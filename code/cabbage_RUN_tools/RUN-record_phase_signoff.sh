#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 28 | Purpose: record the human's signoff of a CABBAGE phase, which locks it in (framework D62, CONVENTIONS.md convention 37), after checking that every step of the phase is signed off on a run made by the committed code and handed on
# Human: Eric Edsinger
#
# Usage (run by the AI once the human has signed the phase off in the conversation):
#     bash code/cabbage_RUN_tools/RUN-record_phase_signoff.sh <phase> "<signed off by>" "<the human's words>"
# Example:
#     bash code/cabbage_RUN_tools/RUN-record_phase_signoff.sh phase_01-human_input "Eric Edsinger" "yes"
#
# Before anything is recorded, for every step of the phase (each step_* folder of code/<phase>/):
#   1. the step has a signoff (analysis/<phase>/<step>/step_signoff.tsv; its last row counts), on a finished run (its run log
#      exists) that has its identity (run_identity.tsv);
#   2. the step's template in code/ is still the code that run was made with: the same script checksum, computed as
#      RUN-assign_run_identity.sh computes it (so a template changed after the signoff is caught);
#   3. the template is committed: git shows no change in code/<phase>/<step>/;
#   4. if the step has a handoff (analysis/<phase>/output_to_input/<step>/handoff.tsv), every row names the signed-off run.
# Any problem stops it, listing every problem at once. Then one row is added to analysis/<phase>/phase_signoff.tsv (never
# rewritten): when, who, the phase, each step's signed-off run with its numbers, the git commit, and the human's words.
#
# What locked in means (Eric, 2026-11-28): the phase's templates do not change quietly. A later change gives a step a new
# code number, and needs a new step signoff and a new phase signoff; the next phase reads only the handoffs checked here.
# Why a tool (Eric, 2026-11-28): no tool recorded a phase's signoff (docs_and_code_mismatches.md, item 6), and phase 1 was
# the first to be locked in.

set -euo pipefail
if [ "$#" -ne 3 ] || [ -z "$2" ] || [ -z "$3" ]; then
    echo "Usage: bash $0 <phase> \"<signed off by>\" \"<the human's words>\""
    exit 1
fi
project_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../.." && pwd )"
phase="${1%/}"
phase="${phase##*/}"
if [[ "$2$3" == *$'\t'* ]] || [[ "$2$3" == *$'\n'* ]]; then
    echo "ERROR: the name and the words may not hold tabs or line breaks."
    exit 1
fi
if [ ! -d "${project_folder}/code/${phase}" ] || [ ! -d "${project_folder}/analysis/${phase}" ]; then
    echo "ERROR: ${phase} is not a phase of this project (code/${phase}/ and analysis/${phase}/ must both exist)."
    exit 1
fi

python3 - "${project_folder}" "${phase}" "$2" "$3" <<'PYTHON'
import datetime
import hashlib
import os
import subprocess
import sys

project_folder, phase, signed_off_by, words = sys.argv[ 1 : ]
CONFIG_NAME = 'START_HERE-human_config.yaml'
NOT_CODE = ( CONFIG_NAME, 'copied_from_template.tsv', 'run_identity.tsv', 'human_approvals.tsv' )   # as in RUN-assign_run_identity.sh
NOT_CODE_FOLDERS = ( 'output', 'logs', '.snakemake', '__pycache__' )


def sha256_of_file( path ):
    digest = hashlib.sha256()
    with open( path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( 1048576 ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def code_checksum( folder ):
    """The same checksum as RUN-assign_run_identity.sh gives a run's scripts."""
    lines = []
    for root, subfolders, file_names in os.walk( folder ):
        relative_root = os.path.relpath( root, folder )
        subfolders[ : ] = sorted( name for name in subfolders if not ( relative_root == '.' and name in NOT_CODE_FOLDERS ) and name != '__pycache__' )
        for file_name in sorted( file_names ):
            relative_path = os.path.normpath( os.path.join( relative_root, file_name ) )
            if relative_root == '.' and file_name in NOT_CODE:
                continue
            lines.append( relative_path + '\t' + sha256_of_file( os.path.join( root, file_name ) ) )
    return hashlib.sha256( '\n'.join( lines ).encode() ).hexdigest()


def rows_of( path ):
    with open( path, 'r' ) as input_file:
        lines = input_file.read().splitlines()
    return [ line.split( '\t' ) for line in lines[ 1 : ] if line.strip() ]


steps = sorted( name for name in os.listdir( os.path.join( project_folder, 'code', phase ) )
                if name.startswith( 'step_' ) and os.path.isdir( os.path.join( project_folder, 'code', phase, name ) ) )
if not steps:
    print( 'ERROR: code/' + phase + '/ has no step_ folders.' )
    sys.exit( 1 )
problems, signed = [], []
for step in steps:
    step_folder = os.path.join( project_folder, 'analysis', phase, step )
    signoff_path = os.path.join( step_folder, 'step_signoff.tsv' )
    if not os.path.exists( signoff_path ) or not rows_of( signoff_path ):
        problems.append( step + ': no step signoff (step_signoff.tsv).' )
        continue
    last = rows_of( signoff_path )[ -1 ]
    run_name = last[ 2 ] if len( last ) > 2 else ''
    run_folder = os.path.join( step_folder, run_name )
    identity_path = os.path.join( run_folder, 'run_identity.tsv' )
    has_log = os.path.isdir( os.path.join( run_folder, 'output' ) ) and any(
        name.endswith( '-run_log.md' ) for root, _, names in os.walk( os.path.join( run_folder, 'output' ) ) for name in names )
    if not run_name or not os.path.isdir( run_folder ) or not has_log or not os.path.exists( identity_path ):
        problems.append( step + ': the signed-off run ' + ( run_name or '(none named)' ) + ' is not a finished run with its identity.' )
        continue
    identity = { row[ 0 ]: row for row in rows_of( identity_path ) if len( row ) == 3 }
    run_checksum = identity.get( 'code', [ '', '', '' ] )[ 2 ].replace( 'script checksum ', '' )
    template = os.path.join( project_folder, 'code', phase, step )
    if code_checksum( template ) != run_checksum:
        problems.append( step + ': the template in code/ is no longer the code of the signed-off run ' + run_name + ' (script checksums differ): run the step again, and sign it off again.' )
    status = subprocess.run( [ 'git', '-C', project_folder, 'status', '--porcelain', '--', os.path.join( 'code', phase, step ) ],
                             capture_output = True, text = True )
    if status.returncode != 0 or status.stdout.strip():
        problems.append( step + ': the template has changes not committed in git (' + ( status.stdout.strip().splitlines() or [ 'git status failed' ] )[ 0 ].strip() + ').' )
    handoff = os.path.join( project_folder, 'analysis', phase, 'output_to_input', step, 'handoff.tsv' )
    if os.path.exists( handoff ):
        elsewhere = sorted( { row[ 1 ] for row in rows_of( handoff ) if len( row ) > 1 and row[ 1 ] != run_name } )
        if elsewhere:
            problems.append( step + ': its handoff names other runs than the signed-off one: ' + ', '.join( elsewhere ) + '.' )
    numbers = '-'.join( identity.get( part, [ '', part + '_unknown' ] )[ 1 ] for part in ( 'data', 'code', 'settings' ) )
    signed.append( step + ': ' + run_name + ' (' + numbers + ', signed off ' + last[ 0 ] + ' by ' + ( last[ 1 ] if len( last ) > 1 else '?' ) + ')' )
if problems:
    print( 'NOT RECORDED: phase ' + phase + ' cannot be signed off yet:' )
    for problem in problems:
        print( '  - ' + problem )
    sys.exit( 1 )
commit = subprocess.run( [ 'git', '-C', project_folder, 'rev-parse', 'HEAD' ], capture_output = True, text = True ).stdout.strip() or 'git_commit_unknown'
headers = [ 'Signed_Off_At (date and time, UTC)', 'Signed_Off_By (the human who signed the phase off, which locks it in)', 'Phase',
            'Steps_And_Runs (each step\'s signed-off run, with its data, code and settings numbers)', 'Git_Commit (of the committed templates)',
            'Human_Words (the human\'s answer, as given)' ]
row = [ datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' ), signed_off_by, phase, '; '.join( signed ), commit, words ]
path = os.path.join( project_folder, 'analysis', phase, 'phase_signoff.tsv' )
new_file = not os.path.exists( path )
with open( path, 'a' ) as output_file:
    if new_file:
        output_file.write( '\t'.join( headers ) + '\n' )
    output_file.write( '\t'.join( row ) + '\n' )
print( 'Phase ' + phase + ' signed off and locked in, recorded in ' + path + ':' )
for line in signed:
    print( '  ' + line )
print( 'Next: note the lock-in in the table of phases in code/README.md, naming the commit ' + commit[ : 7 ] + ', and commit it.' )
PYTHON
