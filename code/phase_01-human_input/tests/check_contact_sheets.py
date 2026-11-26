#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: the test cases of the contact sheets script of phase 1 (step 2's 007 and step 3's 002, the same script), run by RUN-test_step_03-verify_datasets.sh on made-up images and videos whose frames and corners can be recognized
# Human: Eric Edsinger
"""Usage: python3 check_contact_sheets.py <scratch folder> <the contact sheets script>"""

import hashlib
import importlib.util
import os
import subprocess
import sys

from PIL import Image

scratch, script = sys.argv[ 1 : ]
sys.dont_write_bytecode = True
specification = importlib.util.spec_from_file_location( 'sheets', script )
sheets = importlib.util.module_from_spec( specification )
specification.loader.exec_module( sheets )
counts = { 'passed': 0, 'failed': 0 }
project = os.path.join( scratch, 'sheets_project' )
imported = os.path.join( project, 'human', 'input', 'imported' )
os.makedirs( imported )
RED, GREEN, BLUE, WHITE = ( 255, 0, 0 ), ( 0, 255, 0 ), ( 0, 0, 255 ), ( 255, 255, 255 )


def check( description, condition, detail = '' ):
    counts[ 'passed' if condition else 'failed' ] += 1
    print( ( '  ASSERT ok: ' if condition else '  ASSERT FAILED: ' ) + description + ( '' if condition else '\n' + str( detail ) ) )


def corners( image ):
    """Corner colors, clockwise from the top left, as R, G, B or W."""
    width, height = image.size
    letters = ''
    for x, y in ( ( 0.2, 0.2 ), ( 0.8, 0.2 ), ( 0.8, 0.8 ), ( 0.2, 0.8 ) ):
        pixel = image.convert( 'RGB' ).getpixel( ( int( width * x ), int( height * y ) ) )
        letters += min( zip( 'RGBW', ( RED, GREEN, BLUE, WHITE ) ), key = lambda item: sum( abs( a - b ) for a, b in zip( item[ 1 ], pixel ) ) )[ 0 ]
    return letters


def corner_image( size = ( 640, 360 ) ):
    """Red top left, green top right, blue bottom right, white bottom left."""
    image = Image.new( 'RGB', ( 2, 2 ) )
    for position, color in ( ( ( 0, 0 ), RED ), ( ( 1, 0 ), GREEN ), ( ( 1, 1 ), BLUE ), ( ( 0, 1 ), WHITE ) ):
        image.putpixel( position, color )
    return image.resize( size, Image.Resampling.NEAREST )


def ffmpeg( *parts ):
    subprocess.run( [ 'ffmpeg', '-v', 'error', '-y' ] + list( parts ), check = True )


def gray( image ):
    return image.convert( 'L' ).resize( ( 1, 1 ) ).getpixel( ( 0, 0 ) )


# Videos: frame N has gray level 2 x N (100 frames, with B frames and one key frame per 50); and one of the corners, with a turn stored
frames = os.path.join( scratch, 'gray_frames' )
os.makedirs( frames )
for number in range( 1, 101 ):
    Image.new( 'RGB', ( 160, 90 ), ( 2 * number, ) * 3 ).save( os.path.join( frames, '%04d.png' % number ) )
counted = os.path.join( imported, 'video_counted.mp4' )
ffmpeg( '-framerate', '30', '-i', os.path.join( frames, '%04d.png' ), '-c:v', 'libx264', '-bf', '3', '-g', '50', '-crf', '1', '-pix_fmt', 'yuv444p', counted )
corner_image().save( os.path.join( scratch, 'corner.png' ) )
plain = os.path.join( scratch, 'corners.mp4' )
ffmpeg( '-loop', '1', '-i', os.path.join( scratch, 'corner.png' ), '-frames:v', '5', '-c:v', 'libx264', '-crf', '1', '-pix_fmt', 'yuv444p', plain )
turned_video = os.path.join( imported, 'video_turned.mp4' )
ffmpeg( '-display_rotation', '-90', '-i', plain, '-c', 'copy', turned_video )   # players turn it 90 degrees clockwise
with open( os.path.join( imported, 'video_broken.mp4' ), 'wb' ) as output_file:
    output_file.write( b'not a video' )

# An image set of 100 images (image N has gray level 2 x N), with a .JPG ending in the middle; a set of corner images with orientation tags; single images
map_rows = []


def add_image( set_identifier, number, image, ending = '.jpg', **options ):
    name = set_identifier + '_image_%03d' % number + ending
    image.save( os.path.join( imported, name ), **options )
    map_rows.append( ( set_identifier + '_image_%03d' % number, 'imported/' + name, set_identifier, 'Imported' ) )


for number in range( 100, 0, -1 ):   # not in order in the map
    add_image( 'set_gray', number, Image.new( 'RGB', ( 160, 90 ), ( 2 * number, ) * 3 ), '.JPG' if number == 50 else '.jpg', quality = 95 )
map_rows.append( ( 'set_gray_image_101', 'imported/gone.jpg', 'set_gray', 'Retired' ) )
for number, tag in enumerate( ( 1, 3, 6, 8 ), start = 1 ):
    exif = Image.Exif()
    exif[ 274 ] = tag
    add_image( 'set_tags', number, corner_image(), exif = exif, quality = 95 )
add_image( 'set_damaged', 1, corner_image() )
with open( os.path.join( imported, 'set_damaged_image_002.jpg' ), 'wb' ) as output_file:
    output_file.write( open( os.path.join( imported, 'set_damaged_image_001.jpg' ), 'rb' ).read()[ : 300 ] )
map_rows.append( ( 'set_damaged_image_002', 'imported/set_damaged_image_002.jpg', 'set_damaged', 'Imported' ) )
corner_image().save( os.path.join( imported, 'single.png' ) )
corner_image().save( os.path.join( imported, 'single.heic' ) )
with open( os.path.join( imported, 'human_input_identifiers.tsv' ), 'w' ) as output_file:
    output_file.write( 'Identifier (x)\tImported_Path (x)\tImage_Set_Sequential (x)\tStatus (x)\n' )
    for identifier, path, set_identifier, status in map_rows:
        output_file.write( '\t'.join( [ identifier, path, set_identifier + ' (folder)', status ] ) + '\n' )

COLUMNS = [ 'Added_File_Name', 'Human Input Required: Rotation_In_Degrees_Clockwise (x)', 'Human Input Optional: Mirror (x)', 'Human Input Optional: First_Image_To_Use (x)',
            'Human Input Optional: Last_Image_To_Use (x)', 'Human Input Optional: Conditions (x)', 'Kind (x)', 'Identifier (x)', 'Imported_Path (x)', 'Number_Of_Video_Frames (x)' ]


def dataset( identifier, kind, path = '', frames = '', rotation = '0', mirror = '', first = '', last = '', name = '' ):
    return [ name or 'folder (2.5K)/' + identifier, rotation, mirror, first, last, 'No sand', kind, identifier, 'imported/' + path, frames ]


def run( *datasets, cores = 8, options = () ):
    manifest = os.path.join( scratch, 'sheets_manifest.tsv' )
    with open( manifest, 'w' ) as output_file:
        output_file.write( '\n'.join( '\t'.join( row ) for row in [ COLUMNS ] + list( datasets ) ) + '\n' )
    output = os.path.join( scratch, 'sheets_output' )
    result = subprocess.run( [ sys.executable, script, '--input_project_root', project, '--input_manifest', manifest, '--input_cores', str( cores ), '--output_folder', os.path.join( output, '2-contact_sheets' ),
                               '--output_overview', os.path.join( output, '2-overview.jpg' ), '--output_table', os.path.join( output, '2-contact_sheets.tsv' ) ] + list( options ), capture_output = True, text = True )
    table = []
    if result.returncode == 0:
        with open( os.path.join( output, '2-contact_sheets.tsv' ) ) as input_file:
            table = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file ][ 1 : ]
    return result, output, table


def fails( description, *datasets, expected ):
    for leftover in ( '2-overview.jpg', '2-contact_sheets.tsv' ):
        path = os.path.join( scratch, 'sheets_output', leftover )
        if os.path.exists( path ):
            os.remove( path )
    result, output, _ = run( *datasets )
    check( description, result.returncode == 1 and 'Traceback' not in result.stderr and all( text in result.stderr for text in expected ) and not os.path.exists( os.path.join( output, '2-contact_sheets' ) ) and
           not os.path.exists( os.path.join( output, '2-overview.jpg' ) ) and not os.path.exists( os.path.join( output, '2-contact_sheets.tsv' ) ), result.stdout + result.stderr )


before = { name: hashlib.sha256( open( os.path.join( imported, name ), 'rb' ).read() ).hexdigest() for name in os.listdir( imported ) }

print( '== Which images' )
parts = sheets.choose_parts( 11, 90 )
check( 'start, whole and end, of the usable part', [ ( numbers[ 0 ], numbers[ -1 ], len( numbers ) ) for _, numbers in parts ] == [ ( 11, 26, 16 ), ( 11, 90, 24 ), ( 75, 90, 16 ) ], parts )
check( 'evenly spread: rising, steps even to within one', all( 3 <= b - a <= 4 for a, b in zip( parts[ 1 ][ 1 ], parts[ 1 ][ 1 ][ 1 : ] ) ), parts[ 1 ] )
check( '56 images are shown whole, 57 in three parts', len( sheets.choose_parts( 1, 56 ) ) == 1 and len( sheets.choose_parts( 1, 56 )[ 0 ][ 1 ] ) == 56 and len( sheets.choose_parts( 1, 57 ) ) == 3 )
check( 'the overview image: the second evenly spread one, or the only one', sheets.overview_number( 11, 90 ) == parts[ 1 ][ 1 ][ 1 ] and sheets.overview_number( 5, 5 ) == 5 )

parts = sheets.choose_parts( 1, 100, 0, 30 )
check( 'options: no images at the ends, 30 evenly spread', [ len( numbers ) for _, numbers in parts ] == [ 30 ] and parts[ 0 ][ 1 ][ 0 ] == 1 and parts[ 0 ][ 1 ][ -1 ] == 100, parts )
check( 'options: the overview\'s image', [ sheets.overview_number( 11, 90, choice ) for choice in ( 'first', 'middle', 'last' ) ] == [ 11, 50, 90 ] and sheets.overview_number( 5, 5, 'middle' ) == 5 )

print( '== The right images' )
wanted = [ 1, 2, 17, 49, 50, 51, 99, 100 ]
read = sheets.read_frames( counted, wanted + [ 50 ], 2 )
check( 'frame N of a video is frame N, counting from 1 (B frames, several key frames)', sorted( read ) == wanted and all( abs( gray( image ) - 2 * number ) <= 2 for number, image in read.items() ), { number: gray( image ) for number, image in read.items() } )
check( 'a video\'s frames are counted in the file', sheets.number_of_frames( counted ) == 100 )
paths = sheets.image_set_files( project, [ 'set_gray' ] )[ 'set_gray' ]
check( 'a set\'s images come from the map, in order, retired ones left out, whatever their ending', len( paths ) == 100 and paths[ 0 ].endswith( '_001.jpg' ) and paths[ 49 ].endswith( '_050.JPG' ), paths[ : 2 ] )
read = sheets.read_images( paths, wanted )
check( 'image N of a set is image N', all( abs( gray( image ) - 2 * number ) <= 2 for number, image in read.items() ), { number: gray( image ) for number, image in read.items() } )

print( '== The right way up' )
turns = { ( '0', '' ): 'RGBW', ( '90', '' ): 'WRGB', ( '180', '' ): 'BWRG', ( '270', '' ): 'GBWR', ( '0', 'Horizontal' ): 'GRWB', ( '90', 'Horizontal' ): 'RWBG', ( '0', 'None' ): 'RGBW' }
for ( rotation, mirror ), expected in turns.items():
    image = sheets.turn( corner_image(), { 'Rotation_In_Degrees_Clockwise': rotation, 'Mirror': mirror } )
    check( 'turned ' + rotation + ' clockwise' + ( ', then mirror ' + mirror if mirror else '' ), corners( image ) == expected and ( image.size == ( 360, 640 ) ) == ( rotation in ( '90', '270' ) ), corners( image ) )
tags = sheets.read_images( sheets.image_set_files( project, [ 'set_tags' ] )[ 'set_tags' ], [ 1, 2, 3, 4 ] )
check( 'an image\'s orientation tag is applied first (1, 3, 6, 8)', [ corners( tags[ number ] ) for number in ( 1, 2, 3, 4 ) ] == [ 'RGBW', 'BWRG', 'WRGB', 'GBWR' ], [ corners( tags[ number ] ) for number in tags ] )
check( 'tag 8, then 90 clockwise, gives the image as stored (as 17.17.53)', corners( sheets.turn( tags[ 4 ], { 'Rotation_In_Degrees_Clockwise': '90', 'Mirror': '' } ) ) == 'RGBW' )
video = sheets.read_frames( turned_video, [ 1 ], 2 )[ 1 ]
check( 'the turn stored in a video is applied first', corners( video ) == 'WRGB' and video.height > video.width, corners( video ) )
for name in ( 'single.png', 'single.heic' ):
    check( 'a single image is read: ' + name, corners( sheets.read_images( [ os.path.join( imported, name ) ], [ 1 ] )[ 1 ] ) == 'RGBW' )
print( '== Images of more than 8 bits a value' )
for mode in ( 'I;16', 'I', 'F' ):
    count = 64 * 48
    if mode == 'I;16':
        deep = Image.frombytes( 'I;16', ( 64, 48 ), b''.join( ( 300 + position * 1000 // count ).to_bytes( 2, 'little' ) for position in range( count ) ) )   # 300 to 1299: all above 255
    else:
        deep = Image.new( mode, ( 64, 48 ) )
        deep.putdata( [ 300 + position * 1000 // count for position in range( count ) ] if mode == 'I' else [ 0.001 * position for position in range( count ) ] )
    deep.save( os.path.join( scratch, 'deep.tif' ) )
    shown = sheets.read_images( [ os.path.join( scratch, 'deep.tif' ) ], [ 1 ] )[ 1 ]
    darkest, brightest = shown.convert( 'L' ).getextrema()
    check( mode + ': from its darkest to its brightest, not all white; and marked as scaled', darkest <= 3 and brightest >= 252 and 110 < shown.getpixel( ( 32, 24 ) )[ 0 ] < 145 and shown.info[ 'scaled_for_display' ] )
flat = Image.new( 'I', ( 64, 48 ), 5000 )
flat.save( os.path.join( scratch, 'flat.tif' ) )
check( 'an image of one value only is read too', sheets.read_images( [ os.path.join( scratch, 'flat.tif' ) ], [ 1 ] )[ 1 ].size == ( 64, 48 ) )
Image.new( 'RGB', ( 64, 48 ), 'gray' ).save( os.path.join( scratch, 'plain.png' ) )
check( 'an 8-bit image is not scaled', not sheets.read_images( [ os.path.join( scratch, 'plain.png' ) ], [ 1 ] )[ 1 ].info[ 'scaled_for_display' ] )

image = sheets.turn( corner_image(), { 'Rotation_In_Degrees_Clockwise': '', 'Mirror': '' } )
check( 'an empty rotation (step 2) is no turn', corners( image ) == 'RGBW' and sheets.how_shown( { 'Rotation_In_Degrees_Clockwise': '', 'Mirror': '' } ) == 'as a viewer shows it' )

print( '== Whole runs' )
result, output, table = run( dataset( 'video_a', 'Video', 'video_counted.mp4', '100', rotation = '180', first = '11', last = '90' ), dataset( 'set_gray', 'Image_Set', first = '3' ), dataset( 'set_tags', 'Image_Set' ),
                             dataset( 'video_b', 'Video', 'video_turned.mp4', '5', rotation = '270' ), dataset( 'single_c', 'Image', 'single.heic', mirror = 'Horizontal' ) )
check( 'a run of every kind succeeds', result.returncode == 0 and 'Made 5 contact sheets' in result.stdout, result.stdout + result.stderr )
check( 'the table: in the manifest\'s order, with numbers, usable part and turn', [ row[ 0 ] for row in table ] == [ 'video_a', 'set_gray', 'set_tags', 'video_b', 'single_c' ] and
       [ row[ 3 : 8 ] for row in table ] == [ [ '100', '11', '90', '180', 'None' ], [ '100', '3', '100', '0', 'None' ], [ '4', '1', '4', '0', 'None' ], [ '5', '1', '5', '270', 'None' ], [ '1', '1', '1', '0', 'Horizontal' ] ], table )
names = sorted( os.listdir( os.path.join( output, '2-contact_sheets' ) ) )
check( 'one sheet per dataset, named by the name the human knows and the identifier', names == sorted( row[ 2 ] for row in table ) and 'folder_2.5K_video_a-video_a.jpg' in names, names )
with Image.open( os.path.join( output, '2-contact_sheets', table[ 3 ][ 2 ] ) ) as sheet:
    sheet = sheet.convert( 'RGB' )
    left, top = sheets.GAP, sheets.GAP + 2 * sheets.LABEL_HEIGHT + sheets.GAP + sheets.LABEL_HEIGHT + sheets.LABEL_HEIGHT
    first_image = sheet.crop( ( left, top, left + sheets.SIZE_IN_PIXELS, top + sheets.SIZE_IN_PIXELS * 9 // 16 ) )
check( 'on the sheet: the stored turn of 90, then 270 from the manifest, is upright again', corners( first_image ) == 'RGBW', corners( first_image ) )
with Image.open( os.path.join( output, '2-overview.jpg' ) ) as overview:
    check( 'the overview has one image per dataset, five per row', overview.width > 4 * sheets.OVERVIEW_SIZE_IN_PIXELS * 0.5 and overview.height < 2 * sheets.OVERVIEW_SIZE_IN_PIXELS + 100, overview.size )
result, _, changed = run( dataset( 'video_a', 'Video', 'video_counted.mp4', '100' ), options = ( '--input_images_at_each_end', '4', '--input_images_evenly_spread', '8', '--input_overview_image', 'middle' ) )
check( 'a run with options', result.returncode == 0 and changed[ 0 ][ 8 ] == '50', result.stderr )
for options in ( ( '--input_images_evenly_spread', '1' ), ( '--input_images_at_each_end', '-1' ), ( '--input_overview_image', 'best' ) ):
    result, _, _ = run( dataset( 'single_c', 'Image', 'single.png' ), options = options )
    check( 'refused: ' + ' '.join( options ), result.returncode == 2 )
run( dataset( 'single_c', 'Image', 'single.png' ) )
leftover = os.path.join( output, '2-contact_sheets', 'old.jpg' )
open( leftover, 'w' ).close()
result, _, _ = run( dataset( 'single_c', 'Image', 'single.png' ), dataset( 'single_d', 'Image', 'single.png' ), cores = 1 )
check( 'made again: sheets of an earlier attempt are gone; one core is enough; the same name twice gives two sheets', result.returncode == 0 and not os.path.exists( leftover ) and len( os.listdir( os.path.dirname( leftover ) ) ) == 2, result.stderr )

print( '== Problems' )
fails( 'a video with another number of frames than the manifest says', dataset( 'video_a', 'Video', 'video_counted.mp4', '99' ), expected = [ 'folder (2.5K)/video_a (video_a)', 'has 100 frames', '"99"' ] )
fails( 'a usable part past the end', dataset( 'set_gray', 'Image_Set', last = '101' ), expected = [ '1 to 101', '100 images' ] )
fails( 'a first image after the last', dataset( 'set_gray', 'Image_Set', first = '9', last = '8' ), expected = [ '9 to 8' ] )
fails( 'a file that is not a video', dataset( 'video_x', 'Video', 'video_broken.mp4', '5' ), expected = [ 'the video cannot be read' ] )
fails( 'a missing video', dataset( 'video_x', 'Video', 'nowhere.mp4', '5' ), expected = [ 'the video cannot be read' ] )
fails( 'a damaged image', dataset( 'set_damaged', 'Image_Set' ), expected = [ 'image 2 cannot be read' ] )
fails( 'every dataset with a problem is named, and nothing is left, good sheets included', dataset( 'set_damaged', 'Image_Set' ), dataset( 'single_c', 'Image', 'single.png' ), dataset( 'video_a', 'Video', 'video_counted.mp4', '7' ),
       expected = [ 'set_damaged', 'video_a' ] )
fails( 'a manifest without rows', expected = [ 'has no rows' ] )
check( 'the originals are unchanged', before == { name: hashlib.sha256( open( os.path.join( imported, name ), 'rb' ).read() ).hexdigest() for name in os.listdir( imported ) } )

print( '' )
print( 'Checks passed: ' + str( counts[ 'passed' ] ) + ', failed: ' + str( counts[ 'failed' ] ) + '.' )
sys.exit( 1 if counts[ 'failed' ] else 0 )
