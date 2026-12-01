#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 December 1 | Purpose: join the pieces of tracks of phase 4, where one ends and another starts later in the same place, into joined tracks
# Human: Eric Edsinger

"""
CABBAGE phase 5, step 1, script 002: join the tracks

For non-programmers: phase 4's tracks break where an individual was rejected or missed for more images than its gap allowed, though it
did not move (Eric, 2026-12-01). Here, for each dataset, the end of every track is compared with the start of every later track: if
the later track starts at most farthest_join_in_radii body radii from where the earlier one ended, and at most
longest_join_gap_in_images images later, the two are candidates. The nearest pairs are joined first (then the shortest gap); each end
and each start is joined once. Chains of joined pieces become joined tracks, numbered from 1 in order of their first image. A joined
track is a hypothesis that its pieces show the same individual (framework section 5.6); each join is recorded with its distance and gap.

Per dataset this writes: the joins (each piece with its joined track); each tracked depiction with its piece and joined track; a table
of joined tracks; and one summary.

Usage (normally called by the Snakefile):
    python3 002-python-join_tracks.py --input_config START_HERE-human_config.yaml --input_datasets <001's table> --input_tracks <phase 4's handoff folder>
        --input_depictions <phase 2 step 4's handoff folder> --input_manifest_identifier <manifest> --output_folder output/2-output --output_summary <table>
"""

import argparse
import concurrent.futures
import math
import os

import yaml

NOT_APPLICABLE = 'status_not_applicable'


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def join_dataset( job ):
    config, tracks_folder, depictions_folder, manifest, dataset = job
    farthest, longest = float( config[ 'joining' ][ 'farthest_join_in_radii' ] ), int( config[ 'joining' ][ 'longest_join_gap_in_images' ] )
    linked = read_table( os.path.join( tracks_folder, '2-' + manifest + '-' + dataset + '-depiction_tracks.tsv' ) )
    places = { ( row[ 'image_number' ], row[ 'depiction_number' ] ): ( float( row[ 'centroid_x_in_pixels' ] ), float( row[ 'centroid_y_in_pixels' ] ), math.sqrt( max( float( row[ 'area_in_pixels' ] ), 0.0 ) / math.pi ) )
               for row in read_table( os.path.join( depictions_folder, '4-' + manifest + '-' + dataset + '-depictions.tsv' ) ) }
    pieces = {}
    for row in linked:
        pieces.setdefault( int( row[ 'track_number' ] ), [] ).append( ( int( row[ 'image_number' ] ), row[ 'depiction_number' ] ) )
    for members in pieces.values():
        members.sort()
    ends = { number: ( members[ -1 ][ 0 ], ) + places[ ( str( members[ -1 ][ 0 ] ), members[ -1 ][ 1 ] ) ] for number, members in pieces.items() }
    starts = sorted( ( members[ 0 ][ 0 ], number ) + places[ ( str( members[ 0 ][ 0 ] ), members[ 0 ][ 1 ] ) ] for number, members in pieces.items() )
    candidates = []
    for earlier, ( last, x, y, radius ) in ends.items():
        for first, later, u, v, own in starts:
            if first <= last:
                continue
            if first - last - 1 > longest:
                break
            distance = math.hypot( u - x, v - y ) / ( ( radius + own ) / 2 or 1.0 )
            if distance <= farthest:
                candidates.append( ( distance, first - last - 1, earlier, later ) )
    candidates.sort()
    following, joined_from = {}, {}
    for distance, gap, earlier, later in candidates:
        if earlier not in following and later not in joined_from:
            following[ earlier ] = ( later, distance, gap )
            joined_from[ later ] = earlier
    chains = []
    for number in pieces:
        if number in joined_from:
            continue
        chain = [ ( number, NOT_APPLICABLE, NOT_APPLICABLE ) ]
        while chain[ -1 ][ 0 ] in following:
            later, distance, gap = following[ chain[ -1 ][ 0 ] ]
            chain.append( ( later, '%.4f' % distance, str( gap ) ) )
        chains.append( chain )
    chains.sort( key = lambda chain: ( pieces[ chain[ 0 ][ 0 ] ][ 0 ][ 0 ], chain[ 0 ][ 0 ] ) )
    joins, joined_of, table = [], {}, []
    for joined_number, chain in enumerate( chains, start = 1 ):
        images = []
        for order, ( number, distance, gap ) in enumerate( chain, start = 1 ):
            members = pieces[ number ]
            joins.append( [ dataset, str( joined_number ), str( order ), str( number ), str( members[ 0 ][ 0 ] ), str( members[ -1 ][ 0 ] ), str( len( members ) ), distance, gap, 'python_rule' ] )
            joined_of[ number ] = joined_number
            images += [ image for image, _ in members ]
        images.sort()
        gaps = [ b - a - 1 for a, b in zip( images, images[ 1 : ] ) if b - a > 1 ]
        table.append( [ dataset, str( joined_number ), str( len( chain ) ), str( images[ 0 ] ), str( images[ -1 ] ), str( len( images ) ), str( images[ -1 ] - images[ 0 ] + 1 ), str( max( gaps ) if gaps else 0 ) ] )
    depictions = [ [ row[ 'depictions_identifier' ], row[ 'experiment_identifier' ], dataset, row[ 'camera_number' ], row[ 'image_number' ], row[ 'depiction_number' ], row[ 'track_number' ], str( joined_of[ int( row[ 'track_number' ] ) ] ) ] for row in linked ]
    return dataset, joins, depictions, table, len( pieces )


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'config', 'datasets', 'tracks', 'depictions', 'manifest_identifier' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_summary', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    datasets = read_table( arguments.input_datasets )
    images_of = { row[ 'dataset_identifier' ]: int( row[ 'number_of_images_to_segment' ] ) for row in datasets }
    os.makedirs( arguments.output_folder, exist_ok = True )
    summary = []
    jobs = [ ( config, arguments.input_tracks, arguments.input_depictions, arguments.input_manifest_identifier, row[ 'dataset_identifier' ] ) for row in datasets ]
    with concurrent.futures.ProcessPoolExecutor( max_workers = max( 1, int( config.get( 'cores', 4 ) ) ) ) as pool:
        for dataset, joins, depictions, table, piece_count in pool.map( join_dataset, jobs ):
            base = os.path.join( arguments.output_folder, '2-' + arguments.input_manifest_identifier + '-' + dataset )
            with open( base + '-track_joins.tsv', 'w' ) as output_file:
                output_file.write( '\t'.join( [ 'dataset_identifier', 'joined_track_number (within the dataset, from 1 in order of its first image)', 'piece_order (within the joined track)', 'track_number (the piece: phase 4\'s track)',
                                                'piece_first_image', 'piece_last_image', 'piece_images_with_a_depiction', 'join_distance_in_radii (from the end of the previous piece; status_not_applicable for the first)',
                                                'join_gap_in_images (images between the previous piece and this one; status_not_applicable for the first)', 'joined_by (python_rule, person or tool)' ] ) + '\n' +
                                  ''.join( '\t'.join( row ) + '\n' for row in joins ) )
            with open( base + '-depiction_joined_tracks.tsv', 'w' ) as output_file:
                output_file.write( '\t'.join( [ 'depictions_identifier (framework D64)', 'experiment_identifier', 'dataset_identifier', 'camera_number', 'image_number (number of the image in the dataset; for a video, its frame number)',
                                                'depiction_number (as in the depictions of phase 2 step 4)', 'track_number (phase 4\'s track: the piece)', 'joined_track_number' ] ) + '\n' +
                                  ''.join( '\t'.join( row ) + '\n' for row in depictions ) )
            with open( base + '-joined_tracks.tsv', 'w' ) as output_file:
                output_file.write( '\t'.join( [ 'dataset_identifier', 'joined_track_number', 'pieces', 'first_image', 'last_image', 'images_with_a_depiction', 'images_spanned (last minus first plus 1)', 'longest_gap_in_images' ] ) + '\n' +
                                  ''.join( '\t'.join( row ) + '\n' for row in table ) )
            lengths = [ int( row[ 5 ] ) for row in table ]
            images, total = images_of[ dataset ], len( depictions )
            summary.append( [ dataset, str( images ), str( total ), str( piece_count ), str( len( table ) ), str( piece_count - len( table ) ), str( sum( 1 for value in lengths if value >= images / 4 ) ),
                              '%.1f' % ( 100.0 * sum( value for value in lengths if value >= images / 4 ) / total ) if total else '0.0' ] )
            print( dataset + ': ' + ' | '.join( summary[ -1 ][ 1 : ] ), flush = True )
    with open( arguments.output_summary, 'w' ) as output_file:
        output_file.write( '\t'.join( [ 'dataset_identifier', 'images', 'tracked_depictions', 'tracks_of_phase_4 (pieces)', 'joined_tracks', 'joins', 'joined_tracks_over_a_quarter_of_the_images',
                                        'percent_of_depictions_in_joined_tracks_over_a_quarter_of_the_images' ] ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in summary ) )


if __name__ == '__main__':
    main()
