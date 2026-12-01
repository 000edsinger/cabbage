#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: check the settings of phase 2 step 3 and find step 2's training set, with every image for training or validation and none from a test recording
# Human: Eric Edsinger

"""
CABBAGE phase 2, step 3, script 001: find the training set

For non-programmers: this checks every setting, finds the training set that step 2 wrote for the labels named in the settings (its
handoff), and checks it: images for training and for validation, each with its file of outlines, and no other use. It lists the
images in a table for the next scripts. Every problem is listed at once; nothing is sent anywhere.

Usage (normally called by the Snakefile):
    python3 001-python-list_training_set.py --input_project_root <project> --input_config START_HERE-human_config.yaml --output_images output/1-output/1-<labels>-training_images.tsv
"""

import argparse
import os
import shutil
import sys

import yaml

HANDOFF = os.path.join( 'analysis', 'phase_02-segmentation', 'output_to_input', 'step_02-correct_segmentation' )


def whole_number( value, low = 1 ):
    return isinstance( value, int ) and not isinstance( value, bool ) and value >= low


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_config', required = True )
    parser.add_argument( '--output_images', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    problems = []
    labels = str( ( config.get( 'datasets' ) or [ {} ] )[ 0 ].get( 'dataset_identifier', '' ) )
    yolo, evaluation = config.get( 'yolo' ) or {}, config.get( 'evaluation' ) or {}
    if not str( yolo.get( 'starting_model', '' ) ).endswith( '-seg.pt' ):
        problems.append( 'yolo: starting_model is a segmentation model, its name ending in -seg.pt.' )
    for key in ( 'image_size_in_pixels', 'epochs', 'patience_in_epochs', 'batch_size' ):
        if not whole_number( yolo.get( key ) ):
            problems.append( 'yolo: ' + key + ' is a whole number, 1 or more.' )
    if not whole_number( yolo.get( 'seed' ), 0 ) or not isinstance( yolo.get( 'turn_up_to_degrees' ), ( int, float ) ) or not 0 <= yolo.get( 'turn_up_to_degrees' ) <= 180:
        problems.append( 'yolo: seed is a whole number, and turn_up_to_degrees a number from 0 to 180.' )
    if not isinstance( yolo.get( 'merge_overlapping_outlines' ), bool ):
        problems.append( 'yolo: merge_overlapping_outlines is true or false (false keeps each outline whole, as the human drew it).' )
    for key in ( 'overlap_needed', 'lowest_confidence' ):
        if not isinstance( evaluation.get( key ), ( int, float ) ) or isinstance( evaluation.get( key ), bool ) or not 0 < evaluation[ key ] < 1:
            problems.append( 'evaluation: ' + key + ' is a number between 0 and 1.' )
    if not os.path.isfile( os.path.expanduser( str( config.get( 'private_key_file', '' ) ) ) ):
        problems.append( 'private_key_file is not on this machine: ' + str( config.get( 'private_key_file', '' ) ) )
    folder = os.path.join( arguments.input_project_root, HANDOFF, labels )
    training_set, table = os.path.join( folder, '2-' + labels + '-training_set' ), os.path.join( folder, '2-' + labels + '-images.tsv' )
    if not os.path.isdir( training_set ) or not os.path.isfile( table ):
        problems.append( 'Step 2 has written no training set for ' + labels + ' (its handoff is not there): run step 2 first.' )
    else:
        with open( table ) as input_file:
            input_file.readline()
            rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
        uses = { row[ 2 ] for row in rows }
        if not uses <= { 'train', 'validation' } or 'train' not in uses or 'validation' not in uses:
            problems.append( 'The training set has images of these uses: ' + ', '.join( sorted( uses ) ) + '; it needs train and validation, and nothing else.' )
        missing = [ row[ 3 ] for row in rows if not os.path.isfile( os.path.join( training_set, row[ 3 ] ) ) or not os.path.isfile( os.path.join( training_set, row[ 3 ].replace( 'images/', 'labels/', 1 ).rsplit( '.', 1 )[ 0 ] + '.txt' ) ) ]
        if missing:
            problems.append( 'Images or their outline files are missing from the training set: ' + ', '.join( missing[ : 10 ] ) )
        if not os.path.isfile( os.path.join( training_set, 'classes.yaml' ) ):
            problems.append( 'The training set has no classes.yaml.' )
    if problems:
        for problem in [ str( len( problems ) ) + ( ' problem:' if len( problems ) == 1 else ' problems:' ) ] + problems:
            print( 'CRITICAL ERROR: ' + problem, file = sys.stderr )
        sys.exit( 1 )
    os.makedirs( os.path.dirname( arguments.output_images ) or '.', exist_ok = True )
    shutil.copyfile( table, arguments.output_images )
    print( 'Training set of %s: %d images for training, %d for validation' % ( labels, sum( row[ 2 ] == 'train' for row in rows ), sum( row[ 2 ] == 'validation' for row in rows ) ) )


if __name__ == '__main__':
    main()
