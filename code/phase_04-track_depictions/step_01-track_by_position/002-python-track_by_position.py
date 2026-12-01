#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 December 1 | Purpose: link the accepted depictions of every dataset across images into tracks, by position: nearest pairs first, within a distance in body radii, across short gaps
# Human: Eric Edsinger

"""
CABBAGE phase 4, step 1, script 002: track by position

For non-programmers: a track is a hypothesis that linked depictions show the same individual (framework section 5.6). For each dataset,
image by image in order, every accepted depiction of the individual class (phase 3) is linked to a track:

  - The candidates are the tracks whose last depiction is at most longest_gap_in_images images back (a track may skip images where
    its animal was rejected or missed), and at most farthest_link_in_radii body radii away (the radius of a circle of the depiction's
    area, averaged over the two depictions).
  - The nearest pairs are linked first; each track and each depiction once per image (Eric, 2026-12-01).
  - A depiction left over starts a new track. A track that has skipped more than longest_gap_in_images images ends.

Why CABBAGE tracks at all, though pose tools can: framework D65. Per dataset this writes each accepted depiction with its track, and a
table of tracks; and one summary.

Usage (normally called by the Snakefile):
    python3 002-python-track_by_position.py --input_config START_HERE-human_config.yaml --input_datasets <001's table> --input_decisions <phase 3's handoff folder>
        --input_depictions <phase 2 step 4's handoff folder> --input_manifest_identifier <manifest> --output_folder output/2-output --output_summary <table>
"""

import argparse
import concurrent.futures
import math
import os
import statistics

import yaml

TRACK_HEADERS = [ 'depictions_identifier (the set of depictions, framework D64)', 'experiment_identifier', 'dataset_identifier', 'camera_number',
                  'image_number (number of the image in the dataset; for a video, its frame number)', 'depiction_number (as in the depictions of phase 2 step 4)',
                  'track_number (within the dataset, counting from 1 in order of the track\'s first image)', 'link_distance_in_radii (from the track\'s previous depiction; status_not_applicable for the first)',
                  'images_skipped_before (images between this depiction and the track\'s previous one; status_not_applicable for the first)', 'linked_by (python_rule, person or tool)' ]
TRACKS_TABLE_HEADERS = [ 'dataset_identifier', 'track_number', 'first_image', 'last_image', 'images_with_a_depiction', 'images_spanned (last minus first plus 1)', 'gaps (times images were skipped)',
                         'longest_gap_in_images' ]
NOT_APPLICABLE = 'status_not_applicable'


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def track_dataset( job ):
    config, decisions_folder, depictions_folder, manifest, dataset = job
    farthest, longest = float( config[ 'linking' ][ 'farthest_link_in_radii' ] ), int( config[ 'linking' ][ 'longest_gap_in_images' ] )
    individual = str( config[ 'individual_class' ] )
    accepted = { ( row[ 'image_number' ], row[ 'depiction_number' ] ) for row in read_table( os.path.join( decisions_folder, '2-' + manifest + '-' + dataset + '-depiction_filter_decisions.tsv' ) )
                 if row[ 'decision' ] == 'accepted' and row[ 'class' ] == individual }
    by_image = {}
    for row in read_table( os.path.join( depictions_folder, '4-' + manifest + '-' + dataset + '-depictions.tsv' ) ):
        if ( row[ 'image_number' ], row[ 'depiction_number' ] ) in accepted:
            by_image.setdefault( int( row[ 'image_number' ] ), [] ).append( row )
    open_tracks, tracks, linked = {}, {}, []           # open: number -> ( last image, x, y, radius ); tracks: number -> [ images ]
    for image in sorted( by_image ):
        for number in [ number for number, state in open_tracks.items() if image - state[ 0 ] - 1 > longest ]:
            del open_tracks[ number ]
        rows = by_image[ image ]
        points = [ ( float( row[ 'centroid_x_in_pixels' ] ), float( row[ 'centroid_y_in_pixels' ] ), math.sqrt( max( float( row[ 'area_in_pixels' ] ), 0.0 ) / math.pi ) ) for row in rows ]
        pairs = []
        for number, ( last, x, y, radius ) in open_tracks.items():
            for index, ( u, v, own ) in enumerate( points ):
                scale = ( radius + own ) / 2 or 1.0
                distance = math.hypot( u - x, v - y ) / scale
                if distance <= farthest:
                    pairs.append( ( distance, number, index ) )
        pairs.sort()
        taken_tracks, taken_points, assignment = set(), set(), {}
        for distance, number, index in pairs:
            if number not in taken_tracks and index not in taken_points:
                taken_tracks.add( number )
                taken_points.add( index )
                assignment[ index ] = ( number, distance, image - open_tracks[ number ][ 0 ] - 1 )
        for index, row in enumerate( rows ):
            if index in assignment:
                number, distance, skipped = assignment[ index ]
                link, skipped_text = '%.4f' % distance, str( skipped )
            else:
                number = len( tracks ) + 1
                link, skipped_text = NOT_APPLICABLE, NOT_APPLICABLE
                tracks[ number ] = []
            tracks[ number ].append( image )
            open_tracks[ number ] = ( image, ) + points[ index ]
            linked.append( [ row[ 'depictions_identifier' ], row[ 'experiment_identifier' ], dataset, row[ 'camera_number' ], str( image ), row[ 'depiction_number' ], str( number ), link, skipped_text, 'python_rule' ] )
    table = []
    for number, images in sorted( tracks.items() ):
        gaps = [ b - a - 1 for a, b in zip( images, images[ 1 : ] ) if b - a > 1 ]
        table.append( [ dataset, str( number ), str( images[ 0 ] ), str( images[ -1 ] ), str( len( images ) ), str( images[ -1 ] - images[ 0 ] + 1 ), str( len( gaps ) ), str( max( gaps ) if gaps else 0 ) ] )
    return dataset, linked, table


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'config', 'datasets', 'decisions', 'depictions', 'manifest_identifier' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_summary', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    datasets = read_table( arguments.input_datasets )
    os.makedirs( arguments.output_folder, exist_ok = True )
    summary = []
    jobs = [ ( config, arguments.input_decisions, arguments.input_depictions, arguments.input_manifest_identifier, row[ 'dataset_identifier' ] ) for row in datasets ]
    images_of = { row[ 'dataset_identifier' ]: int( row[ 'number_of_images_to_segment' ] ) for row in datasets }
    with concurrent.futures.ProcessPoolExecutor( max_workers = max( 1, int( config.get( 'cores', 4 ) ) ) ) as pool:
        for dataset, linked, table in pool.map( track_dataset, jobs ):
            base = os.path.join( arguments.output_folder, '2-' + arguments.input_manifest_identifier + '-' + dataset )
            with open( base + '-depiction_tracks.tsv', 'w' ) as output_file:
                output_file.write( '\t'.join( TRACK_HEADERS ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in linked ) )
            with open( base + '-tracks.tsv', 'w' ) as output_file:
                output_file.write( '\t'.join( TRACKS_TABLE_HEADERS ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in table ) )
            lengths = [ int( row[ 4 ] ) for row in table ]
            images = images_of[ dataset ]
            summary.append( [ dataset, str( images ), str( len( linked ) ), str( len( table ) ), '%.0f' % statistics.median( lengths ) if lengths else '0', str( max( lengths ) if lengths else 0 ),
                              str( sum( 1 for value in lengths if value >= images / 2 ) ), str( sum( 1 for value in lengths if value == 1 ) ),
                              '%.1f' % ( 100.0 * sum( value for value in lengths if value >= images / 2 ) / len( linked ) ) if linked else '0.0' ] )
            print( dataset + ': ' + ' | '.join( summary[ -1 ][ 1 : ] ), flush = True )
    with open( arguments.output_summary, 'w' ) as output_file:
        output_file.write( '\t'.join( [ 'dataset_identifier', 'images', 'tracked_depictions', 'tracks', 'median_track_length_in_images', 'longest_track_in_images',
                                        'tracks_over_half_the_images', 'tracks_of_one_image', 'percent_of_depictions_in_tracks_over_half_the_images' ] ) + '\n' +
                           ''.join( '\t'.join( row ) + '\n' for row in summary ) )


if __name__ == '__main__':
    main()
