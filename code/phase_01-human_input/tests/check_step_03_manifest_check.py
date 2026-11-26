#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: the test cases of phase 1 step 3's script 001 (check the manifest), run by RUN-test_step_03-verify_datasets.sh on a step 2 template of made-up test data
# Human: Eric Edsinger
"""Usage: python3 check_step_03_manifest_check.py <scratch project> <step 2's template> <scratch folder> <script 001> <step 2's script 006>"""

import importlib.util
import os
import re
import subprocess
import sys

project, template, scratch, script, step_01_script = sys.argv[ 1 : ]
counts = { 'passed': 0, 'failed': 0 }


def check( description, condition, detail = '' ):
    counts[ 'passed' if condition else 'failed' ] += 1
    print( ( '  ASSERT ok: ' if condition else '  ASSERT FAILED: ' ) + description + ( '' if condition else '\n' + detail ) )


def load( path, name ):
    specification = importlib.util.spec_from_file_location( name, path )
    module = importlib.util.module_from_spec( specification )
    specification.loader.exec_module( module )
    return module


sys.dont_write_bytecode = True
checker, step_01 = load( script, 'checker' ), load( step_01_script, 'step_01' )
with open( template, 'r' ) as input_file:
    headers = input_file.readline().rstrip( '\n' ).split( '\t' )
    template_rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file ]
names = [ checker.column_name( header ) for header in headers ]
at = { name: position for position, name in enumerate( names ) }
GOOD = { 'Include': 'Yes', 'Rotation_In_Degrees_Clockwise': '180', 'Interval_Between_Images_In_Seconds': '7', 'Interval_Status': 'Nominal', 'Interval_Evidence': 'setting',
         'Camera_Number': '1', 'What_Counts_As_An_Individual': 'adult sand dollar', 'Individual_Identification_Method': 'tags',
         'Individual_Identification': 'May_Be_Unidentified', 'Scene_Presence_Absence': 'Always_Present', 'Visibility': 'May_Be_Hidden', 'Camera_Perspective': 'From_Top' }


def template_row( part_of_path, kind ):
    return next( row for row in template_rows if row[ at[ 'Kind' ] ] == kind and part_of_path in row[ at[ 'Added_Path' ] ] )


def good( row, **changes ):
    row = list( row )
    for name, value in { **GOOD, **changes }.items():
        row[ at[ name ] ] = value
    return row


image_set = template_row( 'timelapse_A', 'Image_Set' )
other_set = template_row( 'reversed_set', 'Image_Set' )
video_rows = [ row for row in template_rows if row[ at[ 'Kind' ] ] == 'Video' and row[ at[ 'Number_Of_Video_Frames' ] ] ]
original = next( row for row in video_rows if row[ at[ 'Added_File_Name' ] ] == 'phone_clip.MOV' )
with open( os.path.join( project, checker.MAP_RELATIVE_PATH ) ) as input_file:
    copy_in_map = next( parts for parts in ( line.split( '\t' ) for line in input_file ) if parts[ 1 ].endswith( 'copies/phone_clip.MOV' ) )
copied = list( original )   # an exact copy, with its own identifier
for name, value in ( ( 'Identifier', copy_in_map[ 0 ] ), ( 'Added_Path', copy_in_map[ 1 ] ), ( 'Added_File_Name', copy_in_map[ 2 ] ), ( 'Imported_Path', copy_in_map[ 4 ] ) ):
    copied[ at[ name ] ] = value
MANIFEST_NAME = os.path.basename( template )[ 2 : -len( '.tsv' ) ] + '-updated_01.tsv'
video = next( row for row in video_rows if row[ at[ 'Checksum' ] ] != copied[ at[ 'Checksum' ] ] )
images = int( image_set[ at[ 'Number_Of_Images_In_Set' ] ] )
frames = int( video[ at[ 'Number_Of_Video_Frames' ] ] )


def run( rows, text = None, content = None, outputs = False, use_headers = None, name = '' ):
    """Write a manifest and run the check on it. Return ( exit code, output, manifest path )."""
    path = os.path.join( scratch, name or MANIFEST_NAME )
    if content is None:
        text = text if text is not None else ''.join( '\t'.join( row ) + '\n' for row in [ use_headers or headers ] + rows )
        content = text.encode( 'utf-8' )
    with open( path, 'wb' ) as output_file:
        output_file.write( content )
    command = [ sys.executable, script, '--input_project_root', project, '--input_manifest', path ]
    for output_name in ( 'manifest', 'findings' ):
        output = os.path.join( scratch, 'output_' + output_name + '.tsv' )
        if os.path.exists( output ):
            os.remove( output )
        if outputs:
            command += [ '--output_' + output_name, output ]
    result = subprocess.run( command, capture_output = True, text = True )
    return result.returncode, result.stdout + result.stderr


def passes( description, rows, *expected, **options ):
    code, output = run( rows, **options )
    check( description, code == 0 and 'no problems' in output and all( text in output for text in expected ), output )


def fails( description, rows, *expected, **options ):
    code, output = run( rows, **options )
    check( description, code == 1 and 'Traceback' not in output and all( text in output for text in expected ), 'exit ' + str( code ) + '\n' + output )


print( '== The columns and rules are those of step 2\'s template' )
template_columns = { step_01.INCLUDE_HEADER.split( ' (' )[ 0 ]: 'phase 1 step 3' }
template_columns.update( { header.split( ' (' )[ 0 ]: needed_by for header, needed_by in step_01.FILL_IN_COLUMNS } )
check( 'the same columns for the human, in the same order', list( template_columns ) == list( checker.HUMAN_COLUMNS ) )
check( 'needed by the same step or phase', all( checker.HUMAN_COLUMNS[ name ][ 0 ] == needed_by for name, needed_by in template_columns.items() if name in checker.HUMAN_COLUMNS ) )
texts = { header.split( ' (' )[ 0 ]: header for header, _ in step_01.FILL_IN_COLUMNS + [ ( step_01.INCLUDE_HEADER, '' ) ] }
check( 'the same columns are the same for every row of the setup', all( ( 'same for every row' in texts[ name ] ) == rule[ 1 ] for name, rule in checker.HUMAN_COLUMNS.items() ) )
check( 'every listed value is in the template\'s header', all( value in texts[ name ] for name, rule in checker.HUMAN_COLUMNS.items() if isinstance( rule[ 2 ], list ) for value in rule[ 2 ] ) )

print( '== Versions that pass' )
passes( 'a good version', [ good( image_set ), good( video ) ], '2 rows, 2 with Include Yes' )
passes( 'Windows line endings', [], text = '\r\n'.join( '\t'.join( row ) for row in [ headers, good( image_set ) ] ) + '\r\n' )
passes( 'old Mac line endings', [], text = '\r'.join( '\t'.join( row ) for row in [ headers, good( image_set ) ] ) )
passes( 'a byte order mark', [], content = b'\xef\xbb\xbf' + ''.join( '\t'.join( row ) + '\n' for row in [ headers, good( image_set ) ] ).encode() )
passes( 'quotes added by a spreadsheet program, spaces around values, blank rows, empty columns at the end', [],
        text = '\n'.join( '\t'.join( row ) + '\t\t' for row in [ headers, good( image_set, Rotation_In_Degrees_Clockwise = ' 90 ', Note = '"a ""quoted"" note"' ) ] ) + '\n\n' + '\t' * len( headers ) + '\n' )
order = list( reversed( range( len( headers ) ) ) )
passes( 'columns in another order', [ [ good( image_set )[ position ] for position in order ] ], use_headers = [ headers[ position ] for position in order ] )
passes( 'a column of the human\'s own', [ good( image_set ) + [ 'mine' ] ], use_headers = headers + [ 'My_Column' ] )
passes( 'a row with Include No is not checked', [ good( image_set ), good( video, Include = 'No', Rotation_In_Degrees_Clockwise = '17' ) ], '2 rows, 1 with Include Yes' )
passes( 'the whole range used, by number', [ good( image_set, First_Image_To_Use = '1', Last_Image_To_Use = str( images ) ), good( video, Last_Image_To_Use = str( frames ) ) ] )
passes( 'a first image without a last', [ good( image_set, First_Image_To_Use = '2' ) ] )
SIZE = { 'Individual_Smallest_Size': '20', 'Individual_Largest_Size': '60', 'Individual_Size_Unit': 'millimeters' }
passes( 'a size range', [ good( image_set, **SIZE ) ] )
passes( 'a size range with decimals, and smallest equal to largest', [ good( image_set, **{ **SIZE, 'Individual_Smallest_Size': '2.5', 'Individual_Largest_Size': '2.5', 'Individual_Size_Unit': 'centimeters' } ) ] )
passes( 'columns only later phases need may be empty, and are listed', [ good( image_set, Camera_Number = '', Visibility = '' ) ], 'Still empty', 'Camera_Number: needed by phase 2', 'Visibility: needed by phase 8' )
passes( 'every data quality is accepted, and none is needed', [ good( row, Data_Quality = quality ) for row, quality in zip( [ image_set, video ], [ 'Medium_Low', '' ] ) ] )
for quality in ( 'High', 'Medium_High', 'Medium', 'Medium_Low', 'Low' ):
    passes( '  ' + quality, [ good( image_set, Data_Quality = quality ) ] )
for split in ( 'train', 'validation', 'test', 'none' ):
    passes( 'data_split: ' + split, [ good( image_set, data_split = split ), good( video, data_split = 'test' ) ] )
passes( 'a data_split on some rows only is worth a look', [ good( image_set, data_split = 'train' ), good( video ) ], 'Worth a look', 'data_split: empty, though other rows have one' )
check( '  and on none is not', 'data_split' not in run( [ good( image_set ), good( video ) ] )[ 1 ] )
passes( 'individuals_set: a name, different by dataset', [ good( image_set, individuals_set = 'individuals_set_king_1' ), good( video, individuals_set = 'individuals_set_edsinger_1' ) ] )
for term in checker.STATUS_TERMS:
    passes( 'a cell may say why it has no value: ' + term, [ good( image_set, Number_Of_Individuals = term, Camera_Number = term, Individual_Taxon = term, Data_Quality = term, Interval_Evidence = term, Interval_Status = term, Interval_Between_Images_In_Seconds = term ) ] )
passes( '  one that is to be determined is still empty for the phase that needs it', [ good( image_set, Camera_Number = 'status_to_be_determined' ) ], 'Still empty', 'Camera_Number: "status_to_be_determined": needed by phase 2' )
passes( 'an unknown interval needs no number or evidence', [ good( image_set, Interval_Status = 'status_unknown', Interval_Between_Images_In_Seconds = '', Interval_Evidence = '' ) ] )
passes( 'From_Oblique without its angle can wait', [ good( image_set, Camera_Perspective = 'From_Oblique' ) ], 'Camera_Axis_Angle_From_Vertical: needed by phase 8 for From_Oblique' )
varied = [ row for row in template_rows if row[ at[ 'Image_Set_Consistency' ] ].startswith( 'Varies' ) ]
check( 'the test data have a set whose images differ, and one whose images agree', bool( varied ) and other_set[ at[ 'Image_Set_Consistency' ] ].startswith( 'Same' ) )
passes( 'a set whose images differ is worth a look', [ good( varied[ 0 ] ) ], 'Worth a look', 'the images of this set differ' )
check( '  and one whose images agree is not', 'the images of this set differ' not in run( [ good( other_set ) ] )[ 1 ] )
passes( 'a changed name is worth a look, not a problem', [ good( image_set, Added_File_Name = '5/23/2025' ) ], 'Added_File_Name: "5/23/2025": the map has: ' + image_set[ at[ 'Added_File_Name' ] ] )

print( '== Problems' )
for name, value, expected in (
        ( 'Include', 'yes', 'did you mean Yes?' ), ( 'Include', '', 'empty; allowed: Yes or No' ), ( 'Rotation_In_Degrees_Clockwise', '', 'empty; allowed: 0, 90, 180 or 270' ),
        ( 'Rotation_In_Degrees_Clockwise', '-90', 'allowed: 0, 90, 180 or 270' ), ( 'Rotation_In_Degrees_Clockwise', '90.0', 'allowed: 0, 90, 180 or 270' ),
        ( 'data_split', 'training', 'allowed: train, validation, test or none' ), ( 'data_split', 'Test', 'did you mean test?' ), ( 'individuals_set', 'king_1', 'individuals_set_ and a name of your choice' ), ( 'individuals_set', 'individuals_set_King', 'individuals_set_ and a name' ), ( 'individuals_set', 'individuals_set_', 'individuals_set_ and a name' ),
        ( 'Interval_Status', 'Unknown', 'did you mean status_unknown?' ), ( 'Number_Of_Individuals', 'Not Determinable', 'did you mean status_not_determinable?' ), ( 'Note', 'status_lost', 'any text, or one of status_not_applicable' ),
        ( 'Include', 'status_unknown', 'allowed: Yes or No' ), ( 'Rotation_In_Degrees_Clockwise', 'status_to_be_determined', 'allowed: 0, 90, 180 or 270' ), ( 'First_Image_To_Use', 'status_missing', 'a whole number' ),
        ( 'Interval_Between_Images_In_Seconds', 'status_unknown', 'no value, though Interval_Status is Nominal' ),
        ( 'Mirror', 'horizontal', 'did you mean Horizontal?' ), ( 'Data_Quality', 'med-high', 'High, Medium_High, Medium, Medium_Low or Low' ), ( 'Data_Quality', 'high', 'did you mean High?' ), ( 'Interval_Status', 'guess', 'Confirmed, Nominal or status_unknown' ),
        ( 'Interval_Between_Images_In_Seconds', '0', 'a number above 0' ), ( 'Interval_Between_Images_In_Seconds', '7 s', 'a number above 0' ),
        ( 'Interval_Between_Images_In_Seconds', '', 'empty, though Interval_Status is Nominal' ), ( 'Interval_Evidence', '', 'empty, though Interval_Status is Nominal' ),
        ( 'Camera_Number', '0', 'a whole number, 1 or more' ), ( 'Number_Of_Individuals', 'ten', 'a whole number, 0 or more' ),
        ( 'Individual_Smallest_Size', '20 mm', 'a number above 0, without a unit' ), ( 'Individual_Largest_Size', '0', 'a number above 0' ),
        ( 'Individual_Size_Unit', 'mm', 'millimeters, centimeters or meters' ), ( 'Individual_Size_Unit', 'Millimeters', 'did you mean millimeters?' ), ( 'Visibility', 'may be hidden', 'did you mean May_Be_Hidden?' ),
        ( 'Camera_Axis_Angle_From_Vertical', '200', 'degrees, 0 to 180' ), ( 'First_Image_To_Use', '0', 'a whole number, 1 or more' ),
        ( 'First_Image_To_Use', str( images + 1 ), 'beyond the end' ), ( 'Last_Image_To_Use', str( images + 1 ), 'beyond the end' ),
        ( 'Identifier', 'cabbage_outside_data_9999999999', 'not in the map' ), ( 'Identifier', '', 'not in the map' ), ( 'Checksum', 'abc', 'differs from the map' ),
        ( 'Number_Of_Images_In_Set', '1', 'not for editing' ), ( 'Kind', 'Video', 'does not fit the identifier' ) ):
    fails( name + ' "' + value + '"', [ good( image_set, **{ name: value } ) ] + ( [ good( video ) ] if name == 'Include' else [] ), name, expected )
fails( 'a first image after the last', [ good( image_set, First_Image_To_Use = '3', Last_Image_To_Use = '2' ) ], 'after Last_Image_To_Use (2)' )
fails( 'a smallest size above the largest', [ good( image_set, **{ **SIZE, 'Individual_Smallest_Size': '61' } ) ], 'larger than Individual_Largest_Size (60)' )
for column in SIZE:
    fails( 'a size range without ' + column, [ good( image_set, **{ **SIZE, column: '' } ) ], column + ': empty, though the size range is partly filled in' )
fails( 'a last frame beyond a video\'s end', [ good( video, Last_Image_To_Use = str( frames + 1 ) ) ], 'has ' + str( frames ) + ' images (or frames)' )
fails( 'the same dataset twice, reported once per row and not as a copy', [ good( image_set ), good( image_set ) ], 'the same dataset is on more than one row; keep one: ' + image_set[ at[ 'Added_File_Name' ] ] + ' (line 2), ' + image_set[ at[ 'Added_File_Name' ] ] + ' (line 3)' )
check( '  (not as a copy)', 'exact copies' not in run( [ good( image_set ), good( image_set ) ] )[ 1 ] )
fails( 'two datasets with the same contents', [ good( original ), good( copied ) ], 'exact copies (the same contents); keep one: ' + original[ at[ 'Added_File_Name' ] ] + ' (line 2), phone_clip.MOV (line 3)' )
fails( 'a value that should be the same for the setup', [ good( image_set ), good( video, Visibility = 'Always_Visible' ) ], 'must be the same on every row' )
fails( 'a value given on only some rows of the setup', [ good( image_set, Individual_Taxon = 'Dendraster excentricus' ), good( video ) ], 'Individual_Taxon', 'must be the same on every row' )
fails( 'a document included', [ good( image_set ), good( video, Kind = 'Document' ) ], 'not images or a video' )
fails( 'no row included', [ good( image_set, Include = 'No' ) ], 'no row has Include Yes' )
fails( 'a row with a cell too few', [ good( image_set ), good( video )[ : -1 ] ], 'has ' + str( len( headers ) - 1 ) + ' cells, not ' + str( len( headers ) ) )
fails( 'a line break inside a cell', [], 'cells, not', text = '\n'.join( '\t'.join( row ) for row in [ headers, good( image_set, Note = '"two\nlines"' ) ] ) )
code, output = run( [ good( image_set, Rotation_In_Degrees_Clockwise = '1', Mirror = 'x', Visibility = 'y' ), good( video, Interval_Status = 'z' ) ] )
check( 'every problem at once', code == 1 and all( text in output for text in ( '"1"', '"x"', '"y"', '"z"' ) ), output )
check( 'the row by its name, with its line', image_set[ at[ 'Added_File_Name' ] ] + ' (line 2)' in output and video[ at[ 'Added_File_Name' ] ] + ' (line 3)' in output, output )

print( '== Against the selection' )
fails( 'a dataset that was not selected', [ good( image_set ), good( copied ) ], 'not in the selection this manifest was made from', copied[ at[ 'Identifier' ] ] )
passes( 'a selected dataset that is left out is worth a look', [ good( image_set ) ], 'selected in step 1, and left out here', video[ at[ 'Added_File_Name' ] ] )
passes( '  and so is one set to No', [ good( image_set ), good( video, Include = 'No' ) ], 'selected in step 1, and left out here', video[ at[ 'Added_File_Name' ] ] )
fails( 'a name that does not say which selection', [ good( image_set ) ], 'does not say which selection it was made from', name = 'my_manifest-updated_01.tsv' )
fails( 'a name with a selection that is not imported', [ good( image_set ) ], 'cabbage_input_9999999999, is not an imported selection in use', name = 'cabbage-phase_01-human_manifest_template-selection_cabbage_input_9999999999-updated_01.tsv' )

print( '== Files in place, and refusals' )
link = os.path.join( project, 'human', 'input', video[ at[ 'Imported_Path' ] ] )
folder = os.path.dirname( link )
os.chmod( folder, 0o755 )
os.rename( link, link + '.away' )
fails( 'an imported file that is gone', [ good( video ) ], '1 of its 1 imported files cannot be found' )
os.rename( link + '.away', link )
passes( '  (and back)', [ good( video ) ] )
fails( 'a missing column', [ good( image_set )[ 1 : ] ], 'missing: Added_File_Name', use_headers = headers[ 1 : ] )
fails( 'a column twice', [ good( image_set ) + [ '' ] ], 'more than once: Include', use_headers = headers + [ 'Include (again)' ] )
fails( 'not tab-separated', [], 'not tab-separated', text = 'a,b,c\n1,2,3\n' )
fails( 'not text', [], 'not UTF-8 text', content = b'PK\x03\x04\xff\xfe\xfa' )
fails( 'empty', [], 'is empty', text = '\n' )
missing = subprocess.run( [ sys.executable, script, '--input_project_root', project, '--input_manifest', 'nowhere.tsv' ], capture_output = True, text = True )
check( 'a manifest that is not there', missing.returncode == 1 and 'not there' in missing.stderr )

map_path = os.path.join( project, checker.MAP_RELATIVE_PATH )
with open( map_path, 'r' ) as input_file:
    map_text = input_file.read()
os.chmod( map_path, 0o644 )
with open( map_path, 'w' ) as output_file:
    output_file.write( re.sub( '(?m)^(' + video[ at[ 'Identifier' ] ] + '\t.*\t)Imported(\t)', r'\1Retired\2', map_text ) )
fails( 'a retired identifier', [ good( video ) ], 'retired (no longer in use)' )
with open( map_path, 'w' ) as output_file:
    output_file.write( re.sub( '(?m)^(' + image_set[ at[ 'Identifier' ] ] + '_image_0*1\t.*\t)Imported(\t)', r'\1Retired\2', map_text ) )
fails( 'a set with a retired image', [ good( image_set ) ], '1 of its ' + str( images ) + ' images are retired' )
with open( map_path, 'w' ) as output_file:
    output_file.write( map_text.replace( 'Identifier (', 'Other (', 1 ) )
fails( 'a map with other columns', [ good( video ) ], 'different columns' )
with open( map_path, 'w' ) as output_file:
    output_file.write( map_text )

print( '== What a run gets' )
code, output = run( [], text = '\r\n'.join( '\t'.join( row ) for row in [ headers, good( image_set, Note = '"a ""b"""' ), good( video, Include = 'No' ) ] ), outputs = True )
written = open( os.path.join( scratch, 'output_manifest.tsv' ) ).read().split( '\n' ) if os.path.exists( os.path.join( scratch, 'output_manifest.tsv' ) ) else []
check( 'the cleaned manifest: the template\'s headers and the rows with Include Yes', code == 0 and len( written ) == 3 and written[ 0 ].split( '\t' ) == headers and written[ 1 ].split( '\t' ) == good( image_set, Note = 'a "b"' ), output )
check( 'the findings table is written', os.path.exists( os.path.join( scratch, 'output_findings.tsv' ) ) )
code, output = run( [ good( image_set, Mirror = 'x' ) ], outputs = True )
check( 'with a problem: findings but no cleaned manifest', code == 1 and os.path.exists( os.path.join( scratch, 'output_findings.tsv' ) ) and not os.path.exists( os.path.join( scratch, 'output_manifest.tsv' ) ) )
before = open( os.path.join( scratch, MANIFEST_NAME ), 'rb' ).read()
run( None, content = before )
check( 'the manifest itself is not changed', open( os.path.join( scratch, MANIFEST_NAME ), 'rb' ).read() == before )

print( '' )
print( 'Checks passed: ' + str( counts[ 'passed' ] ) + ', failed: ' + str( counts[ 'failed' ] ) + '.' )
sys.exit( 1 if counts[ 'failed' ] else 0 )
