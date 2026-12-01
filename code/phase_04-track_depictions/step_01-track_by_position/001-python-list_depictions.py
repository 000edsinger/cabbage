#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 December 1 | Purpose: check the configuration, and find phase 3's decisions and the depictions of phase 2 step 4 they are about, dataset by dataset
# Human: Eric Edsinger

"""
CABBAGE phase 4, step 1, script 001: list the depictions to track

For non-programmers: this checks every setting, and finds phase 3's decisions (its handoff, which must name the run given in the
settings, decisions_from_run) and the depictions of phase 2 step 4 that phase 3 filtered (positions and areas). It checks that both
are about the same set of depictions (their depictions_identifier). Every problem is listed at once. It copies phase 2 step 4's list
of datasets and of images into this run.

Usage (normally called by the Snakefile):
    python3 001-python-list_depictions.py --input_project_root ../../../.. --input_config START_HERE-human_config.yaml \\
        --output_datasets output/1-output/1-<manifest>-datasets_to_track.tsv --output_images output/1-output/1-<manifest>-images.tsv
"""

import argparse
import os
import shutil
import sys

import yaml

DECISIONS = os.path.join( 'analysis', 'phase_03-filter_depictions', 'output_to_input', 'step_01-filter_depictions' )
DEPICTIONS = os.path.join( 'analysis', 'phase_02-segmentation', 'output_to_input', 'step_04-apply_yolo' )


def first_value( path, column ):
    with open( path ) as input_file:
        names = [ name.split( ' (' )[ 0 ] for name in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        line = input_file.readline()
    return dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ).get( column ) if line else None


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
    linking = config.get( 'linking' ) or {}
    distance, gap = linking.get( 'farthest_link_in_radii' ), linking.get( 'longest_gap_in_images' )
    if not isinstance( distance, ( int, float ) ) or isinstance( distance, bool ) or distance <= 0:
        problems.append( 'linking: farthest_link_in_radii is a number above 0.' )
    if not isinstance( gap, int ) or isinstance( gap, bool ) or gap < 0:
        problems.append( 'linking: longest_gap_in_images is a whole number, 0 or more.' )
    if not str( config.get( 'individual_class', '' ) ).strip():
        problems.append( 'individual_class is the class of the individuals.' )
    if not isinstance( ( config.get( 'overlays' ) or {} ).get( 'width_in_pixels' ), int ):
        problems.append( 'overlays: width_in_pixels is a whole number.' )
    handoff = os.path.join( arguments.input_project_root, DECISIONS, 'handoff.tsv' )
    supplying = [ line.split( '\t' )[ 1 ] for line in open( handoff ).read().splitlines()[ 1 : ] if line.split( '\t' )[ 0 ] == manifest ] if os.path.isfile( handoff ) else []
    if supplying != [ str( config.get( 'decisions_from_run', '' ) ) ]:
        problems.append( 'decisions_from_run: phase 3\'s handoff supplies the decisions about ' + manifest + ' from ' + ( ', '.join( supplying ) or 'no run' ) + ', not from ' + str( config.get( 'decisions_from_run', '' ) ) + '.' )
    decisions, depictions = os.path.join( arguments.input_project_root, DECISIONS, manifest ), os.path.join( arguments.input_project_root, DEPICTIONS, manifest )
    datasets_path, images_path = os.path.join( depictions, '1-' + manifest + '-datasets_to_segment.tsv' ), os.path.join( depictions, '1-' + manifest + '-images_to_segment.tsv' )
    rows = []
    if not os.path.isfile( datasets_path ) or not os.path.isfile( images_path ):
        problems.append( 'Phase 2 step 4 has handed on no depictions of ' + manifest + ': run it first.' )
    else:
        with open( datasets_path ) as input_file:
            input_file.readline()
            rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
        for row in rows:
            decided = os.path.join( decisions, '2-' + manifest + '-' + row[ 0 ] + '-depiction_filter_decisions.tsv' )
            found = os.path.join( depictions, '4-' + manifest + '-' + row[ 0 ] + '-depictions.tsv' )
            if not os.path.isfile( decided ) or not os.path.isfile( found ):
                problems.append( row[ 0 ] + ': no decisions of phase 3, or no depictions of phase 2 step 4.' )
            elif first_value( decided, 'depictions_identifier' ) not in ( None, first_value( found, 'depictions_identifier' ) ):
                problems.append( row[ 0 ] + ': phase 3\'s decisions are about other depictions (' + str( first_value( decided, 'depictions_identifier' ) ) + ') than phase 2 step 4 now hands on (' + str( first_value( found, 'depictions_identifier' ) ) + ').' )
    if problems:
        for problem in [ str( len( problems ) ) + ( ' problem:' if len( problems ) == 1 else ' problems:' ) ] + problems:
            print( 'CRITICAL ERROR: ' + problem, file = sys.stderr )
        sys.exit( 1 )
    os.makedirs( os.path.dirname( arguments.output_datasets ) or '.', exist_ok = True )
    shutil.copyfile( datasets_path, arguments.output_datasets )
    shutil.copyfile( images_path, arguments.output_images )
    print( '%d datasets to track, decisions from %s' % ( len( rows ), supplying[ 0 ] ) )


if __name__ == '__main__':
    main()
