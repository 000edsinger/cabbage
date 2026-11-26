#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: check a version of the phase 1 selection of datasets (a draft, or the imported one), list every problem at once in the human's terms, and in a run record what the step starts from
# Human: Eric Edsinger
# 2026-11-24: the selection has two columns, the path and Include (Eric); the rest is looked up in the map.

"""
CABBAGE phase 1, step 2, script 001: check the selection

For non-programmers: this reads one version of the selection (the list from step 1, with your Include values) and checks
it. It lists every problem at once: the row by its path and line, the column, the value, and what is allowed. It changes
nothing. It is run in two ways:

- on its own, on a draft, before the AI adds and imports it;
- as the first script of a step 2 run, on the imported selection. It then also checks that the tools the step needs are
  there, and records what the step starts from.

What it checks, for every row with Include Yes: the path is that of a file or image set in the map of the imported human
input, and its files are still in place; it is an image set, a video or an image; and no dataset is there twice, neither the
same path nor an exact copy (the same contents). The line endings and quotes a spreadsheet program may write are accepted.

Usage, on a draft:
    python3 001-python-check_selection.py --input_project_root <project> --input_selection <...-updated_NN.tsv>
In a run (called by the Snakefile), with --input_selection_name, --input_selection_identifier, --output_selection (the
selected datasets, with what the map says of them), --output_findings and --output_check_table. Ends with exit code 0 if there is no problem, 1
otherwise. With problems, --output_selection and --output_check_table are not written.
"""

import argparse
import collections
import hashlib
import os
import re
import shutil
import subprocess
import sys

MAP_RELATIVE_PATH = os.path.join( 'human', 'input', 'imported', 'human_input_identifiers.tsv' )
EXPECTED_MAP_COLUMNS = [
    'Identifier', 'Added_Path', 'Added_File_Name', 'Checksum', 'Imported_Path', 'Imported_File_Name', 'Size_In_Bytes',
    'Modification_Time_In_Seconds', 'Change_Time_In_Seconds', 'Imported_At', 'Status', 'Status_Changed_At', 'Retired_Reason',
    'Image_Set_Sequential', 'Image_Sets_Sequential_Table_Checksum',
]
PREFIXES = ( 'Human Input Required: ', 'Human Input Optional: ' )
COLUMNS = [ 'Added_Path', 'Include' ]   # of step 1's list
DATASET_ENDINGS = ( '.mov', '.mp4', '.m4v', '.avi', '.mkv', '.mts', '.m2ts', '.wmv', '.mpg', '.mpeg', '.webm',
                    '.jpg', '.jpeg', '.mpo', '.png', '.tif', '.tiff', '.heic', '.heif', '.bmp', '.gif', '.webp', '.dng' )   # videos and images, as in script 002 (the tests compare them)
DATASETS_FOLDER = 'added/outside_data/'
MAXIMUM_NAMES = 30   # names shown per finding on screen; --output_findings holds every one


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


def column_name( header ):
    for prefix in PREFIXES:
        if header.startswith( prefix ):
            header = header[ len( prefix ) : ]
    return header.split( ' (' )[ 0 ].strip()


def clean_cell( cell ):
    """A cell without the quotes a spreadsheet program may add, and without spaces around it."""
    cell = cell.strip()
    if len( cell ) >= 2 and cell[ 0 ] == '"' and cell[ -1 ] == '"':
        cell = cell[ 1 : -1 ].replace( '""', '"' ).strip()
    return cell


def read_selection( path ):
    """Return ( headers, [ ( line number, cells ) ] ). Windows, Unix and old Mac line endings are accepted; blank rows are left out."""
    with open( path, 'rb' ) as input_file:
        content = input_file.read()
    try:
        text = content.decode( 'utf-8-sig' )
    except UnicodeDecodeError:
        stop( [ 'The selection is not UTF-8 text: ' + path, 'Save it as tab-separated text (.tsv), not as a spreadsheet file.' ] )
    rows = [ ( number, line.split( '\t' ) ) for number, line in enumerate( re.split( '\r\n|\n|\r', text ), start = 1 ) ]
    rows = [ ( number, [ clean_cell( cell ) for cell in cells ] ) for number, cells in rows if any( cell.strip() for cell in cells ) ]
    if not rows:
        stop( [ 'The selection is empty: ' + path ] )
    if len( rows[ 0 ][ 1 ] ) < 2:
        stop( [ 'The selection is not tab-separated: its first line holds no tabs: ' + path ] )
    return rows[ 0 ][ 1 ], rows[ 1 : ]


def read_map( project_root ):
    """Return ( single files: { identifier: row }, image sets: { identifier: [ image rows in order ] } ), imported and retired."""
    path = os.path.join( project_root, MAP_RELATIVE_PATH )
    if not os.path.exists( path ):
        stop( [ 'The map of the imported human input is missing: ' + path, 'Import the human input first.' ] )
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        if names != EXPECTED_MAP_COLUMNS:
            stop( [ 'The map has different columns from the ones this step was written for: ' + path ] )
        rows = [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]
    files, sets = {}, collections.defaultdict( list )
    for row in rows:
        if row[ 'Image_Set_Sequential' ]:
            sets[ row[ 'Image_Set_Sequential' ].split( ' ' )[ 0 ] ].append( row )
        else:
            files[ row[ 'Identifier' ] ] = row
    for image_rows in sets.values():
        image_rows.sort( key = lambda row: int( row[ 'Identifier' ].rsplit( '_image_', 1 )[ 1 ] ) )
    return files, sets


class Findings:
    """Findings in the order found: ( kind, column, value, what is wrong, row name, line number )."""

    def __init__( self ):
        self.rows = []

    def add( self, kind, column, value, message, name, line_number ):
        self.rows.append( ( kind, column, value, message, name, line_number ) )

    def count( self, kind ):
        return sum( 1 for row in self.rows if row[ 0 ] == kind )

    def grouped( self, kind ):
        groups = collections.OrderedDict()
        for row in self.rows:
            if row[ 0 ] == kind:
                groups.setdefault( row[ 1 : 4 ], [] ).append( ( row[ 4 ], row[ 5 ] ) )
        return groups


def datasets_by_path( files, sets ):
    """{ path in added/: ( identifier, name the human knows, checksum, links, retired or not ) }, current ones before retired ones."""
    datasets = {}
    for identifier, row in files.items():
        entry = ( identifier, row[ 'Added_File_Name' ], row[ 'Checksum' ], [ row[ 'Imported_Path' ] ], row[ 'Status' ] != 'Imported' )
        if row[ 'Added_Path' ] not in datasets or not entry[ 4 ]:
            datasets[ row[ 'Added_Path' ] ] = entry
    for identifier, image_rows in sets.items():
        folder = os.path.dirname( image_rows[ 0 ][ 'Added_Path' ] )
        checksum = hashlib.sha256( '\n'.join( image[ 'Checksum' ] for image in image_rows ).encode() ).hexdigest()   # as in script 002
        entry = ( identifier, os.path.join( os.path.basename( os.path.dirname( folder ) ), os.path.basename( folder ) ), checksum,
                  [ image[ 'Imported_Path' ] for image in image_rows ], any( image[ 'Status' ] != 'Imported' for image in image_rows ) )
        if folder not in datasets or not entry[ 4 ]:
            datasets[ folder ] = entry
    return datasets


def check_rows( rows, files, sets, project_root, findings ):
    """Check every row. Return the selected datasets: [ ( path, name, identifier, checksum ) ]; and how many rows have Include Yes."""
    datasets, selected, number_selected = datasets_by_path( files, sets ), [], 0
    for line_number, row in rows:
        path, include = row[ 'Added_Path' ], row[ 'Include' ]
        shown = path or 'line ' + str( line_number )
        if include not in ( 'Yes', 'No' ):
            suggestion = { 'yes': 'Yes', 'no': 'No' }.get( include.lower(), '' )
            findings.add( 'Problem', 'Include', include, ( 'empty; ' if include == '' else '' ) + 'allowed: Yes or No' + ( ' (did you mean ' + suggestion + '?)' if suggestion else '' ), shown, line_number )
        if include != 'Yes':
            continue
        number_selected += 1
        problem = lambda message: findings.add( 'Problem', 'Added_Path', '', message, shown, line_number )
        if path not in datasets:
            problem( 'not the path of a file or image set in the map of the imported human input; the paths are not for editing' )
            continue
        identifier, name, checksum, links, retired = datasets[ path ]
        if retired:
            problem( 'no longer in use (retired in the map)' )
            continue
        if not path.startswith( DATASETS_FOLDER ) or ( identifier in files and os.path.splitext( path )[ 1 ].lower() not in DATASET_ENDINGS ):
            problem( 'not images or a video: set Include to No or delete the row' )
        missing = sum( 1 for link in links if not os.path.exists( os.path.join( project_root, 'human', 'input', link ) ) )
        if missing:
            problem( str( missing ) + ' of its ' + str( len( links ) ) + ' imported files cannot be found' )
        selected.append( ( line_number, path, name, identifier, checksum ) )

    for position, what in ( ( 3, 'the same dataset is on more than one row; keep one' ), ( 4, 'exact copies (the same contents); keep one' ) ):
        groups = collections.defaultdict( list )
        for entry in selected:
            groups[ entry[ position ] ].append( entry )
        for same in groups.values():
            if len( same ) < 2 or ( position == 4 and len( { entry[ 3 ] for entry in same } ) < 2 ):
                continue   # one dataset on several rows is reported once, not as a copy
            together = ', '.join( entry[ 1 ] + ' (line ' + str( entry[ 0 ] ) + ')' for entry in same )
            for entry in same:
                findings.add( 'Problem', 'Added_Path', '', what + ': ' + together, entry[ 1 ], entry[ 0 ] )
    if number_selected == 0:
        findings.add( 'Problem', 'Include', '', 'no row has Include Yes', 'the whole selection', 0 )
    return [ entry[ 1 : ] for entry in selected ], number_selected


def print_findings( findings, label, number_of_rows, number_selected ):
    print( '# Selection check: ' + label )
    print( '' )
    print( str( number_of_rows ) + ' rows, ' + str( number_selected ) + ' with Include Yes.' )
    print( 'Result: ' + ( 'no problems.' if findings.count( 'Problem' ) == 0 else 'problems to correct before this version can be used.' ) )
    for kind, title in ( ( 'Problem', 'Problems' ), ):
        groups = findings.grouped( kind )
        if not groups:
            continue
        print( '' )
        print( '## ' + title )
        print( '' )
        for ( column, value, message ), rows in groups.items():
            print( '- ' + column + ( ': "' + value + '"' if value else '' ) + ': ' + message + '. On:' )
            for name, line_number in rows[ : MAXIMUM_NAMES ]:
                print( '    - ' + name + ( ' (line ' + str( line_number ) + ')' if line_number else '' ) )
            if len( rows ) > MAXIMUM_NAMES:
                print( '    - and ' + str( len( rows ) - MAXIMUM_NAMES ) + ' more' )


def tool_versions():
    """The tools this step's later scripts need, or stop."""
    versions = []
    for tool, option in ( ( 'ffprobe', '-version' ), ( 'ffmpeg', '-version' ), ( 'exiftool', '-ver' ) ):
        result = subprocess.run( [ tool, option ], capture_output = True, text = True ) if shutil.which( tool ) else None
        if result is None or result.returncode != 0:
            stop( [ tool + ' is not available. Activate the conda environment movement_primitives_ethogram (environment.yml).' ] )
        versions.append( ( tool, result.stdout.splitlines()[ 0 ] ) )
    try:
        import PIL
        import pillow_heif
    except ImportError as error:
        stop( [ 'A Python package is missing: ' + str( error ), 'Install the conda environment from environment.yml (it lists pillow and pillow-heif).' ] )
    return versions + [ ( 'Pillow', PIL.__version__ ), ( 'pillow-heif', pillow_heif.__version__ ) ]


def main():
    parser = argparse.ArgumentParser( description = 'Check a version of the phase 1 selection of datasets' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_selection', required = True )
    parser.add_argument( '--input_selection_name', default = '', help = 'the name the human gave it, if the file has another (an imported file)' )
    parser.add_argument( '--input_selection_identifier', default = '', help = 'its identifier, if it is imported' )
    parser.add_argument( '--output_selection', default = '', help = 'the selected datasets: path, name, identifier and checksum, if there are no problems' )
    parser.add_argument( '--output_findings', default = '', help = 'every finding, one row each' )
    parser.add_argument( '--output_check_table', default = '', help = 'what the step starts from, if there are no problems' )
    arguments = parser.parse_args()

    if not os.path.isfile( arguments.input_selection ):
        stop( [ 'The selection is not there: ' + arguments.input_selection ] )
    label = arguments.input_selection_name or os.path.basename( arguments.input_selection )
    headers, raw_rows = read_selection( arguments.input_selection )
    names = [ column_name( header ) for header in headers ]
    while names and names[ -1 ] == '':   # empty columns at the end, left by a spreadsheet program
        names.pop()
    missing = [ name for name in COLUMNS if name not in names ]
    repeated = sorted( name for name, count in collections.Counter( names ).items() if count > 1 and name )
    if missing or repeated or '' in names:
        stop( [ 'The columns of ' + label + ' are not those of step 1\'s selection list:' ] +
              ( [ 'missing: ' + ', '.join( missing ) ] if missing else [] ) +
              ( [ 'more than once: ' + ', '.join( repeated ) ] if repeated else [] ) +
              ( [ str( names.count( '' ) ) + ' columns without a header' ] if '' in names else [] ) )

    findings, rows = Findings(), []
    for line_number, cells in raw_rows:
        while len( cells ) > len( names ) and cells[ -1 ] == '':
            cells.pop()
        if len( cells ) != len( names ):
            findings.add( 'Problem', 'Whole row', '', 'has ' + str( len( cells ) ) + ' cells, not ' + str( len( names ) ) + ' (a tab or line break inside a cell, or cells lost)', cells[ 0 ] or 'line ' + str( line_number ), line_number )
            continue
        rows.append( ( line_number, dict( zip( names, cells ) ) ) )
    files, sets = read_map( arguments.input_project_root )
    selected, number_selected = check_rows( rows, files, sets, arguments.input_project_root, findings )

    print_findings( findings, label, len( raw_rows ), number_selected )
    if arguments.output_findings:
        os.makedirs( os.path.dirname( arguments.output_findings ) or '.', exist_ok = True )
        with open( arguments.output_findings, 'w', encoding = 'utf-8' ) as output_file:
            output_file.write( 'Finding (Problem)\tColumn (the selection\'s column)\tValue (the value in the selection)\tMessage (what is wrong, or what is allowed)\tAdded_Path (the row, by its path)\tLine (line number in the selection; 0 for the whole selection)\n' )
            for finding in findings.rows:
                output_file.write( '\t'.join( str( part ) for part in finding ) + '\n' )
    if findings.count( 'Problem' ):
        sys.exit( 1 )
    if arguments.output_check_table:
        facts = [ ( 'Selection', label ), ( 'Selection_Identifier', arguments.input_selection_identifier or 'not imported' ), ( 'Selection_Checksum', sha256_of_file( arguments.input_selection ) ),
                  ( 'Number_Of_Datasets_Selected', str( len( selected ) ) ), ( 'Map', MAP_RELATIVE_PATH ),
                  ( 'Map_Checksum', sha256_of_file( os.path.join( arguments.input_project_root, MAP_RELATIVE_PATH ) ) ) ] + tool_versions()
        os.makedirs( os.path.dirname( arguments.output_check_table ) or '.', exist_ok = True )
        with open( arguments.output_check_table, 'w', encoding = 'utf-8' ) as output_file:
            output_file.write( 'Item (what was checked or counted)\tValue\n' )
            for item, value in facts:
                output_file.write( item + '\t' + value + '\n' )
    if arguments.output_selection:
        os.makedirs( os.path.dirname( arguments.output_selection ) or '.', exist_ok = True )
        with open( arguments.output_selection, 'w', encoding = 'utf-8' ) as output_file:
            output_file.write( 'Added_Path (of the selected dataset, in added/; for an image set: its folder)\tAdded_File_Name (the name the human knows, from the map)\tIdentifier (from the map)\tChecksum (from the map; for an image set: over its images\' checksums in order)\n' )
            for dataset in selected:
                output_file.write( '\t'.join( dataset ) + '\n' )


if __name__ == '__main__':
    main()
