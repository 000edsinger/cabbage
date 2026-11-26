#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: check that the imported human input this step needs is in place, and record what the step starts from
# Human: Eric Edsinger
# 2026-11-24: for step 1, select datasets (was step 1, make the manifest template; Eric).

"""
CABBAGE phase 1, step 1, script 001: check inputs

For non-programmers: this step starts from the map of the imported human input
(human/input/imported/human_input_identifiers.tsv). The files themselves are not read.
This script checks that the map is there and has the columns the step expects, and writes down
which import the step starts from, so the selection list can say which import it describes. That import is the run's data, chosen by the run identity
tool: the latest import that changed the imported input (an import that only verified files
changes nothing). It stops with a clear message on any problem.

Usage (normally called by the Snakefile):
    python3 001-python-check_inputs.py --input_project_root ../../../.. --input_import 20261120_223453 \
        --output_table output/1-output/1-input_check.tsv
"""

import argparse
import hashlib
import os
import sys

MAP_RELATIVE_PATH = os.path.join( 'human', 'input', 'imported', 'human_input_identifiers.tsv' )
EXPECTED_MAP_COLUMNS = [
    'Identifier', 'Added_Path', 'Added_File_Name', 'Checksum', 'Imported_Path', 'Imported_File_Name', 'Size_In_Bytes',
    'Modification_Time_In_Seconds', 'Change_Time_In_Seconds', 'Imported_At', 'Status', 'Status_Changed_At', 'Retired_Reason',
    'Image_Set_Sequential', 'Image_Sets_Sequential_Table_Checksum',
]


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


def main():
    parser = argparse.ArgumentParser( description = 'Check the inputs of CABBAGE phase 1 step 1 (select datasets)' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_import', required = True, help = 'the import this run describes, YYYYMMDD_HHMMSS (from run_identity.tsv)' )
    parser.add_argument( '--output_table', required = True )
    arguments = parser.parse_args()

    map_path = os.path.join( arguments.input_project_root, MAP_RELATIVE_PATH )
    if not os.path.exists( map_path ):
        stop( [ 'The map of the imported human input is missing: ' + map_path,
                'Import the human input first (code/cabbage_RUN_tools/RUN-import_human_input.sh, run by the AI with the human\'s approval).' ] )

    with open( map_path, 'r' ) as input_file:
        header_names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
    if header_names != EXPECTED_MAP_COLUMNS:
        stop( [ 'The map has different columns from the ones this step was written for.',
                'Expected: ' + ', '.join( EXPECTED_MAP_COLUMNS ),
                'Found:    ' + ', '.join( header_names ),
                'The import tool has changed; this step needs updating to match it.' ] )
    short_rows = [ row[ 0 ] for row in rows if len( row ) != len( EXPECTED_MAP_COLUMNS ) ]
    if short_rows:
        stop( [ str( len( short_rows ) ) + ' rows of the map do not have ' + str( len( EXPECTED_MAP_COLUMNS ) ) + ' columns, for example ' + short_rows[ 0 ] ] )

    latest_import = arguments.input_import
    if not os.path.exists( os.path.join( os.path.dirname( map_path ), 'import_record-' + latest_import + '.tsv' ) ):
        stop( [ 'The import this run describes has no record: ' + os.path.join( os.path.dirname( MAP_RELATIVE_PATH ), 'import_record-' + latest_import + '.tsv' ) ] )

    imported_rows = [ row for row in rows if row[ 10 ] == 'Imported' ]
    retired_rows = [ row for row in rows if row[ 10 ] == 'Retired' ]
    image_rows = [ row for row in imported_rows if row[ 13 ] ]
    image_sets = sorted( { row[ 13 ].split( ' ' )[ 0 ] for row in image_rows } )

    facts = [
        ( 'Map', MAP_RELATIVE_PATH ),
        ( 'Map_Checksum', sha256_of_file( map_path ) ),
        ( 'Latest_Import', latest_import + ' (the latest import that changed the imported input)' ),
        ( 'Number_Of_Identifiers_Imported', str( len( imported_rows ) ) ),
        ( 'Number_Of_Identifiers_Retired', str( len( retired_rows ) ) + ' (left out of the list: retired identifiers are no longer in use)' ),
        ( 'Number_Of_Single_Files', str( len( imported_rows ) - len( image_rows ) ) ),
        ( 'Number_Of_Image_Sets', str( len( image_sets ) ) ),
        ( 'Number_Of_Images_In_Image_Sets', str( len( image_rows ) ) ),
    ]
    os.makedirs( os.path.dirname( arguments.output_table ) or '.', exist_ok = True )
    with open( arguments.output_table, 'w' ) as output_file:
        output_file.write( 'Item (what was checked or counted)\tValue\n' )
        for item, value in facts:
            output_file.write( item + '\t' + value + '\n' )
    print( 'Checked the map: ' + str( len( imported_rows ) ) + ' identifiers imported (' + str( len( imported_rows ) - len( image_rows ) ) +
           ' single files and ' + str( len( image_sets ) ) + ' image sets), latest import ' + latest_import )
    print( 'Wrote ' + arguments.output_table )


if __name__ == '__main__':
    main()
