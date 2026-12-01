#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: check that every image has its results, and write the depictions, their outlines and a table of images of every dataset
# Human: Eric Edsinger
# Adapted from phase 2 step 1's script 004; outlines as polygons (as the human depictions are), not masks.

"""
CABBAGE phase 2, step 4, script 004: write the depictions

For non-programmers: the results came back as one line of text per image. This checks that every image that was listed has exactly
one line, and writes three tables per dataset:

  - the depictions: one row per thing the model found (framework section 5.4), with its class, confidence, center, area and box;
  - their outlines: one row each, the polygon in pixels of the image as shown, written as the human depictions are ("x,y;x,y;...",
    step 2's tool 000), so that a tool's depictions and a person's are compared like with like (framework D26 and D64);
  - the images: one row per image, with its number of depictions of each class, so that an image in which nothing was found is
    there too.

Nothing is judged or left out. The set of depictions of this run has the identifier depictions_yolo_<the run's numbers>_<its details>
(framework D64), written in every row. The tables are all lowercase and have no empty cell (Eric, 2026-11-24).

Usage (normally called by the Snakefile):
    python3 004-python-write_depictions.py --input_config START_HERE-human_config.yaml --input_datasets <1-...-datasets_to_segment.tsv> \\
        --input_images <1-...-images_to_segment.tsv> --input_results output/2-output/2-<manifest>-results --input_manifest_identifier <manifest> \\
        --input_run_folder . --output_folder output/4-output
"""

import argparse
import json
import os
import re
import sys

import yaml

HEADERS = [
    'depictions_identifier (the set of depictions of this run, framework D64)',
    'experiment_identifier (identifier of the experiment)',
    'dataset_identifier (identifier of the dataset)',
    'camera_number (number of the camera)',
    'image_number (number of the image in the dataset; for a video, its frame number)',
    'depiction_number (number of the depiction within the image, counting from 1, the surest first)',
    'class (what the model found: one of the classes it was trained on)',
    'confidence (the model\'s confidence in this depiction, 0 to 1)',
    'centroid_x_in_pixels (horizontal position of the center of the outline, from the left edge of the image as shown)',
    'centroid_y_in_pixels (vertical position of the center of the outline, from the top edge of the image as shown)',
    'area_in_pixels (area inside the outline, in square pixels)',
    'box_left_in_pixels (left edge of the box YOLO found)',
    'box_top_in_pixels (top edge of the box)',
    'box_right_in_pixels (right edge of the box)',
    'box_bottom_in_pixels (bottom edge of the box)',
    'number_of_outline_points (in the outlines table)',
    'outline_file_path (table of the outlines, in the same folder; the row with the same image_number and depiction_number)',
    'segmentation_tool_name (tool that made the depiction)',
    'segmentation_tool_version (version of that tool)',
    'content_type (what the depiction shows; status_to_be_determined until the filter phase)',
]
OUTLINE_HEADERS = [ 'image_number (number of the image in the dataset)', 'depiction_number (number of the depiction within the image)', 'image_width_in_pixels', 'image_height_in_pixels',
                    'points_in_pixels (the outline, x,y separated by ";", in the image as shown, turned; as in the human depictions)' ]


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def depictions_identifier( run_folder ):
    """depictions_yolo_data_NN_code_NN_settings_NN_<details> (framework D64), from the run folder's name."""
    match = re.match( r'^.+___(data_[0-9]+)-(code_[0-9]+)-(settings_[0-9]+)-(.+)$', os.path.basename( os.path.abspath( run_folder ) ) )
    return 'depictions_yolo_' + '_'.join( match.groups() ) if match else 'depictions_yolo_status_run_without_identity'


def main():
    parser = argparse.ArgumentParser( description = 'Write the depictions, their outlines and the images' )
    for name in ( 'config', 'datasets', 'images', 'results', 'manifest_identifier', 'run_folder' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config, 'r' ) as input_file:
        config = yaml.safe_load( input_file )
    datasets, wanted = read_table( arguments.input_datasets ), {}
    for row in read_table( arguments.input_images ):
        wanted.setdefault( row[ 'dataset_identifier' ], [] ).append( int( row[ 'image_number' ] ) )
    identifier_of_set = depictions_identifier( arguments.input_run_folder )

    problems, contents, classes = [], {}, None
    for row in datasets:
        identifier, found, version = row[ 'dataset_identifier' ], {}, ''
        path = os.path.join( arguments.input_results, identifier + '.jsonl' )
        if not os.path.isfile( path ):
            problems.append( identifier + ': no results came back.' )
            continue
        with open( path, 'r' ) as input_file:
            for line in input_file:
                content = json.loads( line )
                if 'info' in content:
                    version = 'Ultralytics ' + content[ 'info' ][ 'ultralytics' ]
                    if content[ 'info' ][ 'settings' ] != config[ 'yolo' ]:
                        problems.append( identifier + ': its results were made with other YOLO settings.' )
                    if classes is not None and content[ 'info' ][ 'classes' ] != classes:
                        problems.append( identifier + ': its results were made by a model with other classes.' )
                    classes = content[ 'info' ][ 'classes' ]
                else:
                    if content[ 'image' ] in found:
                        problems.append( identifier + ': image ' + str( content[ 'image' ] ) + ' has more than one line of results.' )
                    found[ content[ 'image' ] ] = content
        missing = [ number for number in wanted[ identifier ] if number not in found ]
        extra = [ number for number in found if number not in set( wanted[ identifier ] ) ]
        if missing:
            problems.append( identifier + ': ' + str( len( missing ) ) + ' images have no results, for example ' + str( missing[ 0 ] ) + '.' )
        if extra:
            problems.append( identifier + ': ' + str( len( extra ) ) + ' images have results and were not listed, for example ' + str( extra[ 0 ] ) + '.' )
        contents[ identifier ] = ( found, version )
    if problems:
        stop( problems[ : 30 ] )
    names = [ classes[ key ] for key in sorted( classes, key = int ) ] if classes else []

    os.makedirs( arguments.output_folder, exist_ok = True )
    total = 0
    for row in datasets:
        identifier = row[ 'dataset_identifier' ]
        found, version = contents[ identifier ]
        width, height = row[ 'width_in_pixels' ], row[ 'height_in_pixels' ]
        base = '4-' + arguments.input_manifest_identifier + '-' + identifier
        with open( os.path.join( arguments.output_folder, base + '-depictions.tsv' ), 'w' ) as output_file, open( os.path.join( arguments.output_folder, base + '-outlines.tsv' ), 'w' ) as outlines_file, open( os.path.join( arguments.output_folder, base + '-images.tsv' ), 'w' ) as images_file:
            images_file.write( '\t'.join( [ 'depictions_identifier (the set of depictions of this run, framework D64)', 'experiment_identifier (identifier of the experiment)', 'dataset_identifier (identifier of the dataset)',
                                            'camera_number (number of the camera)', 'image_number (number of the image in the dataset; for a video, its frame number)', 'number_of_depictions (of every class)' ] +
                                          [ 'number_of_' + name + '_depictions' for name in names ] ) + '\n' )
            output_file.write( '\t'.join( HEADERS ) + '\n' )
            outlines_file.write( '\t'.join( OUTLINE_HEADERS ) + '\n' )
            for number in wanted[ identifier ]:
                finds = sorted( found[ number ][ 'found' ], key = lambda one: -one[ 'confidence' ] )
                images_file.write( '\t'.join( [ identifier_of_set, str( config[ 'experiment_identifier' ] ), identifier, row[ 'camera_number' ], str( number ), str( len( finds ) ) ] +
                                              [ str( sum( 1 for one in finds if classes[ str( one[ 'class' ] ) ] == name ) ) for name in names ] ) + '\n' )
                for depiction_number, one in enumerate( finds, start = 1 ):
                    points = one[ 'points' ]
                    output_file.write( '\t'.join( [ identifier_of_set, str( config[ 'experiment_identifier' ] ), identifier, row[ 'camera_number' ], str( number ), str( depiction_number ), classes[ str( one[ 'class' ] ) ],
                                                    '%.5f' % one[ 'confidence' ], '%.2f' % one[ 'x' ], '%.2f' % one[ 'y' ], '%.1f' % one[ 'area' ] ] + [ '%.2f' % value for value in one[ 'box' ] ] +
                                                  [ str( len( points ) ), base + '-outlines.tsv', 'YOLO segmentation model trained in phase 2 step 3 (' + str( config[ 'model_from_run' ] ) + ')', version, 'status_to_be_determined' ] ) + '\n' )
                    outlines_file.write( '\t'.join( [ str( number ), str( depiction_number ), width, height, ';'.join( '%.2f,%.2f' % ( x, y ) for x, y in points ) or 'status_no_outline' ] ) + '\n' )
                    total += 1
    print( 'Wrote ' + str( total ) + ' depictions (' + identifier_of_set + ') of ' + str( len( datasets ) ) + ' datasets' )


if __name__ == '__main__':
    main()
