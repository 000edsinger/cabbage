#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 December 1 | Purpose: check the configuration, and find phase 4's tracks and the depictions of phase 2 step 4 they link, dataset by dataset
# Adapted from phase 4 step 1's script 001.
# Human: Eric Edsinger

"""
CABBAGE phase 5, step 1, script 001: list the tracks to join

For non-programmers: this checks every setting, and finds phase 4's tracks (its handoff, which must name the run given in the settings,
tracks_from_run) and the depictions of phase 2 step 4 they link (positions and areas). Every problem is listed at once. It copies
phase 2 step 4's list of datasets and of images into this run.

Usage (normally called by the Snakefile):
    python3 001-python-list_tracks.py --input_project_root ../../../.. --input_config START_HERE-human_config.yaml \\
        --output_datasets output/1-output/1-<manifest>-datasets_to_join.tsv --output_images output/1-output/1-<manifest>-images.tsv
"""

import argparse
import os
import shutil
import sys

import yaml

TRACKS = os.path.join( 'analysis', 'phase_04-track_depictions', 'output_to_input', 'step_01-track_by_position' )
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
    joining = config.get( 'joining' ) or {}
    distance, gap = joining.get( 'farthest_join_in_radii' ), joining.get( 'longest_join_gap_in_images' )
    if not isinstance( distance, ( int, float ) ) or isinstance( distance, bool ) or distance <= 0:
        problems.append( 'joining: farthest_join_in_radii is a number above 0.' )
    if not isinstance( gap, int ) or isinstance( gap, bool ) or gap < 0:
        problems.append( 'joining: longest_join_gap_in_images is a whole number, 0 or more.' )
    if not isinstance( ( config.get( 'overlays' ) or {} ).get( 'width_in_pixels' ), int ):
        problems.append( 'overlays: width_in_pixels is a whole number.' )
    handoff = os.path.join( arguments.input_project_root, TRACKS, 'handoff.tsv' )
    supplying = [ line.split( '\t' )[ 1 ] for line in open( handoff ).read().splitlines()[ 1 : ] if line.split( '\t' )[ 0 ] == manifest ] if os.path.isfile( handoff ) else []
    if supplying != [ str( config.get( 'tracks_from_run', '' ) ) ]:
        problems.append( 'tracks_from_run: phase 4\'s handoff supplies the tracks of ' + manifest + ' from ' + ( ', '.join( supplying ) or 'no run' ) + ', not from ' + str( config.get( 'tracks_from_run', '' ) ) + '.' )
    tracks, depictions = os.path.join( arguments.input_project_root, TRACKS, manifest ), os.path.join( arguments.input_project_root, DEPICTIONS, manifest )
    datasets_path, images_path = os.path.join( depictions, '1-' + manifest + '-datasets_to_segment.tsv' ), os.path.join( depictions, '1-' + manifest + '-images_to_segment.tsv' )
    rows = []
    if not os.path.isfile( datasets_path ) or not os.path.isfile( images_path ):
        problems.append( 'Phase 2 step 4 has handed on no depictions of ' + manifest + ': run it first.' )
    else:
        with open( datasets_path ) as input_file:
            input_file.readline()
            rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
        for row in rows:
            linked = os.path.join( tracks, '2-' + manifest + '-' + row[ 0 ] + '-depiction_tracks.tsv' )
            found = os.path.join( depictions, '4-' + manifest + '-' + row[ 0 ] + '-depictions.tsv' )
            if not os.path.isfile( linked ) or not os.path.isfile( found ):
                problems.append( row[ 0 ] + ': no tracks of phase 4, or no depictions of phase 2 step 4.' )
            elif first_value( linked, 'depictions_identifier' ) not in ( None, first_value( found, 'depictions_identifier' ) ):
                problems.append( row[ 0 ] + ': phase 4\'s tracks link other depictions (' + str( first_value( linked, 'depictions_identifier' ) ) + ') than phase 2 step 4 now hands on.' )
    if problems:
        for problem in [ str( len( problems ) ) + ( ' problem:' if len( problems ) == 1 else ' problems:' ) ] + problems:
            print( 'CRITICAL ERROR: ' + problem, file = sys.stderr )
        sys.exit( 1 )
    os.makedirs( os.path.dirname( arguments.output_datasets ) or '.', exist_ok = True )
    shutil.copyfile( datasets_path, arguments.output_datasets )
    shutil.copyfile( images_path, arguments.output_images )
    print( '%d datasets of tracks to join, from %s' % ( len( rows ), supplying[ 0 ] ) )


if __name__ == '__main__':
    main()
