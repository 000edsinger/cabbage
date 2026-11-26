#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: compare the outlines YOLO found in each validation image with the human's, per class and per image, by brightness, and draw them over the images
# Human: Eric Edsinger

"""
CABBAGE phase 2, step 3, script 004: evaluate on the validation images

For non-programmers: for each validation image, each outline the model found (with at least the lowest confidence) is paired with
the human's outline of the same class that it overlaps most, if they overlap by at least overlap_needed (intersection over union,
0 to 1). Paired outlines are right; a found one left over is a false find; a human one left over is a miss. Per image and class
this gives the counts, and from them precision (of the finds, the share that are right), recall (of the human's outlines, the share
found) and the mean overlap of the pairs. The images are grouped by brightness, in the five levels of the labeling rounds (S13).
Each validation image is also drawn at 1280 pixels wide: the human's outlines in green, the model's in magenta.

Ultralytics' own scores (mAP) are in the run's results too; these simpler counts are for reading by light.

Usage (normally called by the Snakefile):
    python3 004-python-evaluate_on_validation.py --input_config START_HERE-human_config.yaml --input_images <001's table> --input_training_set <step 2's training set>
        --input_results output/2-output/2-<labels>-results --output_per_image <table> --output_summary <table> --output_overlays <folder>
"""

import argparse
import json
import os

from PIL import Image, ImageChops, ImageDraw
import yaml

LEVELS = ( ( 0, 30 ), ( 30, 60 ), ( 60, 90 ), ( 90, 120 ), ( 120, 256 ) )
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


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'config', 'images', 'training_set', 'results' ):
        parser.add_argument( '--input_' + name, required = True )
    for name in ( 'per_image', 'summary', 'overlays' ):
        parser.add_argument( '--output_' + name, required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    needed, lowest = float( config[ 'evaluation' ][ 'overlap_needed' ] ), float( config[ 'evaluation' ][ 'lowest_confidence' ] )
    with open( os.path.join( arguments.input_training_set, 'classes.yaml' ) ) as input_file:
        names = yaml.safe_load( input_file )[ 'names' ]
    classes = [ names[ key ] for key in sorted( names ) ]
    with open( arguments.input_images ) as input_file:
        input_file.readline()
        images = { '%s_image_%s' % ( row[ 0 ], row[ 1 ] ): row for row in ( line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ) if row[ 2 ] == 'validation' }
    with open( os.path.join( arguments.input_results, 'predictions.jsonl' ) ) as input_file:
        predictions = { content[ 'image' ]: content for content in ( json.loads( line ) for line in input_file if line.strip() ) }
    missing = sorted( set( images ) - set( predictions ) )
    if missing:
        raise SystemExit( 'CRITICAL ERROR: no outlines found were recorded for ' + ', '.join( missing ) )
    os.makedirs( arguments.output_overlays, exist_ok = True )
    rows = []
    for name, row in sorted( images.items() ):
        width, height = int( row[ 4 ] ), int( row[ 5 ] )
        size = ( width // SCALE, height // SCALE )
        human = []
        with open( os.path.join( arguments.input_training_set, 'labels', 'val', name + '.txt' ) ) as input_file:
            for line in input_file:
                values = line.split()
                if values:
                    human.append( ( int( values[ 0 ] ), [ ( float( values[ k ] ) * width, float( values[ k + 1 ] ) * height ) for k in range( 1, len( values ), 2 ) ] ) )
        found = [ ( one[ 'class' ], one[ 'points' ], one[ 'confidence' ] ) for one in predictions[ name ][ 'found' ] if one[ 'confidence' ] >= lowest ]
        picture = Image.open( os.path.join( arguments.input_training_set, 'images', 'val', name + '.png' ) ).convert( 'RGB' )
        brightness = float( row[ 6 ] )
        if brightness < 60:          # for the eye only
            picture = picture.point( lambda value: min( 255, int( value * min( 8.0, 90.0 / max( brightness, 1.0 ) ) ) ) )
        drawing = ImageDraw.Draw( picture )
        for index, label in enumerate( classes ):
            mine = [ shape( points, size ) for kind, points in human if kind == index ]
            theirs = sorted( [ ( confidence, shape( points, size ) ) for kind, points, confidence in found if kind == index ], key = lambda one: -one[ 0 ] )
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
            rows.append( [ row[ 0 ], row[ 1 ], '%.1f' % brightness, str( next( level for level, ( low, high ) in enumerate( LEVELS, start = 1 ) if low <= brightness < high ) ), label,
                           str( len( mine ) ), str( len( theirs ) ), str( right ), str( len( theirs ) - right ), str( len( mine ) - right ), '%.3f' % ( sum( overlaps ) / right ) if right else 'status_none_paired' ] )
        for kind, points in human:
            drawing.line( points + points[ : 1 ], fill = ( 0, 255, 0 ), width = 4 )
        for kind, points, confidence in found:
            if len( points ) >= 2:
                drawing.line( [ tuple( point ) for point in points ] + [ tuple( points[ 0 ] ) ], fill = ( 255, 0, 255 ), width = 3 )
        picture.resize( ( 1280, round( height * 1280 / width ) ), Image.Resampling.LANCZOS ).save( os.path.join( arguments.output_overlays, name + '.png' ) )
    head = [ 'dataset_identifier', 'image_number (of the dataset; for a video, its frame number)', 'image_brightness (average gray value)', 'brightness_level (1 is the darkest)', 'class',
             'outlines_by_the_human', 'outlines_found (with at least the lowest confidence)', 'right (paired)', 'false_finds', 'misses', 'mean_overlap_of_the_pairs (intersection over union)' ]
    with open( arguments.output_per_image, 'w' ) as output_file:
        output_file.write( '\t'.join( head ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in rows ) )
    summary = [ '\t'.join( [ 'class', 'brightness_level (1 is the darkest; all: every level)', 'images', 'outlines_by_the_human', 'outlines_found', 'right', 'precision (right of found)', 'recall (right of the human outlines)', 'mean_overlap_of_the_pairs' ] ) ]
    for label in classes:
        for level in [ str( k ) for k in range( 1, len( LEVELS ) + 1 ) ] + [ 'all' ]:
            group = [ row for row in rows if row[ 4 ] == label and ( level == 'all' or row[ 3 ] == level ) ]
            if not group:
                continue
            human, found, right = ( sum( int( row[ k ] ) for row in group ) for k in ( 5, 6, 7 ) )
            paired = [ ( float( row[ 10 ] ), int( row[ 7 ] ) ) for row in group if row[ 10 ] != 'status_none_paired' ]
            summary.append( '\t'.join( [ label, level, str( len( group ) ), str( human ), str( found ), str( right ), '%.3f' % ( right / found ) if found else 'status_none_found',
                                         '%.3f' % ( right / human ) if human else 'status_none_labeled', '%.3f' % ( sum( value * count for value, count in paired ) / right ) if right else 'status_none_paired' ] ) )
    with open( arguments.output_summary, 'w' ) as output_file:
        output_file.write( '\n'.join( summary ) + '\n' )
    print( '\n'.join( line.replace( '\t', ' | ' ) for line in summary ) )


if __name__ == '__main__':
    main()
