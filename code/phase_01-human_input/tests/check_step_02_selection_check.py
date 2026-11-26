#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: the test cases of phase 1 step 2's script 001 (check the selection), run by RUN-test_step_02-describe_datasets.sh on step 1's list of made-up test data
# Human: Eric Edsinger
"""Usage: python3 check_step_02_selection_check.py <scratch project> <step 1's selection list> <scratch folder> <script 001>"""

import importlib.util
import os
import re
import subprocess
import sys

project, selection_list, scratch, script = sys.argv[ 1 : ]
counts = { 'passed': 0, 'failed': 0 }
with open( selection_list ) as input_file:
    headers = input_file.readline().rstrip( '\n' ).split( '\t' )
    list_rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file ]
names = [ header.replace( 'Human Input Required: ', '' ).split( ' (' )[ 0 ] for header in headers ]
at = { name: position for position, name in enumerate( names ) }


def check( description, condition, detail = '' ):
    counts[ 'passed' if condition else 'failed' ] += 1
    print( ( '  ASSERT ok: ' if condition else '  ASSERT FAILED: ' ) + description + ( '' if condition else '\n' + str( detail ) ) )


def row( part_of_path, include = 'Yes' ):
    found = list( next( line for line in list_rows if part_of_path in line[ at[ 'Added_Path' ] ] ) )
    found[ at[ 'Include' ] ] = include
    return found


def run( rows, text = None, content = None, outputs = False ):
    path = os.path.join( scratch, 'selection-updated_01.tsv' )
    if content is None:
        content = ( text if text is not None else ''.join( '\t'.join( line ) + '\n' for line in [ headers ] + rows ) ).encode()
    with open( path, 'wb' ) as output_file:
        output_file.write( content )
    command = [ sys.executable, script, '--input_project_root', project, '--input_selection', path ]
    for name in ( 'selection', 'findings', 'check_table' ):
        output = os.path.join( scratch, 'selection_output_' + name + '.tsv' )
        if os.path.exists( output ):
            os.remove( output )
        if outputs:
            command += [ '--output_' + name, output ]
    result = subprocess.run( command, capture_output = True, text = True )
    return result.returncode, result.stdout + result.stderr


def passes( description, rows, *expected, **options ):
    code, output = run( rows, **options )
    check( description, code == 0 and 'no problems' in output and all( text in output for text in expected ), output )


def fails( description, rows, *expected, **options ):
    code, output = run( rows, **options )
    check( description, code == 1 and 'Traceback' not in output and all( text in output for text in expected ), 'exit ' + str( code ) + '\n' + output )


sys.dont_write_bytecode = True
def load( path ):
    specification = importlib.util.spec_from_file_location( 'module', path )
    module = importlib.util.module_from_spec( specification )
    specification.loader.exec_module( module )
    return module


rows_script = load( os.path.join( os.path.dirname( script ), '002-python-filter_and_expand_rows_from_map.py' ) )
check( 'videos and images are known by the same endings as in script 002', set( load( script ).DATASET_ENDINGS ) == set( rows_script.KINDS___ENDINGS[ 'Video' ] + rows_script.KINDS___ENDINGS[ 'Image' ] ) )
image_set, video, unselected = row( 'timelapse_A' ), row( 'portrait_clip' ), row( 'phone_portrait', 'No' )
passes( 'a set and a video selected', [ image_set, video, unselected ], '3 rows, 2 with Include Yes' )
passes( 'the other rows deleted', [ image_set ], '1 rows, 1 with Include Yes' )
passes( 'Windows line endings, quotes, spaces, blank rows and empty columns at the end', [], text = '\r\n'.join( '\t'.join( line ) + '\t\t' for line in [ headers, row( 'timelapse_A', ' "Yes" ' ) ] ) + '\r\n\r\n\t\t\r\n' )
passes( 'a byte order mark, and old Mac line endings', [], content = b'\xef\xbb\xbf' + '\r'.join( '\t'.join( line ) for line in [ headers, image_set ] ).encode() )
passes( 'columns in the other order', [], text = '\n'.join( '\t'.join( reversed( line ) ) for line in [ headers, image_set ] ) )
passes( 'what is wrong in a row with Include No does not matter', [ image_set, [ 'added/outside_data/nowhere.mov', 'No' ] ] )
fails( 'Include "yes"', [ row( 'timelapse_A', 'yes' ), video ], 'did you mean Yes?' )
fails( 'Include empty', [ row( 'timelapse_A', '' ), video ], 'empty; allowed: Yes or No' )
fails( 'nothing selected', [ unselected ], 'no row has Include Yes' )
fails( 'a document selected', [ image_set, row( 'table.tsv' ) ], 'not images or a video', 'table.tsv (line 3)' )
fails( 'a path that was changed', [ [ image_set[ 0 ] + 'x', 'Yes' ] ], 'not the path of a file or image set in the map' )
fails( 'a single image of a set', [ [ image_set[ 0 ] + '/image_001.jpg', 'Yes' ] ], 'not the path of a file or image set in the map' )
fails( 'the same dataset twice', [ video, video ], 'the same dataset is on more than one row', '(line 2)', '(line 3)' )
check( '  and not as a copy', 'exact copies' not in run( [ video, video ] )[ 1 ] )
copy = row( 'copies/phone_clip' )
other = row( next( line[ 0 ] for line in list_rows if line[ 0 ].endswith( '/phone_clip.MOV' ) and 'copies' not in line[ 0 ] ) )
fails( 'exact copies, told apart by their paths', [ other, copy ], 'exact copies (the same contents); keep one: ' + other[ 0 ] + ' (line 2), ' + copy[ 0 ] + ' (line 3)' )
fails( 'a cell too few', [ image_set, video[ : 1 ] ], 'has 1 cells, not 2' )
fails( 'a missing column', [], 'missing: Include', text = 'Added_Path (x)\tOther\n' + image_set[ 0 ] + '\tYes\n' )
fails( 'not tab-separated', [], 'not tab-separated', text = 'a,b\n1,2\n' )
fails( 'not text', [], 'not UTF-8 text', content = b'PK\x03\x04\xff\xfe' )
fails( 'empty', [], 'is empty', text = '\n' )
code, output = run( [ [ image_set[ 0 ] + 'x', 'Yes' ], row( 'portrait_clip', 'maybe' ) ] )
check( 'every problem at once, by path and line', code == 1 and 'timelapse_Ax (line 2)' in output and 'portrait_clip.MOV (line 3)' in output, output )
map_path = os.path.join( project, 'human', 'input', 'imported', 'human_input_identifiers.tsv' )
map_text = open( map_path ).read()
video_in_map = next( line.split( '\t' ) for line in map_text.splitlines() if line.split( '\t' )[ 1 ] == video[ 0 ] )
link = os.path.join( project, 'human', 'input', video_in_map[ 4 ] )
os.chmod( os.path.dirname( link ), 0o755 )
os.rename( link, link + '.away' )
fails( 'a file that is gone', [ video ], '1 of its 1 imported files cannot be found' )
os.rename( link + '.away', link )
os.chmod( map_path, 0o644 )
open( map_path, 'w' ).write( re.sub( '(?m)^(' + video_in_map[ 0 ] + '\t.*\t)Imported(\t)', r'\1Retired\2', map_text ) )
fails( 'a retired file', [ video ], 'no longer in use' )
retired_row = '\t'.join( [ 'cabbage_outside_data_0000009999' ] + video_in_map[ 1 : 10 ] + [ 'Retired' ] + video_in_map[ 11 : ] )
open( map_path, 'w' ).write( map_text + retired_row + '\n' )
passes( 'a path with both a retired and a current identifier is the current one', [ video ] )
set_identifier = next( line.split( '\t' )[ 13 ].split( ' ' )[ 0 ] for line in map_text.splitlines() if line.split( '\t' )[ 1 ].startswith( image_set[ 0 ] + '/' ) )
open( map_path, 'w' ).write( re.sub( '(?m)^(' + set_identifier + '_image_0*1\t.*\t)Imported(\t)', r'\1Retired\2', map_text ) )
fails( 'a set with a retired image', [ image_set ], 'no longer in use' )
open( map_path, 'w' ).write( map_text )
code, output = run( [ image_set, unselected, video ], outputs = True )
kept = [ line.split( '\t' ) for line in open( os.path.join( scratch, 'selection_output_selection.tsv' ) ).read().splitlines() ]
check( 'in a run: the selected datasets, with their name, identifier and checksum from the map, and what the step starts from', code == 0 and len( kept ) == 3 and kept[ 2 ] == [ video[ 0 ], video_in_map[ 2 ], video_in_map[ 0 ], video_in_map[ 3 ] ] and
       kept[ 1 ][ 1 ].endswith( '/timelapse_A' ) and kept[ 1 ][ 2 ] == set_identifier and 'ffmpeg\t' in open( os.path.join( scratch, 'selection_output_check_table.tsv' ) ).read(), kept )
code, output = run( [ [ 'x', 'Yes' ] ], outputs = True )
check( 'with a problem: the findings only', code == 1 and os.path.exists( os.path.join( scratch, 'selection_output_findings.tsv' ) ) and not os.path.exists( os.path.join( scratch, 'selection_output_selection.tsv' ) ) and not os.path.exists( os.path.join( scratch, 'selection_output_check_table.tsv' ) ) )
sys.exit( 1 if counts[ 'failed' ] else 0 )
