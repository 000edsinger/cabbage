#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 18 | Purpose: give a CABBAGE run folder its identity (data number from its input datasets, code number from a checksum of its scripts, settings number from a checksum of its configuration), record it in the step's tables, and rename the folder <step>___data_NN-code_NN-settings_NN-<details>
# Human: Eric Edsinger
# 2026-11-22: latest import that changed the input; a folder keeps its first identity, refusals name what changed (reviews of 2026-11-21 and 2026-11-22, decided by Eric).
# 2026-11-26: the run's human_approvals.tsv (RUN-record_human_approval.sh) counts toward neither the code nor the settings: an approval records what happened, it changes no result (Eric, 2026-11-25).
#
# Called by each step's RUN-workflow.sh before Snakemake starts (CONVENTIONS.md convention 34). Can also be run on its own:
#     bash code/cabbage_RUN_tools/RUN-assign_run_identity.sh <run_folder>
# Prints the run folder's final path on its last line.
#
# Rules (Eric, 2026-11-18):
#   data_NN      the set of input datasets (dataset identifiers in START_HERE-human_config.yaml). New data = new data number.
#                A step whose configuration says "data: latest_import" reads the whole imported human input; its data
#                is the latest import, human_input_import_YYYYMMDD_HHMMSS (2026-11-21; refined 2026-11-22): the latest import that changed
#                the imported input (a file added, updated, moved or retired, or a new image set table). An import record
#                that only verified files (--verify) or repaired links changes no data, so it gives no new data number.
#                A dataset belongs to exactly one data number: a dataset set that partly overlaps an existing one is refused.
#   code_NN      the scripts: every file in the run folder except the configuration and the run's own records/outputs
#                (copied_from_template.tsv, run_identity.tsv, human_approvals.tsv, output/, logs/).
#                Same checksum = same number, across all runs of the step.
#   settings_NN  the configuration file (START_HERE-human_config.yaml): same data and code, different settings.
#                Numbered within each data number and code number.
# Tables kept in the step folder (analysis/<phase>/<step>/): data_sets.tsv, code_versions.tsv, settings.tsv.
# A run folder keeps the identity it was first given (run_identity.tsv, never rewritten): if its data, code or settings
# have changed since, this tool refuses, says what changed (naming the files that differ from the copy), and a new run
# folder is copied from the template (Eric, 2026-11-22).
# 'Run' is the generic word for any of these folders (one pass of the step).

set -euo pipefail

if [ "$#" -ne 1 ] || [ ! -d "$1" ]; then
    echo "Usage: bash $0 <run_folder>"
    exit 1
fi
run_folder="$( cd "$1" && pwd )"
project_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../.." && pwd )"

python3 - "${run_folder}" "${project_folder}" <<'PYTHON'
import datetime
import hashlib
import os
import re
import subprocess
import sys

import yaml

run_folder, project_folder = sys.argv[ 1 ], sys.argv[ 2 ]
step_folder = os.path.dirname( run_folder )
CONFIG_NAME = 'START_HERE-human_config.yaml'
NOT_CODE = ( CONFIG_NAME, 'copied_from_template.tsv', 'run_identity.tsv', 'human_approvals.tsv' )   # the approvals: RUN-record_human_approval.sh
NOT_CODE_FOLDERS = ( 'output', 'logs', '.snakemake', '__pycache__' )
STEP_NAME = os.path.basename( step_folder )
# Run folders: <step>___new-<details> until they run, then <step>___data_NN-code_NN-settings_NN-<details> (Eric, 2026-11-21)
NAME_PATTERN = re.compile( '^' + re.escape( STEP_NAME ) + r'___(?:new|data_[0-9]{2}-code_[0-9]{2}-settings_[0-9]{2})-(.+)$' )
DETAILS_PLACEHOLDER = 'run_details_here'
now_text = datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' )


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def sha256_of_file( path ):
    digest = hashlib.sha256()
    with open( path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( 1048576 ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def code_checksum( folder ):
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


def read_table( path ):
    if not os.path.exists( path ):
        return []
    with open( path, 'r' ) as input_file:
        input_file.readline()
        return [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]


def append_row( path, headers, row ):
    new_file = not os.path.exists( path )
    with open( path, 'a' ) as output_file:
        if new_file:
            output_file.write( '\t'.join( headers ) + '\n' )
        output_file.write( '\t'.join( row ) + '\n' )


folder_name = os.path.basename( run_folder )
name_match = NAME_PATTERN.match( folder_name )
if not name_match:
    stop( [ 'Run folder name not recognized: ' + folder_name,
            'Run folders are made with code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh (' + STEP_NAME + '___new-run_details_here).' ] )
details = name_match.group( 1 )
if details == DETAILS_PLACEHOLDER:
    stop( [ 'This run has no details yet: its name still holds the placeholder ' + DETAILS_PLACEHOLDER + '.',
            'The AI asks the human what the run is (offering a suggestion), then sets it:',
            '  bash code/cabbage_RUN_tools/RUN-set_run_details.sh ' + run_folder + ' <details>' ] )

with open( os.path.join( run_folder, CONFIG_NAME ), 'r' ) as input_file:
    config = yaml.safe_load( input_file )
def latest_changing_import( imported_folder ):
    """The latest import record that changed the imported input: a file added, updated, moved or retired, or a new image
    set table (its checksum is on the Run line). Records that only verified files or repaired links are passed over."""
    record_names = sorted( name for name in os.listdir( imported_folder ) if name.startswith( 'import_record-' ) and name.endswith( '.tsv' ) )
    latest, table_checksum_before = None, None
    for record_name in record_names:
        changed = False
        table_checksum = table_checksum_before
        for row in read_table( os.path.join( imported_folder, record_name ) ):
            if row[ 0 ] in ( 'Added', 'Updated', 'Moved', 'Retired' ):
                changed = True
            elif row[ 0 ] == 'Run' and len( row ) > 4:
                table_checksum = row[ 4 ]
        if changed or table_checksum != table_checksum_before:
            latest = record_name[ len( 'import_record-' ) : -len( '.tsv' ) ]
        table_checksum_before = table_checksum
    return latest


if config.get( 'data' ) == 'latest_import':
    # A step that reads the whole imported human input (phase 1 step 1): its data is the latest import that changed it
    latest_import = latest_changing_import( os.path.join( project_folder, 'human', 'input', 'imported' ) )
    if latest_import is None:
        stop( [ 'No import record in human/input/imported/: import the human input first.' ] )
    dataset_identifiers = [ 'human_input_import_' + latest_import ]
else:
    dataset_identifiers = sorted( str( dataset[ 'dataset_identifier' ] ) for dataset in ( config.get( 'datasets' ) or [] ) )
if not dataset_identifiers:
    stop( [ 'No datasets listed in ' + CONFIG_NAME ] )
dataset_text = ','.join( dataset_identifiers )

# data number from the dataset set
data_sets_path = os.path.join( step_folder, 'data_sets.tsv' )
data_number = None
for row in read_table( data_sets_path ):
    existing = set( row[ 1 ].split( ',' ) )
    if existing == set( dataset_identifiers ):
        data_number = row[ 0 ]
    elif existing & set( dataset_identifiers ):
        stop( [ 'These datasets partly overlap data_' + row[ 0 ] + ' (' + row[ 1 ] + ').',
                'A dataset belongs to exactly one data number: list exactly the datasets of data_' + row[ 0 ] + ', or only datasets that are in none yet.' ] )
new_data = data_number is None
if new_data:
    data_number = '%02d' % ( max( [ int( row[ 0 ] ) for row in read_table( data_sets_path ) ] or [ 0 ] ) + 1 )

# code number from the scripts
code_checksum_text = code_checksum( run_folder )
code_path = os.path.join( step_folder, 'code_versions.tsv' )
code_number = next( ( row[ 0 ] for row in read_table( code_path ) if row[ 1 ] == code_checksum_text ), None )
new_code = code_number is None
if new_code:
    code_number = '%02d' % ( max( [ int( row[ 0 ] ) for row in read_table( code_path ) ] or [ 0 ] ) + 1 )

# settings number from the configuration, within data and code
settings_checksum_text = sha256_of_file( os.path.join( run_folder, CONFIG_NAME ) )
settings_path = os.path.join( step_folder, 'settings.tsv' )
settings_rows = [ row for row in read_table( settings_path ) if row[ 0 ] == data_number and row[ 1 ] == code_number ]
settings_number = next( ( row[ 2 ] for row in settings_rows if row[ 3 ] == settings_checksum_text ), None )
new_settings = settings_number is None
if new_settings:
    settings_number = '%02d' % ( max( [ int( row[ 2 ] ) for row in settings_rows ] or [ 0 ] ) + 1 )

def files_changed_since_copy( folder ):
    """Files that differ from the copy record (copied_from_template.tsv), were added or were removed; the run's own records are left out."""
    at_copy = {}
    copy_record = os.path.join( folder, 'copied_from_template.tsv' )
    if os.path.exists( copy_record ):
        with open( copy_record, 'r' ) as input_file:
            for line in input_file:
                parts = line.rstrip( '\n' ).split( '\t' )
                if len( parts ) == 2 and not line.startswith( ( '#', 'File_Path' ) ):
                    at_copy[ parts[ 0 ] ] = parts[ 1 ]
    now = {}
    for root, subfolders, file_names in os.walk( folder ):
        relative_root = os.path.relpath( root, folder )
        subfolders[ : ] = sorted( name for name in subfolders if not ( relative_root == '.' and name in NOT_CODE_FOLDERS ) and name != '__pycache__' )
        for file_name in file_names:
            relative_path = os.path.normpath( os.path.join( relative_root, file_name ) )
            if not ( relative_root == '.' and file_name in ( 'copied_from_template.tsv', 'run_identity.tsv', 'human_approvals.tsv' ) ):
                now[ relative_path ] = sha256_of_file( os.path.join( root, file_name ) )
    return ( [ 'changed ' + path for path in sorted( now ) if path in at_copy and now[ path ] != at_copy[ path ] ] +
             [ 'added ' + path for path in sorted( now ) if path not in at_copy ] + [ 'removed ' + path for path in sorted( at_copy ) if path not in now ] )


# A run folder keeps the identity it was first given: outputs made from other data, code or settings must not be mixed in.
# Compared by what decides each part (datasets, script checksum, configuration checksum), not by the numbers, because the
# settings number is counted within each data and code number.
identity_path = os.path.join( run_folder, 'run_identity.tsv' )
keeps_identity = False
if os.path.exists( identity_path ):
    earlier = { row[ 0 ]: row for row in read_table( identity_path ) if len( row ) >= 3 }
    now_basis = { 'data': 'input datasets: ' + dataset_text, 'code': 'script checksum ' + code_checksum_text,
                  'settings': 'configuration checksum ' + settings_checksum_text }
    differences = []
    if earlier.get( 'data', [ '', '', '' ] )[ 2 ] != now_basis[ 'data' ]:
        differences.append( 'the data (' + earlier.get( 'data', [ '', '', 'none' ] )[ 2 ] + ' then; ' + now_basis[ 'data' ] + ' now)' )
    if earlier.get( 'code', [ '', '', '' ] )[ 2 ] != now_basis[ 'code' ]:
        changed_files = files_changed_since_copy( run_folder )
        differences.append( 'the code (files that differ from the copy: ' + ( ', '.join( changed_files[ : 10 ] ) or 'none found' ) +
                            ( ', and ' + str( len( changed_files ) - 10 ) + ' more' if len( changed_files ) > 10 else '' ) + ')' )
    if earlier.get( 'settings', [ '', '', '' ] )[ 2 ] != now_basis[ 'settings' ]:
        differences.append( 'the settings (START_HERE-human_config.yaml)' )
    if differences:
        stop( [ 'This run folder already has an identity (' + ', '.join( earlier.get( part, [ '', part + '_unknown' ] )[ 1 ] for part in ( 'data', 'code', 'settings' ) ) +
                '), and since then ' + '; '.join( differences ) + ' changed.',
                'Its outputs were made from the earlier data, code or settings, so it is not run again with new ones.',
                'Copy a new run folder from the template: bash code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh ' + os.path.basename( os.path.dirname( step_folder ) ) + '/' + STEP_NAME ] )

    keeps_identity = True   # the same identity: run_identity.tsv is kept as first written (its first assignment time and commit)

final_name = STEP_NAME + '___data_' + data_number + '-code_' + code_number + '-settings_' + settings_number + '-' + details
final_folder = os.path.join( step_folder, final_name )
if final_folder != run_folder:
    same_identity = [ name for name in os.listdir( step_folder ) if name.startswith( STEP_NAME + '___data_' + data_number + '-code_' + code_number + '-settings_' + settings_number + '-' ) ]
    if same_identity:
        stop( [ 'A run with the same data, code and settings already exists: ' + same_identity[ 0 ],
                'Nothing differs from it, so this run would repeat it. Its results are in that folder (if it stopped before finishing, run its',
                'RUN-workflow.sh to finish it; if it finished, its RUN-workflow.sh prints its message again). Or change the data, code or settings.' ] )

git_commit = subprocess.run( [ 'git', '-C', project_folder, 'rev-parse', 'HEAD' ], capture_output = True, text = True ).stdout.strip() or 'unknown'
if new_data:
    append_row( data_sets_path, [ 'Data_Number (two digits; one per set of input datasets)', 'Dataset_Identifiers (comma delimited, sorted)', 'First_Assigned (date and time, UTC)' ],
                [ data_number, dataset_text, now_text ] )
if new_code:
    append_row( code_path, [ 'Code_Number (two digits; one per distinct set of scripts in this step)', 'Code_Checksum (SHA-256 over every script file and its path; the configuration and run records are excluded)', 'Git_Commit (project commit when first assigned)', 'First_Assigned (date and time, UTC)', 'First_Run_Folder (folder name when first assigned)' ],
                [ code_number, code_checksum_text, git_commit, now_text, final_name ] )
if new_settings:
    append_row( settings_path, [ 'Data_Number', 'Code_Number', 'Settings_Number (two digits; numbered within each data and code number)', 'Settings_Checksum (SHA-256 of START_HERE-human_config.yaml)', 'First_Assigned (date and time, UTC)' ],
                [ data_number, code_number, settings_number, settings_checksum_text, now_text ] )

if not keeps_identity:
    with open( os.path.join( run_folder, 'run_identity.tsv' ), 'w' ) as output_file:
        output_file.write( '\t'.join( [ 'Item (part of the run identity)', 'Value', 'Basis (what decides it)' ] ) + '\n' )
        output_file.write( '\t'.join( [ 'data', 'data_' + data_number, 'input datasets: ' + dataset_text ] ) + '\n' )
        output_file.write( '\t'.join( [ 'code', 'code_' + code_number, 'script checksum ' + code_checksum_text ] ) + '\n' )
        output_file.write( '\t'.join( [ 'settings', 'settings_' + settings_number, 'configuration checksum ' + settings_checksum_text ] ) + '\n' )
        output_file.write( '\t'.join( [ 'assigned', now_text, 'git commit ' + git_commit ] ) + '\n' )

if final_folder != run_folder:
    os.rename( run_folder, final_folder )
print( 'Run identity: data_' + data_number + ( ' (new)' if new_data else '' ) + ', code_' + code_number + ( ' (new)' if new_code else '' ) +
       ', settings_' + settings_number + ( ' (new)' if new_settings else '' ) )
print( final_folder )
PYTHON
