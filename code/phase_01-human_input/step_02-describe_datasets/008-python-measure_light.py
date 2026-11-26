#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: measure the light of every image and frame of the selected datasets, and make sheets of images at ten steps of brightness, as they are and brightened, so that the human can choose the darkest usable brightness
# Human: Eric Edsinger

"""
CABBAGE phase 1, step 2, script 008: measure the light

For non-programmers: in a dark image nobody can see the individuals: not a person, and probably no model. Rather than guess there,
CABBAGE leaves such images out, and records them as too dark; the human decides where "too dark" begins (Eric, 2026-11-26). This
script gives them what they need for it:

1. The brightness of every image (for a video, every frame) of every selected dataset: the average gray value, 0 (black) to 255
   (white), and the contrast, the standard deviation of the gray values. Gray is the usual weighting of red, green and blue
   (ITU-R 601). It is measured on a small copy of each image (128 x 128 pixels for a video frame, about 256 for an image), which
   gives the same average as the full image to within about a gray value.
2. Sheets of images at ten steps of brightness, from the darkest to the brightest: one for all datasets together
   (0-overview_by_light.jpg: one row per step, one image of each dataset that has one near that brightness) and one per dataset.
   Each image is shown as it is and, beside it, brightened for the eye (multiplied up to an average of about 110, at most 8 times).
   The brightening is for viewing only; nothing in CABBAGE uses it.

The human then writes the darkest brightness at which they can see the individuals into the manifest's darkest_usable_brightness.

Usage (normally called by the Snakefile):
    python3 008-python-measure_light.py --input_project_root <project> --input_manifest output/6-output/6-<template>.tsv --input_cores 8 \
        --output_brightness output/8-output/8-brightness_of_every_image.tsv --output_summary output/8-output/8-light_summary.tsv --output_sheets output/8-output/8-light_sheets
"""

import argparse
import concurrent.futures
import importlib.util
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont, ImageStat

HERE = os.path.dirname( os.path.abspath( __file__ ) )
specification = importlib.util.spec_from_file_location( 'contact_sheets', os.path.join( HERE, '007-python-make_contact_sheets.py' ) )
sheets = importlib.util.module_from_spec( specification )
specification.loader.exec_module( sheets )

STEPS = 10                       # ten steps between the darkest and the brightest: eleven levels
FRAME_SIZE = 128                 # pixels of the small copy of a video frame that is measured
IMAGE_SIZE = 256                 # about this, for an image (JPEG reads it at this size directly)
VIEW_TARGET, VIEW_MOST = 110.0, 8.0
THUMBNAIL, OVERVIEW_THUMBNAIL = 300, 200
GAP, LABEL_HEIGHT, TEXT_SIZE = 8, 22, 16
MORE_THAN_8_BITS = ( 'I', 'I;16', 'I;16B', 'I;16L', 'I;16N', 'F' )


class DatasetProblem( Exception ):
    """Something wrong with one dataset, in the human's terms."""


def measure( image ):
    statistics = ImageStat.Stat( image.convert( 'L' ) )
    return statistics.mean[ 0 ], statistics.stddev[ 0 ]


def measure_video( path, threads ):
    """[ ( brightness, contrast ) ] of every frame, in order."""
    process = subprocess.Popen( [ 'ffmpeg', '-v', 'error', '-threads', str( threads ), '-i', path, '-map', '0:v:0', '-vf', 'scale=%d:%d:flags=area,format=gray' % ( FRAME_SIZE, FRAME_SIZE ),
                                  '-fps_mode', 'passthrough', '-f', 'rawvideo', '-' ], stdout = subprocess.PIPE, stderr = subprocess.PIPE )
    values, size = [], FRAME_SIZE * FRAME_SIZE
    while True:
        data = process.stdout.read( size )
        if len( data ) < size:
            break
        values.append( measure( Image.frombytes( 'L', ( FRAME_SIZE, FRAME_SIZE ), data ) ) )
    error = process.stderr.read().decode( errors = 'replace' ).strip()
    if process.wait() != 0 or not values:
        raise DatasetProblem( 'the video cannot be read: ' + ( error.splitlines() or [ 'no frames' ] )[ -1 ] )
    return values


def measure_image( path ):
    with Image.open( path ) as image:
        if image.mode in MORE_THAN_8_BITS:
            return None
        image.draft( 'L', ( IMAGE_SIZE, IMAGE_SIZE ) )
        small = image.convert( 'L' )
        small.thumbnail( ( IMAGE_SIZE, IMAGE_SIZE ), Image.Resampling.BOX )
        return measure( small )


def brightened( image ):
    level = ImageStat.Stat( image.convert( 'L' ) ).mean[ 0 ]
    gain = min( VIEW_MOST, VIEW_TARGET / max( level, 1.0 ) )
    return image.point( lambda value: min( 255, int( value * gain ) ) ) if gain > 1.05 else image, gain


def levels( darkest, brightest ):
    return [ darkest + step * ( brightest - darkest ) / STEPS for step in range( STEPS + 1 ) ]


def nearest( values, level, half_step ):
    """The image number whose brightness is nearest the level, if within half a step; else None."""
    best = min( ( abs( value[ 0 ] - level ), number ) for number, value in values.items() if value is not None )
    return best[ 1 ] if best[ 0 ] <= half_step + 1e-9 else None


def pictures_of( row, sets, project_root, numbers, threads ):
    """Small pictures, as a viewer shows them, of the image numbers."""
    if row[ 'Kind' ] == 'Video':
        return sheets.read_frames( os.path.join( project_root, 'human', 'input', row[ 'Imported_Path' ] ), numbers, threads )
    paths = sets[ row[ 'Identifier' ] ] if row[ 'Kind' ] == 'Image_Set' else [ os.path.join( project_root, 'human', 'input', row[ 'Imported_Path' ] ) ]
    return sheets.read_images( paths, numbers )


def save_rows( path, title, rows, size ):
    """rows: [ ( row label, [ ( label, picture ) ] ) ]; each picture shown as it is and brightened."""
    font = ImageFont.load_default( TEXT_SIZE )
    per_row = max( [ len( cells ) for _, cells in rows ] + [ 1 ] )
    cell = 2 * size + GAP
    canvas = Image.new( 'RGB', ( GAP + 220 + per_row * ( cell + GAP ), GAP + LABEL_HEIGHT * 2 + len( rows ) * ( size + 2 * LABEL_HEIGHT + GAP ) ), 'white' )
    draw = ImageDraw.Draw( canvas )
    draw.text( ( GAP, GAP ), title, fill = 'black', font = font )
    y = GAP + 2 * LABEL_HEIGHT
    for label, cells in rows:
        draw.text( ( GAP, y + LABEL_HEIGHT ), label, fill = 'darkblue', font = font )
        for position, ( text, picture ) in enumerate( cells ):
            x = GAP + 220 + position * ( cell + GAP )
            small = picture.copy()
            small.thumbnail( ( size, size ) )
            light, gain = brightened( small )
            draw.text( ( x, y ), sheets.shorten( text + ( '; right: x%.1f' % gain if gain > 1.05 else '' ), cell, font ), fill = 'black', font = font )
            canvas.paste( small, ( x, y + LABEL_HEIGHT ) )
            canvas.paste( light, ( x + size + GAP, y + LABEL_HEIGHT ) )
        y += size + 2 * LABEL_HEIGHT + GAP
    canvas.save( path, quality = 88 )


def main():
    parser = argparse.ArgumentParser( description = 'Measure the light of every image, and make sheets by brightness' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_manifest', required = True )
    parser.add_argument( '--input_cores', type = int, default = 4 )
    parser.add_argument( '--output_brightness', required = True )
    parser.add_argument( '--output_summary', required = True )
    parser.add_argument( '--output_sheets', required = True )
    arguments = parser.parse_args()
    project_root = os.path.abspath( arguments.input_project_root )
    rows = sheets.read_table( arguments.input_manifest )
    sets = sheets.image_set_files( project_root, [ row[ 'Identifier' ] for row in rows if row[ 'Kind' ] == 'Image_Set' ] )
    at_once = max( 1, min( len( rows ), arguments.input_cores // 2 ) )
    threads = max( 1, arguments.input_cores // at_once )

    def measure_dataset( row ):
        if row[ 'Kind' ] == 'Video':
            return { number: value for number, value in enumerate( measure_video( os.path.join( project_root, 'human', 'input', row[ 'Imported_Path' ] ), threads ), start = 1 ) }
        paths = sets[ row[ 'Identifier' ] ] if row[ 'Kind' ] == 'Image_Set' else [ os.path.join( project_root, 'human', 'input', row[ 'Imported_Path' ] ) ]
        try:
            return { number: measure_image( path ) for number, path in enumerate( paths, start = 1 ) }
        except ( OSError, ValueError, SyntaxError ) as error:
            raise DatasetProblem( 'an image cannot be read: ' + str( error ) )

    measured, problems = {}, []
    with concurrent.futures.ThreadPoolExecutor( max_workers = at_once ) as pool:
        waiting = { pool.submit( measure_dataset, row ): row for row in rows }
        for future in concurrent.futures.as_completed( waiting ):
            row = waiting[ future ]
            try:
                measured[ row[ 'Identifier' ] ] = future.result()
            except DatasetProblem as problem:
                problems.append( row[ 'Added_File_Name' ] + ' (' + row[ 'Identifier' ] + '): ' + str( problem ) )
    if problems:
        for problem in sorted( problems ):
            print( 'CRITICAL ERROR: ' + problem, file = sys.stderr )
        sys.exit( 1 )

    for path in ( arguments.output_brightness, arguments.output_summary ):
        os.makedirs( os.path.dirname( os.path.abspath( path ) ), exist_ok = True )
    with open( arguments.output_brightness, 'w' ) as output_file:
        output_file.write( 'dataset_identifier\timage_number (of the dataset; for a video, its frame number)\timage_brightness (average gray value, 0 black to 255 white)\timage_contrast (standard deviation of the gray values)\n' )
        for row in rows:
            for number, value in sorted( measured[ row[ 'Identifier' ] ].items() ):
                output_file.write( '\t'.join( [ row[ 'Identifier' ], str( number ) ] + ( [ '%.2f' % value[ 0 ], '%.2f' % value[ 1 ] ] if value else [ 'status_not_measured_more_than_8_bits' ] * 2 ) ) + '\n' )
    every = [ value[ 0 ] for values in measured.values() for value in values.values() if value ]
    if not every:
        print( 'CRITICAL ERROR: no image could be measured (all have more than 8 bits a value).', file = sys.stderr )
        sys.exit( 1 )
    darkest, brightest = min( every ), max( every )
    overall = levels( darkest, brightest )
    with open( arguments.output_summary, 'w' ) as output_file:
        output_file.write( '\t'.join( [ 'dataset_identifier', 'added_file_name (the name the human knows)', 'number_of_images', 'brightness_darkest', 'brightness_median', 'brightness_brightest' ] +
                                      [ 'images_at_or_below_%.1f (%d%% of the way from the darkest image of all datasets to the brightest)' % ( level, 10 * step ) for step, level in enumerate( overall[ 1 : -1 ], start = 1 ) ] ) + '\n' )
        for row in rows:
            values = sorted( value[ 0 ] for value in measured[ row[ 'Identifier' ] ].values() if value )
            if not values:
                output_file.write( '\t'.join( [ row[ 'Identifier' ], row[ 'Added_File_Name' ], str( len( measured[ row[ 'Identifier' ] ] ) ) ] + [ 'status_not_measured_more_than_8_bits' ] * ( 3 + STEPS - 1 ) ) + '\n' )
                continue
            output_file.write( '\t'.join( [ row[ 'Identifier' ], row[ 'Added_File_Name' ], str( len( measured[ row[ 'Identifier' ] ] ) ), '%.1f' % values[ 0 ], '%.1f' % values[ len( values ) // 2 ], '%.1f' % values[ -1 ] ] +
                                          [ str( sum( 1 for value in values if value <= level ) ) for level in overall[ 1 : -1 ] ] ) + '\n' )

    # The sheets: which images to show, then read them once per dataset
    half = ( brightest - darkest ) / STEPS / 2
    wanted = { row[ 'Identifier' ]: set() for row in rows }
    overview_choice, own_choice = {}, {}
    for row in rows:
        values = { number: value for number, value in measured[ row[ 'Identifier' ] ].items() if value }
        if not values:
            continue
        for step, level in enumerate( overall ):
            number = nearest( values, level, half )
            if number:
                overview_choice[ ( row[ 'Identifier' ], step ) ] = number
                wanted[ row[ 'Identifier' ] ].add( number )
        own = [ value[ 0 ] for value in values.values() ]
        own_levels = levels( min( own ), max( own ) )
        for step, level in enumerate( own_levels ):
            number = nearest( values, level, ( max( own ) - min( own ) ) / STEPS / 2 + 0.5 )
            if number:
                own_choice[ ( row[ 'Identifier' ], step ) ] = ( number, level )
                wanted[ row[ 'Identifier' ] ].add( number )
    if os.path.isdir( arguments.output_sheets ):
        shutil.rmtree( arguments.output_sheets )   # this script's own output of an earlier attempt
    os.makedirs( arguments.output_sheets )

    def read( row ):
        return row[ 'Identifier' ], pictures_of( row, sets, project_root, sorted( wanted[ row[ 'Identifier' ] ] ), threads ) if wanted[ row[ 'Identifier' ] ] else {}
    with concurrent.futures.ThreadPoolExecutor( max_workers = at_once ) as pool:
        pictures = dict( pool.map( read, rows ) )
    by_name = { row[ 'Identifier' ]: row for row in rows }
    overview_rows = []
    for step, level in enumerate( overall ):
        cells = [ ( '%s: image %d, %.0f' % ( by_name[ identifier ][ 'Added_File_Name' ][ : 18 ], number, measured[ identifier ][ number ][ 0 ] ), pictures[ identifier ][ number ] )
                  for ( identifier, at ), number in sorted( overview_choice.items(), key = lambda item: [ row[ 'Identifier' ] for row in rows ].index( item[ 0 ][ 0 ] ) ) if at == step ]
        overview_rows.append( ( '%d%%: brightness %.0f' % ( 10 * step, level ), cells ) )
    save_rows( os.path.join( arguments.output_sheets, '0-overview_by_light.jpg' ), 'All datasets, from the darkest image of all (%.0f) to the brightest (%.0f), in ten steps. Left: as it is. Right: brightened for the eye only.' % ( darkest, brightest ),
               overview_rows, OVERVIEW_THUMBNAIL )
    for row in rows:
        cells = [ ( '%d%%: image %d, brightness %.0f' % ( 10 * step, number, measured[ row[ 'Identifier' ] ][ number ][ 0 ] ), pictures[ row[ 'Identifier' ] ][ number ] )
                  for step in range( STEPS + 1 ) for number, _ in [ own_choice.get( ( row[ 'Identifier' ], step ), ( None, None ) ) ] if number ]
        if cells:
            save_rows( os.path.join( arguments.output_sheets, sheets.sheet_name( row ) ), row[ 'Added_File_Name' ] + ' (' + row[ 'Identifier' ] + '): from its darkest image to its brightest, in ten steps. Left: as it is. Right: brightened for the eye only.',
                       [ ( '', cells[ k : k + 4 ] ) for k in range( 0, len( cells ), 4 ) ], THUMBNAIL )
    print( 'Measured %d images of %d datasets; brightness from %.1f to %.1f; sheets in %s' % ( len( every ), len( rows ), darkest, brightest, arguments.output_sheets ) )


if __name__ == '__main__':
    main()
