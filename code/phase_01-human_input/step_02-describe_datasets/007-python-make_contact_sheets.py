#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: make one contact sheet per dataset of the checked manifest, and one overview of all datasets, as the human's last look before the datasets are prepared
# Human: Eric Edsinger

"""
CABBAGE phase 1, steps 2 and 3: make contact sheets (the same script in both; the tests compare them)

For non-programmers: a contact sheet is one picture of small, numbered images from one dataset. In step 2 it shows the
selected datasets as they are (the manifest template's rotations and usable range are still empty), to have beside you while
you describe them. In step 3 it shows what CABBAGE would process, as your manifest describes it: a last verification of what
you already know (Eric, 2026-11-24). It is not a tool for finding where a recording should begin or end, and nothing is
judged or analyzed. Your files are only read.

Each sheet shows the usable part of the dataset (First_Image_To_Use to Last_Image_To_Use; all of it if they are empty):

- Start: its first 16 images.
- Whole: 24 images, evenly spread from the first to the last.
- End: its last 16 images.

A dataset of 56 images or fewer is shown whole. Each image is shown as a viewer shows it (after the turn stored in the
file), then turned clockwise by Rotation_In_Degrees_Clockwise (not at all if it is empty), then mirrored left to right if Mirror is
Horizontal.
Number N is image N of the set, or frame N of the video, counting from 1.

An image of more than 8 bits a value, such as a microscope's, is scaled for the sheet from its own darkest to its own brightest
value, and the sheet says so (Eric, 2026-11-24): brightness can then not be compared between the images of a sheet.

The overview has one image per dataset, side by side: the second of its evenly spread images.

A run uses these numbers. Nothing later reads the sheets, so the AI can make others on the fly when asked, with the options
below, into human/research_notebook/input_preparation/ (AI_BEHAVIOR.md, "Quick fixes"): --input_images_at_each_end,
--input_images_evenly_spread and --input_overview_image (second, first, middle or last).

The number of images is counted again here: for a video from the file itself, for a set from the map. The script stops,
naming every dataset with a problem, if a video's number of frames differs from the manifest's, if the usable part goes
past the end, or if an image it needs cannot be read. Then nothing is left in the output folder.

Usage (normally called by the Snakefile):
    python3 NNN-python-make_contact_sheets.py --input_project_root ../../../.. --input_manifest <manifest.tsv> --input_cores 8 \
        --output_folder output/N-output/N-contact_sheets --output_overview output/N-output/N-overview.jpg \
        --output_table output/N-output/N-contact_sheets.tsv
"""

import argparse
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont, ImageOps
import pillow_heif

pillow_heif.register_heif_opener()
MAP_RELATIVE_PATH = os.path.join( 'human', 'input', 'imported', 'human_input_identifiers.tsv' )
PREFIXES = ( 'Human Input Required: ', 'Human Input Optional: ' )
IMAGES_AT_EACH_END = 16          # these two and the overview's image are options, for sheets made on the fly (AI_BEHAVIOR.md, "Quick fixes")
IMAGES_EVENLY_SPREAD = 24
OVERVIEW_CHOICES = ( 'second', 'first', 'middle', 'last' )
IMAGES_PER_ROW = 8
SIZE_IN_PIXELS = 320             # longest side of an image on a sheet
OVERVIEW_SIZE_IN_PIXELS = 480    # and on the overview
OVERVIEW_IMAGES_PER_ROW = 5
GAP, LABEL_HEIGHT, TEXT_SIZE = 8, 24, 18
TURNS = { '90': Image.Transpose.ROTATE_270, '180': Image.Transpose.ROTATE_180, '270': Image.Transpose.ROTATE_90 }   # Pillow turns counterclockwise; these are clockwise


class DatasetProblem( Exception ):
    """Something wrong with one dataset, in the human's terms."""


def column_name( header ):
    for prefix in PREFIXES:
        if header.startswith( prefix ):
            header = header[ len( prefix ) : ]
    return header.split( ' (' )[ 0 ]


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ column_name( header ) for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def image_set_files( project_root, identifiers ):
    """Return { set identifier: [ path of image 1, 2, ... ] } from the map."""
    sets = { identifier: {} for identifier in identifiers }
    for row in read_table( os.path.join( project_root, MAP_RELATIVE_PATH ) ):
        identifier = row[ 'Image_Set_Sequential' ].split( ' ' )[ 0 ]
        if identifier in sets and row[ 'Status' ] == 'Imported':
            sets[ identifier ][ int( row[ 'Identifier' ].rsplit( '_image_', 1 )[ 1 ] ) ] = os.path.join( project_root, 'human', 'input', row[ 'Imported_Path' ] )
    return { identifier: [ images[ number ] for number in sorted( images ) ] for identifier, images in sets.items() }


def number_of_frames( path ):
    """The video's number of frames, counted in the file (its packets, without decoding)."""
    result = subprocess.run( [ 'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', path ],
                             capture_output = True, text = True )
    match = re.match( '[0-9]+', result.stdout.strip() )
    if result.returncode != 0 or not match:
        raise DatasetProblem( 'the video cannot be read: ' + ( result.stderr.strip().splitlines() or [ 'no frames found' ] )[ -1 ] )
    return int( match.group( 0 ) )


def evenly_spread( first, last, count ):
    number = last - first + 1
    if number <= count:
        return list( range( first, last + 1 ) )
    return [ first + round( position * ( number - 1 ) / ( count - 1 ) ) for position in range( count ) ]


def choose_parts( first, last, at_each_end = IMAGES_AT_EACH_END, spread = IMAGES_EVENLY_SPREAD ):
    """The parts of a sheet: [ ( title, [ image numbers ] ) ]."""
    number = last - first + 1
    if number <= 2 * at_each_end + spread:
        return [ ( 'All images', list( range( first, last + 1 ) ) ) ]
    parts = [ ( 'Start: the first ' + str( at_each_end ) + ' images', list( range( first, first + at_each_end ) ) ),
              ( 'Whole: ' + str( spread ) + ' images, evenly spread', evenly_spread( first, last, spread ) ),
              ( 'End: the last ' + str( at_each_end ) + ' images', list( range( last - at_each_end + 1, last + 1 ) ) ) ]
    return [ part for part in parts if part[ 1 ] ]


def overview_number( first, last, choice = 'second', spread = IMAGES_EVENLY_SPREAD ):
    if choice == 'second':
        numbers = evenly_spread( first, last, spread )
        return numbers[ min( 1, len( numbers ) - 1 ) ]
    return { 'first': first, 'middle': ( first + last ) // 2, 'last': last }[ choice ]


MORE_THAN_8_BITS = ( 'I;16', 'I;16B', 'I;16L', 'I;16N', 'I', 'F' )   # Pillow's names for images of one value a pixel, of more than 8 bits


def scaled_for_display( image ):
    """An image of more than 8 bits a value, from its own darkest to its own brightest, in 8 bits."""
    image = image.convert( 'I' ).convert( 'F' ) if image.mode != 'F' else image
    darkest, brightest = image.getextrema()
    scale = 255.0 / ( brightest - darkest ) if brightest > darkest else 0.0
    return image.point( lambda value: value * scale - darkest * scale ).convert( 'L' )


def read_images( paths, numbers ):
    """Return { number: small image, as a viewer shows it }, from image files."""
    images = {}
    for number in numbers:
        try:
            with Image.open( paths[ number - 1 ] ) as image:
                image.draft( 'RGB', ( 2 * OVERVIEW_SIZE_IN_PIXELS, 2 * OVERVIEW_SIZE_IN_PIXELS ) )
                small = ImageOps.exif_transpose( image )
                scaled = small.mode in MORE_THAN_8_BITS
                small = ( scaled_for_display( small ) if scaled else small ).convert( 'RGB' )
        except ( OSError, ValueError, SyntaxError ) as error:
            raise DatasetProblem( 'image ' + str( number ) + ' cannot be read: ' + str( error ) )
        small.thumbnail( ( OVERVIEW_SIZE_IN_PIXELS, OVERVIEW_SIZE_IN_PIXELS ) )
        small.info[ 'scaled_for_display' ] = scaled
        images[ number ] = small
    return images


def read_frames( path, numbers, threads ):
    """Return { number: small image, as a player shows it }, from a video; ffmpeg applies the turn stored in the file."""
    numbers = sorted( set( numbers ) )
    with tempfile.TemporaryDirectory( prefix = 'cabbage_contact_sheets-' ) as folder:
        chosen = '+'.join( 'eq(n\\,' + str( number - 1 ) + ')' for number in numbers )
        size = str( OVERVIEW_SIZE_IN_PIXELS )
        filters = "select='" + chosen + "',scale=w=" + size + ':h=' + size + ':force_original_aspect_ratio=decrease'
        result = subprocess.run( [ 'ffmpeg', '-v', 'error', '-threads', str( threads ), '-i', path, '-map', '0:v:0', '-vf', filters, '-fps_mode', 'passthrough',
                                   '-frames:v', str( len( numbers ) ), '-compression_level', '1', os.path.join( folder, '%06d.png' ) ], capture_output = True, text = True )
        files = sorted( os.listdir( folder ) )
        if result.returncode != 0 or len( files ) != len( numbers ):
            raise DatasetProblem( str( len( files ) ) + ' of the ' + str( len( numbers ) ) + ' frames needed could be read' +
                                  ( ': ' + result.stderr.strip().splitlines()[ -1 ] if result.stderr.strip() else '' ) )
        images = {}
        for number, name in zip( numbers, files ):
            with Image.open( os.path.join( folder, name ) ) as image:
                images[ number ] = image.convert( 'RGB' )
        return images


def turn( image, row ):
    if row[ 'Rotation_In_Degrees_Clockwise' ] in TURNS:
        image = image.transpose( TURNS[ row[ 'Rotation_In_Degrees_Clockwise' ] ] )
    if row[ 'Mirror' ] == 'Horizontal':
        image = image.transpose( Image.Transpose.FLIP_LEFT_RIGHT )
    return image


def smaller( image, size ):
    image = image.copy()
    image.thumbnail( ( size, size ) )
    return image


def shorten( text, width, font ):
    """The text, its end replaced by ... if it is wider than width pixels."""
    if font.getlength( text ) <= width:
        return text
    while text and font.getlength( text + '...' ) > width:
        text = text[ : -1 ]
    return text + '...'


def draw_grid( canvas, draw, font, labeled_images, top, cell_width, cell_height, per_row, label_lines = 1 ):
    """Draw [ ( label lines, image ) ] in rows, each image in the middle of its cell. Return the y below them."""
    for position, ( labels, image ) in enumerate( labeled_images ):
        x = GAP + ( position % per_row ) * ( cell_width + GAP )
        y = top + ( position // per_row ) * ( cell_height + label_lines * LABEL_HEIGHT + GAP )
        for line, label in enumerate( labels ):
            draw.text( ( x, y + line * LABEL_HEIGHT ), shorten( label, cell_width, font ), fill = 'black', font = font )
        canvas.paste( image, ( x + ( cell_width - image.width ) // 2, y + label_lines * LABEL_HEIGHT + ( cell_height - image.height ) // 2 ) )
    rows = ( len( labeled_images ) + per_row - 1 ) // per_row
    return top + rows * ( cell_height + label_lines * LABEL_HEIGHT + GAP )


def how_shown( row ):
    return ( 'turned ' + row[ 'Rotation_In_Degrees_Clockwise' ] + ' degrees clockwise' if row[ 'Rotation_In_Degrees_Clockwise' ] else 'as a viewer shows it' ) + ( ', mirrored' if row[ 'Mirror' ] == 'Horizontal' else '' )


def save_sheet( path, row, first, last, number, parts, images, scaled = False ):
    font = ImageFont.load_default( TEXT_SIZE )
    cell_width = max( image.width for image in images.values() )
    cell_height = max( image.height for image in images.values() )
    width = GAP + IMAGES_PER_ROW * ( cell_width + GAP )
    header = [ row[ 'Added_File_Name' ], row[ 'Identifier' ] + ': images ' + str( first ) + ' to ' + str( last ) + ' of ' + str( number ) + ' are used; shown ' + how_shown( row ) +
               ( '; conditions: ' + row[ 'Conditions' ] if row[ 'Conditions' ] else '' ) + ( '; brightness scaled, image by image' if scaled else '' ) ]
    height = GAP + len( header ) * LABEL_HEIGHT
    for _, numbers in parts:
        height += GAP + LABEL_HEIGHT + ( ( len( numbers ) + IMAGES_PER_ROW - 1 ) // IMAGES_PER_ROW ) * ( cell_height + LABEL_HEIGHT + GAP )
    canvas = Image.new( 'RGB', ( width, height + GAP ), 'white' )
    draw = ImageDraw.Draw( canvas )
    y = GAP
    for line in header:
        draw.text( ( GAP, y ), shorten( line, width - 2 * GAP, font ), fill = 'black', font = font )
        y += LABEL_HEIGHT
    for title, numbers in parts:
        draw.text( ( GAP, y + GAP ), title, fill = 'darkblue', font = font )
        y = draw_grid( canvas, draw, font, [ ( [ str( image_number ) ], images[ image_number ] ) for image_number in numbers ], y + GAP + LABEL_HEIGHT, cell_width, cell_height, IMAGES_PER_ROW )
    canvas.save( path, quality = 88 )


def save_overview( path, shown ):
    font = ImageFont.load_default( TEXT_SIZE )
    cell_width = max( image.width for _, image in shown )
    cell_height = max( image.height for _, image in shown )
    rows = ( len( shown ) + OVERVIEW_IMAGES_PER_ROW - 1 ) // OVERVIEW_IMAGES_PER_ROW
    canvas = Image.new( 'RGB', ( GAP + min( len( shown ), OVERVIEW_IMAGES_PER_ROW ) * ( cell_width + GAP ), GAP + rows * ( cell_height + 2 * LABEL_HEIGHT + GAP ) ), 'white' )
    draw_grid( canvas, ImageDraw.Draw( canvas ), font, shown, GAP, cell_width, cell_height, OVERVIEW_IMAGES_PER_ROW, label_lines = 2 )
    canvas.save( path, quality = 88 )


def sheet_name( row ):
    """<the name the human knows, safe for a file name>-<identifier>.jpg, in a folder named by the script's number"""
    return re.sub( '_+', '_', re.sub( r'[^A-Za-z0-9._-]', '_', row[ 'Added_File_Name' ] ) )[ : 100 ].strip( '_' ) + '-' + row[ 'Identifier' ] + '.jpg'


def make_sheet( row, sets, project_root, folder, threads, at_each_end, spread, overview_choice ):
    """Make one dataset's sheet. Return ( sheet name, number, first, last, overview number, overview image )."""
    path = os.path.join( project_root, 'human', 'input', row[ 'Imported_Path' ] )
    if row[ 'Kind' ] == 'Video':
        number = number_of_frames( path )
        if row[ 'Number_Of_Video_Frames' ] != str( number ):
            raise DatasetProblem( 'the video has ' + str( number ) + ' frames, but the manifest\'s Number_Of_Video_Frames is "' + row[ 'Number_Of_Video_Frames' ] + '"' )
    else:
        paths = sets[ row[ 'Identifier' ] ] if row[ 'Kind' ] == 'Image_Set' else [ path ]
        number = len( paths )
    first = int( row[ 'First_Image_To_Use' ] or 1 )
    last = int( row[ 'Last_Image_To_Use' ] or number )
    if not 1 <= first <= last <= number:
        raise DatasetProblem( 'the usable part, ' + str( first ) + ' to ' + str( last ) + ', does not fit its ' + str( number ) + ' images' )
    parts = choose_parts( first, last, at_each_end, spread )
    for_overview = overview_number( first, last, overview_choice, spread )
    numbers = sorted( { image_number for _, part in parts for image_number in part } | { for_overview } )
    images = read_frames( path, numbers, threads ) if row[ 'Kind' ] == 'Video' else read_images( paths, numbers )
    scaled = any( image.info.get( 'scaled_for_display' ) for image in images.values() )
    images = { image_number: turn( image, row ) for image_number, image in images.items() }
    name = sheet_name( row )
    save_sheet( os.path.join( folder, name ), row, first, last, number, parts, { image_number: smaller( image, SIZE_IN_PIXELS ) for image_number, image in images.items() }, scaled )
    return name, number, first, last, for_overview, images[ for_overview ]


def main():
    parser = argparse.ArgumentParser( description = 'Make one contact sheet per dataset, and an overview' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_manifest', required = True, help = 'step 2: the manifest template; step 3: the checked manifest (the rows with Include Yes)' )
    parser.add_argument( '--input_cores', type = int, default = 4 )
    parser.add_argument( '--input_images_at_each_end', type = int, default = IMAGES_AT_EACH_END, help = 'images shown one by one at the start and at the end; 0 for none' )
    parser.add_argument( '--input_images_evenly_spread', type = int, default = IMAGES_EVENLY_SPREAD, help = 'images shown evenly spread; 2 or more' )
    parser.add_argument( '--input_overview_image', choices = OVERVIEW_CHOICES, default = 'second', help = 'the image each dataset has on the overview: the second evenly spread one, or the first, middle or last of its usable part' )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_overview', required = True )
    parser.add_argument( '--output_table', required = True )
    arguments = parser.parse_args()

    if arguments.input_images_at_each_end < 0 or arguments.input_images_evenly_spread < 2:
        parser.error( 'images at each end must be 0 or more, and images evenly spread 2 or more' )
    rows = read_table( arguments.input_manifest )
    if not rows:
        print( 'CRITICAL ERROR: the manifest has no rows: ' + arguments.input_manifest, file = sys.stderr )
        sys.exit( 1 )
    sets = image_set_files( arguments.input_project_root, [ row[ 'Identifier' ] for row in rows if row[ 'Kind' ] == 'Image_Set' ] )
    for output in ( arguments.output_folder, arguments.output_overview, arguments.output_table ):
        os.makedirs( os.path.dirname( os.path.abspath( output ) ), exist_ok = True )
    if os.path.isdir( arguments.output_folder ):
        shutil.rmtree( arguments.output_folder )   # this script's own output of an earlier attempt
    os.makedirs( arguments.output_folder )

    at_once = max( 1, min( len( rows ), arguments.input_cores // 4 ) )
    threads = max( 1, arguments.input_cores // at_once )
    made, problems = {}, []
    with concurrent.futures.ThreadPoolExecutor( max_workers = at_once ) as pool:
        waiting = { pool.submit( make_sheet, row, sets, arguments.input_project_root, arguments.output_folder, threads, arguments.input_images_at_each_end,
                                 arguments.input_images_evenly_spread, arguments.input_overview_image ): position for position, row in enumerate( rows ) }
        for future in concurrent.futures.as_completed( waiting ):
            position = waiting[ future ]
            try:
                made[ position ] = future.result()
            except DatasetProblem as problem:
                problems.append( ( position, str( problem ) ) )
    if problems:
        shutil.rmtree( arguments.output_folder )
        for position, problem in sorted( problems ):
            print( 'CRITICAL ERROR: ' + rows[ position ][ 'Added_File_Name' ] + ' (' + rows[ position ][ 'Identifier' ] + '): ' + problem, file = sys.stderr )
        sys.exit( 1 )

    save_overview( arguments.output_overview, [ ( [ row[ 'Added_File_Name' ], 'image ' + str( made[ position ][ 4 ] ) + ', ' + how_shown( row ) ], made[ position ][ 5 ] ) for position, row in enumerate( rows ) ] )
    with open( arguments.output_table, 'w', encoding = 'utf-8' ) as output_file:
        output_file.write( '\t'.join( [
            'Identifier (of the dataset)', 'Added_File_Name (the name the human knows)', 'Contact_Sheet (file name)',
            'Number_Of_Images (in the dataset, counted again: frames for a video)', 'First_Image_Used (from the manifest; 1 if empty there)',
            'Last_Image_Used (from the manifest; the last one if empty there)', 'Rotation_In_Degrees_Clockwise (as shown, from the manifest)',
            'Mirror (as shown, from the manifest)', 'Overview_Image (number of the image on the overview)' ] ) + '\n' )
        for position, row in enumerate( rows ):
            name, number, first, last, for_overview, _ = made[ position ]
            output_file.write( '\t'.join( [ row[ 'Identifier' ], row[ 'Added_File_Name' ], name, str( number ), str( first ), str( last ),
                                            row[ 'Rotation_In_Degrees_Clockwise' ], row[ 'Mirror' ] or 'None', str( for_overview ) ] ) + '\n' )
    print( 'Made ' + str( len( rows ) ) + ' contact sheets and the overview' )


if __name__ == '__main__':
    main()
