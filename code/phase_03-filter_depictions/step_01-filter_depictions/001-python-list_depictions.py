#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: check the configuration, and find the depictions that phase 2 step 4 handed on, dataset by dataset
# Human: Eric Edsinger

"""
CABBAGE phase 3, step 1, script 001: list the depictions to filter

For non-programmers: this checks every setting, and finds the depictions that phase 2 step 4 wrote (its handoff): for each dataset,
the table of depictions, the table of their outlines and the table of images. The handoff must name the step 4 run given in the
settings (depictions_from_run), so that the run's identity shows which depictions were filtered. Every problem is listed at once.
It copies step 4's list of datasets and of images (with each image's prepared file, for the overlays) into this run.

Usage (normally called by the Snakefile):
    python3 001-python-list_depictions.py --input_project_root ../../../.. --input_config START_HERE-human_config.yaml \\
        --output_datasets output/1-output/1-<manifest>-datasets_to_filter.tsv --output_images output/1-output/1-<manifest>-images.tsv
"""

import argparse
import os
import shutil
import sys

import yaml

HANDOFF = os.path.join( 'analysis', 'phase_02-segmentation', 'output_to_input', 'step_04-apply_yolo' )


def number( value, low = 0.0 ):
    return isinstance( value, ( int, float ) ) and not isinstance( value, bool ) and value > low


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_config', required = True )
    parser.add_argument( '--output_datasets', required = True )
    parser.add_argument( '--output_images', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    problems = []
    manifest = str( ( config.get( 'datasets' ) or [ {} ] )[ 0 ].get( 'dataset_identifier', '' ) )
    rules = config.get( 'rules' ) or {}
    for key in ( 'smallest_share_of_median_area', 'largest_share_of_median_area', 'group_above_share_of_median_area' ):
        if not number( rules.get( key ) ):
            problems.append( 'rules: ' + key + ' is a number above 0.' )
    if not problems and not rules[ 'smallest_share_of_median_area' ] < rules[ 'group_above_share_of_median_area' ] <= rules[ 'largest_share_of_median_area' ]:
        problems.append( 'rules: smallest_share_of_median_area < group_above_share_of_median_area <= largest_share_of_median_area.' )
    if not isinstance( rules.get( 'most_tags_on_an_individual' ), int ) or isinstance( rules.get( 'most_tags_on_an_individual' ), bool ) or rules[ 'most_tags_on_an_individual' ] < 0:
        problems.append( 'rules: most_tags_on_an_individual is a whole number, 0 or more.' )
    if not isinstance( rules.get( 'fewest_tags_on_an_individual' ), int ) or isinstance( rules.get( 'fewest_tags_on_an_individual' ), bool ) or not 0 <= rules[ 'fewest_tags_on_an_individual' ] <= ( rules.get( 'most_tags_on_an_individual' ) if isinstance( rules.get( 'most_tags_on_an_individual' ), int ) else 0 ):
        problems.append( 'rules: fewest_tags_on_an_individual is a whole number from 0 to most_tags_on_an_individual.' )
    if not isinstance( rules.get( 'keep_groups' ), bool ):
        problems.append( 'rules: keep_groups is true or false.' )
    if not str( config.get( 'individual_class', '' ) ).strip() or not str( config.get( 'tag_class', '' ) ).strip() or config.get( 'individual_class' ) == config.get( 'tag_class' ):
        problems.append( 'individual_class and tag_class are two different class names.' )
    overlays = config.get( 'overlays' ) or {}
    if not all( isinstance( overlays.get( key ), int ) and overlays[ key ] >= 1 for key in ( 'number_per_dataset', 'width_in_pixels' ) ):
        problems.append( 'overlays: number_per_dataset and width_in_pixels are whole numbers.' )
    folder = os.path.join( arguments.input_project_root, HANDOFF, manifest )
    handoff = os.path.join( arguments.input_project_root, HANDOFF, 'handoff.tsv' )
    supplying = [ line.split( '\t' )[ 1 ] for line in open( handoff ).read().splitlines()[ 1 : ] if line.split( '\t' )[ 0 ] == manifest ] if os.path.isfile( handoff ) else []
    if supplying != [ str( config.get( 'depictions_from_run', '' ) ) ]:
        problems.append( 'depictions_from_run: phase 2 step 4\'s handoff supplies the depictions of ' + manifest + ' from ' + ( ', '.join( supplying ) or 'no run' ) + ', not from ' + str( config.get( 'depictions_from_run', '' ) ) + '.' )
    datasets_path = os.path.join( folder, '1-' + manifest + '-datasets_to_segment.tsv' )
    images_path = os.path.join( folder, '1-' + manifest + '-images_to_segment.tsv' )
    rows = []
    if not os.path.isfile( datasets_path ) or not os.path.isfile( images_path ):
        problems.append( 'Phase 2 step 4 has handed on no depictions of ' + manifest + ' (its handoff is not there): run it first.' )
    else:
        with open( datasets_path ) as input_file:
            input_file.readline()
            rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
        for row in rows:
            for kind in ( 'depictions', 'outlines', 'images' ):
                if not os.path.isfile( os.path.join( folder, '4-' + manifest + '-' + row[ 0 ] + '-' + kind + '.tsv' ) ):
                    problems.append( row[ 0 ] + ': no ' + kind + ' table in the handoff.' )
            with open( os.path.join( folder, '4-' + manifest + '-' + row[ 0 ] + '-depictions.tsv' ) ) as input_file:
                classes = set()
                input_file.readline()
                for line in input_file:
                    classes.add( line.split( '\t' )[ 6 ] )
            if classes and not classes <= { str( config.get( 'individual_class' ) ), str( config.get( 'tag_class' ) ) }:
                problems.append( row[ 0 ] + ': the depictions have classes other than individual_class and tag_class: ' + ', '.join( sorted( classes ) ) + '.' )
    if problems:
        for problem in [ str( len( problems ) ) + ( ' problem:' if len( problems ) == 1 else ' problems:' ) ] + problems:
            print( 'CRITICAL ERROR: ' + problem, file = sys.stderr )
        sys.exit( 1 )
    os.makedirs( os.path.dirname( arguments.output_datasets ) or '.', exist_ok = True )
    shutil.copyfile( datasets_path, arguments.output_datasets )
    shutil.copyfile( images_path, arguments.output_images )
    print( '%d datasets of depictions to filter, from %s' % ( len( rows ), supplying[ 0 ] ) )


if __name__ == '__main__':
    main()
