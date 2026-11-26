#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 18 | Purpose: build a step's handoff (analysis/<phase>/output_to_input/<step>/) from ONE code version: every data number of the step at that code number, each at its latest settings number (or a pinned one), with a table of what supplies each dataset
# Human: Eric Edsinger
#
# Usage:
#     bash code/cabbage_RUN_tools/RUN-update_output_to_input.sh <phase>/<step>                          # default: newest code number that every data number has
#     bash code/cabbage_RUN_tools/RUN-update_output_to_input.sh <phase>/<step> --code 02                # pin the code number
#     bash code/cabbage_RUN_tools/RUN-update_output_to_input.sh <phase>/<step> --code 02 --settings 01=03   # pin data_01 to settings_03
# The RUN-workflow.sh of a step that has a handoff calls it with the defaults after each successful run (CONVENTIONS.md
# convention 36); phase 1 step 1 has none.
#
# Rules (Eric, 2026-11-18): the handoff uses a single code version for all datasets, so that problems downstream trace
# back to one set of scripts; if a data number has no successful run at that code number, the handoff is NOT built (run it
# at that code first). Each data number supplies its latest settings number at that code unless pinned. A run counts only
# if its run log exists (its last script finished). The step's output_to_input folder is rebuilt from scratch each time.

set -euo pipefail

if [ "$#" -lt 1 ]; then
    echo "Usage: bash $0 <phase>/<step> [--code NN] [--settings DATA=NN ...]"
    exit 1
fi
project_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../.." && pwd )"

python3 - "${project_folder}" "$@" <<'PYTHON'
import datetime
import glob
import os
import re
import sys

project_folder, phase_and_step = sys.argv[ 1 ], sys.argv[ 2 ].strip( '/' )
arguments = sys.argv[ 3: ]
pinned_code, pinned_settings = None, {}
while arguments:
    flag = arguments.pop( 0 )
    if flag == '--code' and arguments:
        pinned_code = '%02d' % int( arguments.pop( 0 ).replace( 'code_', '' ) )
    elif flag == '--settings' and arguments:
        run_text, settings_text = arguments.pop( 0 ).split( '=' )
        pinned_settings[ '%02d' % int( run_text.replace( 'data_', '' ) ) ] = '%02d' % int( settings_text.replace( 'settings_', '' ) )
    else:
        print( 'CRITICAL ERROR: unknown argument ' + flag, file = sys.stderr ); sys.exit( 1 )

phase_name, step_name = phase_and_step.split( '/' )
step_folder = os.path.join( project_folder, 'analysis', phase_name, step_name )
handoff_folder = os.path.join( project_folder, 'analysis', phase_name, 'output_to_input', step_name )
NAME_PATTERN = re.compile( '^' + re.escape( step_name ) + r'___data_([0-9]{2})-code_([0-9]{2})-settings_([0-9]{2})-.+$' )   # Eric, 2026-11-21
now_text = datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' )


def stop( message_lines ):
    for message_line in message_lines:
        print( 'NOT UPDATED: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


data_numbers___datasets = {}
data_sets_path = os.path.join( step_folder, 'data_sets.tsv' )
if not os.path.exists( data_sets_path ):
    stop( [ 'No data_sets.tsv in ' + step_folder ] )
with open( data_sets_path ) as input_file:
    input_file.readline()
    for line in input_file:
        parts = line.rstrip( '\n' ).split( '\t' )
        if len( parts ) >= 2:
            data_numbers___datasets[ parts[ 0 ] ] = parts[ 1 ].split( ',' )

successful = {}
for name in sorted( os.listdir( step_folder ) ):
    match = NAME_PATTERN.match( name )
    if match and glob.glob( os.path.join( step_folder, name, 'output', '*-output', '*-run_log.md' ) ):
        data_number, code_number, settings_number = match.groups()
        successful.setdefault( data_number, {} ).setdefault( code_number, {} )[ settings_number ] = name
if not successful:
    stop( [ 'No successful runs in ' + step_folder ] )
missing_data = [ data_number for data_number in data_numbers___datasets if data_number not in successful ]
if missing_data:
    stop( [ 'Data numbers with no successful run: ' + ', '.join( 'data_' + number for number in missing_data ) ] )

common_codes = set.intersection( *[ set( codes ) for codes in successful.values() ] )
if pinned_code:
    lacking = [ data_number for data_number, codes in successful.items() if pinned_code not in codes ]
    if lacking:
        stop( [ 'code_' + pinned_code + ' has no successful run for: ' + ', '.join( 'data_' + number for number in lacking ) + '. Run them at code_' + pinned_code + ' first.' ] )
    chosen_code = pinned_code
elif common_codes:
    chosen_code = max( common_codes )
else:
    stop( [ 'No code number has a successful run for every data number.',
            'Code numbers per data number: ' + '; '.join( 'data_' + data_number + ': ' + ', '.join( 'code_' + code for code in sorted( codes ) ) for data_number, codes in sorted( successful.items() ) ),
            'Run every data number at one code number first (one code version for all datasets, Eric 2026-11-18).' ] )

chosen = {}
for data_number, codes in sorted( successful.items() ):
    settings = codes[ chosen_code ]
    settings_number = pinned_settings.get( data_number, max( settings ) )
    if settings_number not in settings:
        stop( [ 'data_' + data_number + ' has no successful settings_' + settings_number + ' at code_' + chosen_code ] )
    chosen[ data_number ] = ( settings_number, settings[ settings_number ] )

all_datasets = [ dataset for data_number in chosen for dataset in data_numbers___datasets.get( data_number, [] ) ]
if len( all_datasets ) != len( set( all_datasets ) ):
    stop( [ 'A dataset appears under more than one data number; each dataset must belong to exactly one.' ] )

if os.path.isdir( handoff_folder ):
    for root, subfolders, file_names in os.walk( handoff_folder, topdown = False ):
        for file_name in file_names:
            path = os.path.join( root, file_name )
            if os.path.islink( path ) or file_name == 'handoff.tsv':
                os.remove( path )
        for subfolder in subfolders:
            path = os.path.join( root, subfolder )
            if os.path.islink( path ):
                os.remove( path )
            elif not os.listdir( path ):
                os.rmdir( path )
os.makedirs( handoff_folder, exist_ok = True )

rows = []
for data_number, ( settings_number, run_folder_name ) in sorted( chosen.items() ):
    run_folder = os.path.join( step_folder, run_folder_name )
    run_logs = glob.glob( os.path.join( run_folder, 'output', '*-output', '*-run_log.md' ) )
    for dataset in data_numbers___datasets[ data_number ]:
        dataset_folder = os.path.join( handoff_folder, dataset )
        os.makedirs( dataset_folder, exist_ok = True )
        items = glob.glob( os.path.join( run_folder, 'output', '*-output', '*-' + dataset + '-*' ) ) + run_logs
        for item in items:
            os.symlink( os.path.relpath( item, dataset_folder ), os.path.join( dataset_folder, os.path.basename( item ) ) )
        rows.append( [ dataset, run_folder_name, 'data_' + data_number, 'code_' + chosen_code, 'settings_' + settings_number, str( len( items ) ), now_text ] )

with open( os.path.join( handoff_folder, 'handoff.tsv' ), 'w' ) as output_file:
    output_file.write( '\t'.join( [
        'Dataset_Identifier', 'Run_Folder (the run folder supplying this dataset)', 'Data_Number', 'Code_Number (one code version for every dataset)',
        'Settings_Number (latest at that code unless pinned)', 'Number_Of_Links (output items linked, including the run log)', 'Built (date and time, UTC)' ] ) + '\n' )
    for row in rows:
        output_file.write( '\t'.join( row ) + '\n' )
print( 'Handoff for ' + step_name + ' built at code_' + chosen_code + ': ' + ', '.join( row[ 0 ] + ' <- ' + row[ 1 ] for row in rows ) )
newer_codes = sorted( { code for codes in successful.values() for code in codes if code > chosen_code } )
if newer_codes and not pinned_code:
    for code in newer_codes:
        lacking = [ 'data_' + data_number for data_number, codes in sorted( successful.items() ) if code not in codes ]
        print( 'NOTE: code_' + code + ' exists but has no successful run for ' + ', '.join( lacking ) + '; run those at code_' + code + ' to hand it off.' )
PYTHON
