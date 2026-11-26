#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: carry the human's earlier choices (Include Yes) from an earlier phase 1 selection list into a new one, by path, writing the next version and a record of every row changed
# Human: Eric Edsinger
#
# Usage (run by the AI when the human asks; protocol, section "Phase 1", step 1):
#     bash code/cabbage_RUN_tools/RUN-carry_over_selection.sh <new list> <earlier list>
# Example:
#     bash code/cabbage_RUN_tools/RUN-carry_over_selection.sh human/research_notebook/input_preparation/cabbage_inputs/phase_01/<new list>-updated_00.tsv <earlier list>-updated_02.tsv
#
# - <new list>: a version of a selection list made by phase 1 step 1 (…-human_dataset_selection-…-updated_NN.tsv), in
#   human/research_notebook/input_preparation/cabbage_inputs/phase_01/.
# - <earlier list>: any selection list with the human's choices: Added_Path and Include columns (spreadsheet line endings and
#   quotes are accepted).
# - It writes the next version of the new list's series (the highest number there, plus one) beside it, with Include Yes on
#   every row the earlier list had Yes, and a record of every row it changed with the checksums of both lists:
#   <new version>-record.tsv. It never writes over a file. Only Include is taken.
# - It stops, writing nothing, if a path chosen earlier is not in the new list, or if either list is not a selection list.
#
# Why (Eric, 2026-11-26): carrying earlier choices over was first done with code written for the moment, after the fresh
# start of 2026-11-26; done twice, it is a tool (brainstorms/code_ai_and_human.md).

set -euo pipefail
if [ "$#" -ne 2 ]; then
    echo "Usage: bash $0 <new list> <earlier list>"
    exit 1
fi
project_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../.." && pwd )"
python3 - "${project_folder}" "$1" "$2" <<'PYTHON'
import glob
import hashlib
import os
import re
import sys

project, new_path, old_path = sys.argv[ 1 : ]


def stop( lines ):
    for line in lines:
        print( 'ERROR: ' + line, file = sys.stderr )
    print( 'Nothing was written.', file = sys.stderr )
    sys.exit( 1 )


def clean( cell ):
    cell = cell.strip()
    return cell[ 1 : -1 ].replace( '""', '"' ).strip() if len( cell ) >= 2 and cell[ 0 ] == cell[ -1 ] == '"' else cell


def read( path ):
    with open( path, 'r', encoding = 'utf-8-sig', newline = '' ) as input_file:
        lines = [ line.rstrip( '\r\n' ) for line in input_file.read().replace( '\r\n', '\n' ).replace( '\r', '\n' ).split( '\n' ) if line.strip() ]
    rows = [ [ clean( cell ) for cell in line.split( '\t' ) ] for line in lines ]
    names = [ cell.split( ' (' )[ 0 ].replace( 'Human Input Required: ', '' ).strip() for cell in rows[ 0 ] ] if rows else []
    if 'Added_Path' not in names or 'Include' not in names:
        stop( [ 'Not a selection list (it needs the columns Added_Path and Include): ' + path ] )
    return lines[ 0 ], rows[ 1 : ], names.index( 'Added_Path' ), names.index( 'Include' )


preparation = os.path.realpath( os.path.join( project, 'human', 'research_notebook', 'input_preparation', 'cabbage_inputs', 'phase_01' ) )
new_path = os.path.realpath( new_path )
match = re.match( r'^(.*-human_dataset_selection-.*)-updated_(\d+)\.tsv$', os.path.basename( new_path ) )
if os.path.dirname( new_path ) != preparation or not match:
    stop( [ 'The new list is a version of a selection list (…-human_dataset_selection-…-updated_NN.tsv) in human/research_notebook/input_preparation/cabbage_inputs/phase_01/: ' + new_path ] )
header, new_rows, path_column, include_column = read( new_path )
_, old_rows, old_path_column, old_include_column = read( old_path )
chosen = { row[ old_path_column ] for row in old_rows if len( row ) > old_include_column and row[ old_include_column ].lower() == 'yes' }
paths = { row[ path_column ] for row in new_rows }
missing = sorted( chosen - paths )
if missing:
    stop( [ str( len( missing ) ) + ' paths chosen earlier are not in the new list:' ] + missing[ : 30 ] )
numbers = [ int( re.search( r'-updated_(\d+)\.tsv$', name ).group( 1 ) ) for name in glob.glob( os.path.join( preparation, glob.escape( match.group( 1 ) ) + '-updated_*.tsv' ) ) if re.search( r'-updated_(\d+)\.tsv$', name ) ]
output = os.path.join( preparation, match.group( 1 ) + '-updated_%02d.tsv' % ( max( numbers ) + 1 ) )
record = output[ : -4 ] + '-record.tsv'
if os.path.exists( output ) or os.path.exists( record ):
    stop( [ 'Exists already: ' + output ] )
lines, changed = [ header ], []
for row in new_rows:
    if row[ path_column ] in chosen and row[ include_column ] != 'Yes':
        changed.append( ( row[ path_column ], row[ include_column ] ) )
        row = row[ : include_column ] + [ 'Yes' ] + row[ include_column + 1 : ]
    lines.append( '\t'.join( row ) )
checksum = lambda path: hashlib.sha256( open( path, 'rb' ).read() ).hexdigest()
with open( output, 'w', encoding = 'utf-8' ) as output_file:
    output_file.write( '\n'.join( lines ) + '\n' )
with open( record, 'w', encoding = 'utf-8' ) as output_file:
    output_file.write( '# Include carried over by RUN-carry_over_selection.sh from ' + os.path.basename( old_path ) + ' (SHA-256 ' + checksum( old_path ) + ') into ' + os.path.basename( new_path ) + ' (SHA-256 ' + checksum( new_path ) + ')\n' )
    output_file.write( 'Added_Path\tInclude_before\tInclude_now\n' + ''.join( path + '\t' + before + '\tYes\n' for path, before in changed ) )
print( '%d rows chosen earlier; %d set to Yes (the others were Yes already). Written: %s, and its record.' % ( len( chosen ), len( changed ), os.path.basename( output ) ) )
PYTHON
