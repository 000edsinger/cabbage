#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: the final test: compare the outlines the model found in each test image with the human's depictions of it, per class and per image, and draw them over the images
# Human: Eric Edsinger
# The pairing is phase 2 step 3's (script 004), so that the final test and the validation are scored the same way.

"""
CABBAGE phase 2, step 4, script 005: the final test

For non-programmers: the human drew, by hand, every animal and tag in a few images of the test recordings, without seeing any
model's output (Eric, 2026-11-30). For each of these images, each outline the model found is paired with the human's outline of the
same class that it overlaps most, if they overlap by at least overlap_needed (intersection over union, 0 to 1). Paired outlines are
right; a found one left over is a false find; a human one left over is a miss. Per image and class this gives the counts, and from
them precision (of the finds, the share that are right), recall (of the human's outlines, the share found) and the mean overlap of
the pairs. The model's finds are those of the whole run (script 003), at its lowest_confidence.
Each test image is also drawn at 1280 pixels wide: the human's outlines in green, the model's in magenta (dark images brightened, for
the eye only).

Without human test depictions (final_test: human_test_depictions: none), the tables say so and there are no overlays.

Usage (normally called by the Snakefile):
    python3 005-python-evaluate_final_test.py --input_config START_HERE-human_config.yaml --input_project_root ../../../.. --input_images <001's table>
        --input_test_depictions <001's table> --input_results output/2-output/2-<manifest>-results
        --output_per_image <table> --output_summary <table> --output_overlays <folder>
"""

import argparse
import io
import json
import os
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat
import yaml

SCALE = 2                     # outlines are compared at half resolution: fast, and finer than the outlines are drawn


def shape( points, size ):
    picture = Image.new( '1', size, 0 )
    if len( points ) >= 3:
        ImageDraw.Draw( picture ).polygon( [ ( x / SCALE, y / SCALE ) for x, y in points ], fill = 1 )
    return picture


def area( picture ):
    return picture.histogram()[ -1 ] if picture.mode == '1' else 0


def overlap( a, b ):
    both = area( ImageChops.logical_and( a, b ) )
    either = area( ImageChops.logical_or( a, b ) )
    return both / either if either else 0.0


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def picture_of( path, number, is_video ):
    """The image as shown: a frame read by ffmpeg (which turns it as the video's tag says), or an image of a set with its orientation tag applied."""
    if is_video:
        data = subprocess.run( [ 'ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-vf', "select='eq(n\\,%d)'" % ( number - 1 ), '-fps_mode', 'passthrough', '-frames:v', '1',
                                 '-f', 'image2pipe', '-c:v', 'bmp', '-' ], capture_output = True, check = True ).stdout
        return Image.open( io.BytesIO( data ) ).convert( 'RGB' )
    with Image.open( path ) as image:
        return ImageOps.exif_transpose( image ).convert( 'RGB' )


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'config', 'project_root', 'images', 'test_depictions', 'results' ):
        parser.add_argument( '--input_' + name, required = True )
    for name in ( 'per_image', 'summary', 'overlays' ):
        parser.add_argument( '--output_' + name, required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    needed = float( config[ 'final_test' ][ 'overlap_needed' ] )
    head = [ 'dataset_identifier', 'image_number (of the dataset; for a video, its frame number)', 'class',
             'outlines_by_the_human (human depictions)', 'outlines_found (with at least the lowest confidence)', 'right (paired)', 'false_finds', 'misses', 'mean_overlap_of_the_pairs (intersection over union)' ]
    summary_head = [ 'class', 'images', 'outlines_by_the_human', 'outlines_found', 'right', 'precision (right of found)', 'recall (right of the human outlines)', 'mean_overlap_of_the_pairs' ]
    os.makedirs( arguments.output_overlays, exist_ok = True )
    human_rows = read_table( arguments.input_test_depictions )
    if not human_rows:
        for path, line in ( ( arguments.output_per_image, '\t'.join( head ) ), ( arguments.output_summary, '\t'.join( summary_head ) + '\nstatus_no_final_test_in_this_run' + '\tstatus_not_applicable' * 7 ) ):
            with open( path, 'w' ) as output_file:
                output_file.write( line + '\n' )
        print( 'No final test in this run (no human test depictions given).' )
        return
    files = { ( row[ 'dataset_identifier' ], int( row[ 'image_number' ] ) ): row[ 'prepared_file' ] for row in read_table( arguments.input_images ) }
    images = {}
    for row in human_rows:
        images.setdefault( ( row[ 'dataset_identifier' ], int( row[ 'image_number' ] ) ), [] ).append( row )
    found_by_image, classes = {}, None
    for dataset in sorted( { key[ 0 ] for key in images } ):
        with open( os.path.join( arguments.input_results, dataset + '.jsonl' ) ) as input_file:
            for line in input_file:
                content = json.loads( line )
                if 'info' in content:
                    classes = content[ 'info' ][ 'classes' ]
                elif ( dataset, content[ 'image' ] ) in images:
                    found_by_image[ ( dataset, content[ 'image' ] ) ] = content[ 'found' ]
    names = [ classes[ key ] for key in sorted( classes, key = int ) ]
    rows = []
    for ( dataset, number ), human_rows_here in sorted( images.items() ):
        width, height = int( human_rows_here[ 0 ][ 'image_width_in_pixels' ] ), int( human_rows_here[ 0 ][ 'image_height_in_pixels' ] )
        size = ( width // SCALE, height // SCALE )
        human = [ ( row[ 'class' ], [ tuple( float( value ) for value in pair.split( ',' ) ) for pair in row[ 'points_in_pixels' ].split( ';' ) ] ) for row in human_rows_here if row[ 'class' ] != 'none' ]
        found = [ ( classes[ str( one[ 'class' ] ) ], [ tuple( point ) for point in one[ 'points' ] ], one[ 'confidence' ] ) for one in found_by_image.get( ( dataset, number ), [] ) ]
        for label in names:
            mine = [ shape( points, size ) for kind, points in human if kind == label ]
            theirs = sorted( [ ( confidence, shape( points, size ) ) for kind, points, confidence in found if kind == label ], key = lambda one: -one[ 0 ] )
            taken, overlaps = set(), []
            for confidence, outline in theirs:         # the surest finds first, each to the free human outline it overlaps most
                best, best_value = None, needed
                for k, human_outline in enumerate( mine ):
                    if k not in taken:
                        value = overlap( outline, human_outline )
                        if value >= best_value:
                            best, best_value = k, value
                if best is not None:
                    taken.add( best )
                    overlaps.append( best_value )
            right = len( overlaps )
            rows.append( [ dataset, str( number ), label, str( len( mine ) ), str( len( theirs ) ), str( right ), str( len( theirs ) - right ), str( len( mine ) - right ),
                           '%.3f' % ( sum( overlaps ) / right ) if right else 'status_none_paired' ] )
        path = os.path.join( os.path.abspath( arguments.input_project_root ), files[ ( dataset, number ) ] )
        picture = picture_of( path, number, not os.path.isdir( path ) and os.path.splitext( path )[ 1 ].lower() in ( '.mov', '.mp4', '.avi', '.mkv', '.m4v' ) )
        brightness = ImageStat.Stat( picture.convert( 'L' ) ).mean[ 0 ]
        if brightness < 60:          # the overlay only, for the eye; nothing measured is changed
            picture = picture.point( lambda value: min( 255, int( value * min( 8.0, 90.0 / max( brightness, 1.0 ) ) ) ) )
        drawing = ImageDraw.Draw( picture )
        for kind, points in human:
            drawing.line( points + points[ : 1 ], fill = ( 0, 255, 0 ), width = 4 )
        for kind, points, confidence in found:
            if len( points ) >= 2:
                drawing.line( points + points[ : 1 ], fill = ( 255, 0, 255 ), width = 3 )
        picture.resize( ( 1280, round( height * 1280 / width ) ), Image.Resampling.LANCZOS ).save( os.path.join( arguments.output_overlays, '%s_image_%d.png' % ( dataset, number ) ) )
    with open( arguments.output_per_image, 'w' ) as output_file:
        output_file.write( '\t'.join( head ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in rows ) )
    summary = [ '\t'.join( summary_head ) ]
    for label in names:
        group = [ row for row in rows if row[ 2 ] == label ]
        if group:
            human, found, right = ( sum( int( row[ k ] ) for row in group ) for k in ( 3, 4, 5 ) )
            paired = [ ( float( row[ 8 ] ), int( row[ 5 ] ) ) for row in group if row[ 8 ] != 'status_none_paired' ]
            summary.append( '\t'.join( [ label, str( len( group ) ), str( human ), str( found ), str( right ), '%.3f' % ( right / found ) if found else 'status_none_found',
                                         '%.3f' % ( right / human ) if human else 'status_none_labeled', '%.3f' % ( sum( value * count for value, count in paired ) / right ) if right else 'status_none_paired' ] ) )
    with open( arguments.output_summary, 'w' ) as output_file:
        output_file.write( '\n'.join( summary ) + '\n' )
    print( '\n'.join( line.replace( '\t', ' | ' ) for line in summary ) )


if __name__ == '__main__':
    main()
