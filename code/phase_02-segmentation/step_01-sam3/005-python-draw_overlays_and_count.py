#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 17 | Purpose: on the analysis machine, draw the SAM 3 masks of a sample of images as overlays and sheets, and count the depictions of every image
# Human: Eric Edsinger
# 2026-11-25: overlays and counts are of the whole images; what was found in crops is in the tables.
# 2026-11-24: rewritten for phase 1's prepared datasets: a sample per dataset, a sheet per dataset and prompt, counts of every image, and a copy of the sheets for the human.

"""
CABBAGE phase 2, step 1, script 005: draw overlays, and count

For non-programmers: for a sample of each dataset's images, evenly spread, this draws every mask in its own color with its
number and score, one picture per image and prompt, and one sheet per dataset and prompt. They are for the human to see missed,
merged or false depictions. It also counts the depictions of every image that was segmented, and compares the counts with the
number of individuals the manifest gives. Each image's brightness is beside its counts: an image with fewer than expected may be
too dark to see them in, which is no fault of SAM 3. The sheets and the summary are also put in the human's
input_preparation/cabbage_inputs/phase_02/, in a folder named like this run, never overwriting one there.

Usage (normally called by the Snakefile): see the Snakefile.
"""

import argparse
import colorsys
import concurrent.futures
import io
import os
import re
import shutil
import subprocess
import sys

import yaml
from PIL import Image, ImageDraw, ImageFont, ImageOps

PREPARATION = os.path.join( 'human', 'research_notebook', 'input_preparation', 'cabbage_inputs', 'phase_02' )
SHEET_IMAGES_PER_ROW, SHEET_WIDTH_IN_PIXELS, GAP, LABEL_HEIGHT = 4, 720, 8, 24


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        for line in input_file:
            if line.strip():
                yield dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) )


def color_for( number ):
    return tuple( int( part * 255 ) for part in colorsys.hsv_to_rgb( ( number * 0.6180339887 ) % 1.0, 0.9, 1.0 ) )


def evenly_spread( numbers, count ):
    if len( numbers ) <= count:
        return list( numbers )
    return [ numbers[ round( position * ( len( numbers ) - 1 ) / ( count - 1 ) ) ] for position in range( count ) ] if count > 1 else [ numbers[ 0 ] ]


def run_lengths( text ):
    """The run lengths of a compressed COCO mask."""
    counts, position = [], 0
    while position < len( text ):
        value = shift = 0
        more = True
        while more:
            character = ord( text[ position ] ) - 48
            value |= ( character & 0x1f ) << 5 * shift
            more = bool( character & 0x20 )
            position += 1
            shift += 1
            if not more and character & 0x10:
                value |= -1 << 5 * shift
        if len( counts ) > 2:
            value += counts[ -2 ]
        counts.append( value )
    return counts


def mask_image( text, width, height ):
    """The mask as a black and white picture: its runs go down one column after another."""
    pixels, inside = bytearray(), False
    for length in run_lengths( text ):
        pixels += ( b'\xff' if inside else b'\x00' ) * length
        inside = not inside
    if len( pixels ) != width * height:
        raise ValueError( 'a mask does not have the size of its image' )
    return Image.frombytes( 'L', ( height, width ), bytes( pixels ) ).transpose( Image.Transpose.TRANSPOSE )


def read_pictures( path, kind, numbers ):
    """{ number: picture as shown }"""
    if kind != 'video':
        with Image.open( path ) as image:
            return { numbers[ 0 ]: ImageOps.exif_transpose( image ).convert( 'RGB' ) }
    choice = '+'.join( 'eq(n\\,%d)' % ( number - 1 ) for number in numbers )
    result = subprocess.run( [ 'ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-vf', "select='" + choice + "'", '-fps_mode', 'passthrough', '-frames:v', str( len( numbers ) ),
                               '-f', 'image2pipe', '-c:v', 'bmp', '-' ], capture_output = True )
    pictures, data, position = {}, result.stdout, 0
    for number in numbers:
        size = int.from_bytes( data[ position + 2 : position + 6 ], 'little' )
        if size == 0 or position + size > len( data ):
            raise ValueError( 'frame ' + str( number ) + ' cannot be read from ' + path )
        pictures[ number ] = Image.open( io.BytesIO( data[ position : position + size ] ) ).convert( 'RGB' )
        position += size
    return pictures


def draw( picture, depictions, width, title ):
    size = ( width, round( picture.height * width / picture.width ) )
    drawn, labels = picture.resize( size, Image.Resampling.LANCZOS ), []
    for number, score, text in depictions:
        mask = mask_image( text, picture.width, picture.height ).resize( size, Image.Resampling.NEAREST )
        color = color_for( number )
        drawn = Image.composite( Image.blend( drawn, Image.new( 'RGB', size, color ), 0.45 ), drawn, mask )
        box = mask.getbbox()
        if box:
            labels.append( ( ( box[ 0 ] + box[ 2 ] ) / 2, ( box[ 1 ] + box[ 3 ] ) / 2, str( number ) + ' (%.2f)' % score ) )
    drawing = ImageDraw.Draw( drawn )
    for x, y, text in labels:
        drawing.text( ( x, y ), text, fill = 'white', font = ImageFont.load_default( size = 18 ), anchor = 'mm', stroke_width = 2, stroke_fill = 'black' )
    drawing.rectangle( [ 0, 0, size[ 0 ], LABEL_HEIGHT ], fill = 'black' )
    drawing.text( ( 6, 3 ), title, fill = 'yellow', font = ImageFont.load_default( size = 16 ) )
    return drawn


def main():
    parser = argparse.ArgumentParser( description = 'Draw overlays, and count the depictions' )
    for name in ( 'project_root', 'config', 'datasets', 'images', 'depictions_folder', 'manifest_identifier', 'run_name' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_overlays', required = True )
    parser.add_argument( '--output_sheets', required = True )
    parser.add_argument( '--output_counts', required = True )
    parser.add_argument( '--output_summary', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config, 'r' ) as input_file:
        config = yaml.safe_load( input_file )
    prompts, sample, width = config[ 'segmentation' ][ 'text_prompts' ], config[ 'overlays' ][ 'number_per_dataset' ], config[ 'overlays' ][ 'width_in_pixels' ]
    datasets, files = list( read_table( arguments.input_datasets ) ), {}
    for row in read_table( arguments.input_images ):
        files.setdefault( row[ 'dataset_identifier' ], {} )[ int( row[ 'image_number' ] ) ] = os.path.join( arguments.input_project_root, row[ 'prepared_file' ] )
    for folder in ( arguments.output_overlays, arguments.output_sheets ):
        shutil.rmtree( folder, ignore_errors = True )
        os.makedirs( folder )
    font = ImageFont.load_default( size = 18 )

    def work( row ):
        identifier, kind = row[ 'dataset_identifier' ], row[ 'dataset_kind' ]
        brightness = {}
        base = os.path.join( arguments.input_depictions_folder, '4-' + arguments.input_manifest_identifier + '-' + identifier )
        numbers = list( files[ identifier ] )
        shown = evenly_spread( numbers, sample )
        for image in read_table( base + '-images.tsv' ):
            brightness[ int( image[ 'image_number' ] ) ] = image[ 'image_brightness' ]
        counts = { ( number, prompt ): 0 for number in numbers for prompt in prompts }
        areas = { prompt: [] for prompt in prompts }
        details = { number: {} for number in shown }
        for depiction in read_table( base + '-depictions.tsv' ):
            if depiction[ 'found_in' ] != 'whole_image':   # the same object again, found in a crop
                continue
            number, prompt = int( depiction[ 'image_number' ] ), depiction[ 'text_prompt' ]
            counts[ ( number, prompt ) ] += 1
            areas[ prompt ].append( int( depiction[ 'area_in_pixels' ] ) )
            if number in details:
                details[ number ][ depiction[ 'depiction_number' ] ] = [ prompt, float( depiction[ 'segmentation_confidence_score' ] ), '' ]
        for mask in read_table( base + '-masks.tsv' ):
            if mask[ 'depiction_number' ] in details.get( int( mask[ 'image_number' ] ), {} ):
                details[ int( mask[ 'image_number' ] ) ][ mask[ 'depiction_number' ] ][ 2 ] = mask[ 'mask_run_lengths' ]
        pictures = {}
        if kind == 'video':
            pictures = read_pictures( files[ identifier ][ shown[ 0 ] ], kind, shown )
        sheets = { prompt: [] for prompt in prompts }
        for number in shown:
            picture = pictures.pop( number ) if kind == 'video' else read_pictures( files[ identifier ][ number ], kind, [ number ] )[ number ]
            for place, prompt in enumerate( prompts, start = 1 ):
                depictions = [ ( int( key ), value[ 1 ], value[ 2 ] ) for key, value in details[ number ].items() if value[ 0 ] == prompt ]
                drawn = draw( picture, depictions, width, 'image ' + str( number ) + ': ' + str( len( depictions ) ) + ' found with "' + prompt + '"; brightness ' + '%.0f' % float( brightness[ number ] ) )
                drawn.save( os.path.join( arguments.output_overlays, identifier + '-image_%06d-prompt_%d.jpg' % ( number, place ) ), quality = 90 )
                small = drawn.copy()
                small.thumbnail( ( SHEET_WIDTH_IN_PIXELS, SHEET_WIDTH_IN_PIXELS ) )
                sheets[ prompt ].append( small )
        for place, prompt in enumerate( prompts, start = 1 ):
            cell = ( max( image.width for image in sheets[ prompt ] ), max( image.height for image in sheets[ prompt ] ) )
            rows = ( len( sheets[ prompt ] ) + SHEET_IMAGES_PER_ROW - 1 ) // SHEET_IMAGES_PER_ROW
            across = min( SHEET_IMAGES_PER_ROW, len( sheets[ prompt ] ) )
            sheet = Image.new( 'RGB', ( GAP + across * ( cell[ 0 ] + GAP ), 2 * GAP + 2 * LABEL_HEIGHT + rows * ( cell[ 1 ] + GAP ) ), 'white' )
            drawing = ImageDraw.Draw( sheet )
            drawing.text( ( GAP, GAP ), row[ 'added_file_name' ], fill = 'black', font = font )
            drawing.text( ( GAP, GAP + LABEL_HEIGHT ), identifier + ': ' + str( len( shown ) ) + ' of the ' + str( len( numbers ) ) + ' images segmented, with "' + prompt + '"; individuals expected: ' + ( row[ 'expected_individuals' ] if row[ 'expected_individuals' ].isdigit() else 'not given' ), fill = 'black', font = font )
            for position, image in enumerate( sheets[ prompt ] ):
                sheet.paste( image, ( GAP + ( position % SHEET_IMAGES_PER_ROW ) * ( cell[ 0 ] + GAP ), 2 * GAP + 2 * LABEL_HEIGHT + ( position // SHEET_IMAGES_PER_ROW ) * ( cell[ 1 ] + GAP ) ) )
            name = re.sub( r'[^A-Za-z0-9._-]+', '_', row[ 'added_file_name' ] )[ : 60 ].strip( '_' )
            sheet.save( os.path.join( arguments.output_sheets, name + '-' + identifier + '-prompt_%d.jpg' % place ), quality = 88 )
        return row, numbers, counts, areas, brightness

    with concurrent.futures.ThreadPoolExecutor( max_workers = max( 1, int( config.get( 'cores', 4 ) ) ) ) as pool:
        try:
            results = list( pool.map( work, datasets ) )
        except ( OSError, ValueError, KeyError ) as problem:
            stop( [ 'An overlay could not be made: ' + ( str( problem ) or type( problem ).__name__ ) ] )

    with open( arguments.output_counts, 'w' ) as counts_file, open( arguments.output_summary, 'w' ) as summary_file:
        counts_file.write( '\t'.join( [ 'dataset_identifier', 'image_number', 'text_prompt', 'number_of_depictions', 'expected_individuals (from the manifest)', 'image_brightness (average gray value, 0 to 255)' ] ) + '\n' )
        summary_file.write( '\t'.join( [ 'dataset_identifier', 'added_file_name (the name the human knows)', 'text_prompt', 'number_of_images (segmented)', 'expected_individuals (from the manifest)',
                                         'depictions_per_image (average)', 'images_as_expected_in_percent', 'images_with_fewer_in_percent', 'images_with_more_in_percent', 'images_with_none_in_percent', 'area_in_pixels_median (of all depictions)',
                                         'image_brightness_darkest (average gray value of the darkest image, 0 to 255)', 'image_brightness_median', 'image_brightness_brightest', 'image_brightness_median_of_images_with_fewer (the images in which fewer were found than expected)' ] ) + '\n' )
        for row, numbers, counts, areas, brightness in results:
            expected = row[ 'expected_individuals' ]
            known = expected.isdigit()
            ranked = sorted( float( brightness[ number ] ) for number in numbers )
            for prompt in prompts:
                found = [ counts[ ( number, prompt ) ] for number in numbers ]
                for number, count in zip( numbers, found ):
                    counts_file.write( '\t'.join( [ row[ 'dataset_identifier' ], str( number ), prompt, str( count ), expected, brightness[ number ] ] ) + '\n' )

                def percent( condition ):
                    return '%.1f' % ( 100.0 * sum( 1 for count in found if condition( count ) ) / len( found ) )
                compared = [ percent( lambda count: count == int( expected ) ), percent( lambda count: count < int( expected ) ), percent( lambda count: count > int( expected ) ) ] if known else [ 'status_not_determinable' ] * 3
                darker = sorted( float( brightness[ number ] ) for number, count in zip( numbers, found ) if known and count < int( expected ) )
                ordered = sorted( areas[ prompt ] )
                summary_file.write( '\t'.join( [ row[ 'dataset_identifier' ], row[ 'added_file_name' ], prompt, str( len( found ) ), expected, '%.2f' % ( sum( found ) / len( found ) ) ] + compared +
                                               [ percent( lambda count: count == 0 ), str( ordered[ len( ordered ) // 2 ] ) if ordered else 'status_not_applicable', '%.1f' % ranked[ 0 ], '%.1f' % ranked[ len( ranked ) // 2 ], '%.1f' % ranked[ -1 ],
                                                 '%.1f' % darker[ len( darker ) // 2 ] if darker else 'status_not_applicable' if known else 'status_not_determinable' ] ) + '\n' )
    target = os.path.join( arguments.input_project_root, PREPARATION, arguments.input_run_name + '-overlay_sheets' )
    if os.path.isdir( os.path.dirname( target ) ) and not os.path.exists( target ):
        shutil.copytree( arguments.output_sheets, target )
        shutil.copyfile( arguments.output_summary, os.path.join( target, '0-counts_summary.tsv' ) )
    print( 'Drew the overlays of ' + str( len( datasets ) ) + ' datasets, and counted the depictions of ' + str( sum( len( numbers ) for _, numbers, _, _, _ in results ) ) + ' images' )


if __name__ == '__main__':
    main()
