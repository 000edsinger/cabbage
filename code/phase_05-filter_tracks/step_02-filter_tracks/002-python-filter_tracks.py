#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 December 1 | Purpose: filter the joined tracks of every dataset by the rules in the settings: accept or reject each, with a reason
# Human: Eric Edsinger

"""
CABBAGE phase 5, step 2, script 002: filter the tracks

For non-programmers: every joined track of phase 5 step 1 gets one row here (framework section 5.5): accepted or rejected, with the
reason, and who decided (python_rule). For now there is one rule (Eric, 2026-12-01): a joined track with depictions in fewer images
than shortest_track_in_images is rejected, track_shorter_than_allowed. Nothing is removed: later phases read only accepted tracks. The
values are lowercase and in vocabulary/cabbage_terms.tsv.

Per dataset this writes the decisions about the joined tracks, and the depictions of the accepted tracks (each with its joined track),
which is what later phases, such as pose, start from; and one summary.

Usage (normally called by the Snakefile):
    python3 002-python-filter_tracks.py --input_config START_HERE-human_config.yaml --input_datasets <001's table> --input_joins <phase 5 step 1's handoff folder>
        --input_manifest_identifier <manifest> --output_folder output/2-output --output_summary <table>
"""

import argparse
import os

import yaml


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'config', 'datasets', 'joins', 'manifest_identifier' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_summary', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    shortest = int( config[ 'rules' ][ 'shortest_track_in_images' ] )
    manifest = arguments.input_manifest_identifier
    os.makedirs( arguments.output_folder, exist_ok = True )
    summary = []
    for dataset in read_table( arguments.input_datasets ):
        identifier = dataset[ 'dataset_identifier' ]
        source = os.path.join( arguments.input_joins, '2-' + manifest + '-' + identifier )
        tracks = read_table( source + '-joined_tracks.tsv' )
        decisions, accepted = [], set()
        for track in tracks:
            if int( track[ 'images_with_a_depiction' ] ) < shortest:
                decisions.append( [ identifier, track[ 'joined_track_number' ], track[ 'first_image' ], track[ 'last_image' ], track[ 'images_with_a_depiction' ], 'rejected', 'track_shorter_than_allowed', 'python_rule' ] )
            else:
                decisions.append( [ identifier, track[ 'joined_track_number' ], track[ 'first_image' ], track[ 'last_image' ], track[ 'images_with_a_depiction' ], 'accepted', 'status_not_applicable', 'python_rule' ] )
                accepted.add( track[ 'joined_track_number' ] )
        base = os.path.join( arguments.output_folder, '2-' + manifest + '-' + identifier )
        with open( base + '-track_filter_decisions.tsv', 'w' ) as output_file:
            output_file.write( '\t'.join( [ 'dataset_identifier', 'joined_track_number', 'first_image', 'last_image', 'images_with_a_depiction', 'decision (accepted or rejected)',
                                            'rejection_reason (status_not_applicable when accepted)', 'decided_by (python_rule, person or tool)' ] ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in decisions ) )
        kept = 0
        with open( source + '-depiction_joined_tracks.tsv' ) as input_file, open( base + '-accepted_track_depictions.tsv', 'w' ) as output_file:
            output_file.write( input_file.readline() )
            for line in input_file:
                if line.rstrip( '\n' ).split( '\t' )[ 7 ] in accepted:
                    output_file.write( line )
                    kept += 1
        with open( source + '-depiction_joined_tracks.tsv' ) as input_file:
            total = sum( 1 for _ in input_file ) - 1
        summary.append( [ identifier, dataset[ 'number_of_images_to_segment' ], str( len( tracks ) ), str( len( accepted ) ), str( len( tracks ) - len( accepted ) ), str( total ), str( kept ),
                          '%.1f' % ( 100.0 * kept / total ) if total else '0.0', '%.2f' % ( kept / int( dataset[ 'number_of_images_to_segment' ] ) ) if int( dataset[ 'number_of_images_to_segment' ] ) else '0.00' ] )
        print( identifier + ': ' + ' | '.join( summary[ -1 ][ 1 : ] ), flush = True )
    with open( arguments.output_summary, 'w' ) as output_file:
        output_file.write( '\t'.join( [ 'dataset_identifier', 'images', 'joined_tracks', 'accepted_tracks', 'rejected_track_shorter_than_allowed', 'tracked_depictions', 'depictions_in_accepted_tracks',
                                        'percent_of_depictions_kept', 'mean_depictions_in_accepted_tracks_per_image' ] ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in summary ) )


if __name__ == '__main__':
    main()
