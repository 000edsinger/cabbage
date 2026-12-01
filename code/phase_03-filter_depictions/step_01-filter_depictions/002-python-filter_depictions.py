#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: filter the depictions of every dataset by the rules in the settings: accept or reject each with a reason, give each accepted individual's depiction its content type, and link each tag to the depiction it lies in
# Human: Eric Edsinger
# 2026-12-01: exactly one tag (fewest_tags_on_an_individual, no_tag) and groups rejected unless keep_groups (group_of_individuals) (Eric).

"""
CABBAGE phase 3, step 1, script 002: filter the depictions

For non-programmers: for each dataset, every depiction of phase 2 step 4 gets one row here (framework section 5.5): accepted or
rejected, with the reason; for an accepted depiction of the individual class, what it shows (its content type, framework D26); for a
tag, the depiction it belongs to. Nothing is removed: later phases read only the accepted rows. The rules (Eric, 2026-11-30), image
by image:

  1. Size. The median area of the individual class over the whole recording is the yardstick. A depiction smaller than
     smallest_share_of_median_area of it, or larger than largest_share_of_median_area, is rejected: size_outside_allowed_range.
  2. Groups. A depiction larger than group_above_share_of_median_area of the median is a group (touching individuals drawn as one).
     Any other is an individual.
  3. Tags. A tag belongs to the depiction of the individual class whose outline its center lies inside (Eric: "the tag is within
     the individual ROI"). If it lies inside several, the one with the highest confidence.
  4. Tags on an individual. A depiction of one individual holding more than most_tags_on_an_individual tags is rejected:
     more_than_one_tag (Eric, 2026-11-30); one holding fewer than fewest_tags_on_an_individual, no_tag (Eric, 2026-12-01: "we will
     be filtering for sand dollars with single tags", for high-quality data for the pose tools). A group, if kept, may hold several.
     Unless keep_groups, a group is rejected: group_of_individuals (Eric, 2026-12-01).
  5. A tag inside an accepted depiction is accepted and linked to it; inside a rejected one it is rejected, on_a_rejected_depiction;
     inside none, not_on_an_individual.

Every decision here is made by a rule (decided_by python_rule). The values are lowercase (Eric, 2026-11-30, convention 43) and in
vocabulary/cabbage_terms.tsv. Per dataset this writes the decisions and a table of images with their counts; and one summary.

Usage (normally called by the Snakefile):
    python3 002-python-filter_depictions.py --input_config START_HERE-human_config.yaml --input_datasets <001's table> --input_depictions <step 4's handoff folder>
        --input_manifest_identifier <manifest> --output_folder output/2-output --output_summary output/2-output/2-<manifest>-filter_summary.tsv
"""

import argparse
import concurrent.futures
import os
import statistics

import yaml

DECISION_HEADERS = [
    'depictions_identifier (the set of depictions filtered, framework D64)', 'experiment_identifier', 'dataset_identifier', 'camera_number',
    'image_number (number of the image in the dataset; for a video, its frame number)', 'depiction_number (as in the depictions of phase 2 step 4)', 'class (of the depiction)',
    'decision (accepted or rejected)', 'rejection_reason (status_not_applicable when accepted)', 'content_type (individual or group, for a depiction of the individual class; not_determined if rejected for another reason than being a group; status_not_applicable for a tag)',
    'belongs_to_depiction_number (for a tag: the depiction of the individual class its center lies inside; status_not_applicable otherwise)', 'decided_by (python_rule, person or tool)' ]
IMAGE_HEADERS = [ 'dataset_identifier', 'image_number (number of the image in the dataset; for a video, its frame number)', 'accepted_individuals', 'accepted_groups', 'accepted_tags',
                  'rejected_depictions (of every class)' ]
NOT_APPLICABLE = 'status_not_applicable'


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def inside( x, y, polygon ):
    """Whether a point lies inside a polygon (the even-odd rule)."""
    result = False
    for ( x1, y1 ), ( x2, y2 ) in zip( polygon, polygon[ 1 : ] + polygon[ : 1 ] ):
        if ( y1 > y ) != ( y2 > y ) and x < ( x2 - x1 ) * ( y - y1 ) / ( y2 - y1 ) + x1:
            result = not result
    return result


def filter_dataset( job ):
    """The decisions of one dataset: ( dataset, decision rows, image rows, counts of reasons, median area )."""
    config, folder, manifest, dataset = job
    rules, individual, tag = config[ 'rules' ], str( config[ 'individual_class' ] ), str( config[ 'tag_class' ] )
    base = os.path.join( folder, '4-' + manifest + '-' + dataset )
    depictions = read_table( base + '-depictions.tsv' )
    outlines = { ( row[ 'image_number' ], row[ 'depiction_number' ] ): row[ 'points_in_pixels' ] for row in read_table( base + '-outlines.tsv' ) }
    areas = [ float( row[ 'area_in_pixels' ] ) for row in depictions if row[ 'class' ] == individual ]
    median = statistics.median( areas ) if areas else 0.0
    by_image = {}
    for row in depictions:
        by_image.setdefault( row[ 'image_number' ], [] ).append( row )
    decisions, image_rows, reasons = [], [], {}
    for image in read_table( base + '-images.tsv' ):
        number = image[ 'image_number' ]
        rows = by_image.get( number, [] )
        verdict = {}                                   # depiction_number: [ decision, reason, content type, belongs to ]
        shapes = []
        for row in rows:
            if row[ 'class' ] != individual:
                continue
            share = float( row[ 'area_in_pixels' ] ) / median if median else 0.0
            if share < rules[ 'smallest_share_of_median_area' ] or share > rules[ 'largest_share_of_median_area' ]:
                verdict[ row[ 'depiction_number' ] ] = [ 'rejected', 'size_outside_allowed_range', 'not_determined', NOT_APPLICABLE ]
            else:
                verdict[ row[ 'depiction_number' ] ] = [ 'accepted', NOT_APPLICABLE, 'group' if share > rules[ 'group_above_share_of_median_area' ] else 'individual', NOT_APPLICABLE ]
            text = outlines.get( ( number, row[ 'depiction_number' ] ), 'status_no_outline' )
            if text != 'status_no_outline':
                polygon = [ tuple( float( value ) for value in pair.split( ',' ) ) for pair in text.split( ';' ) ]
                box = ( min( x for x, _ in polygon ), min( y for _, y in polygon ), max( x for x, _ in polygon ), max( y for _, y in polygon ) )
                shapes.append( ( float( row[ 'confidence' ] ), row[ 'depiction_number' ], polygon, box ) )
        shapes.sort( key = lambda shape: -shape[ 0 ] )
        holder = {}
        for row in rows:
            if row[ 'class' ] != tag:
                continue
            x, y = float( row[ 'centroid_x_in_pixels' ] ), float( row[ 'centroid_y_in_pixels' ] )
            holder[ row[ 'depiction_number' ] ] = next( ( depiction for _, depiction, polygon, box in shapes
                                                          if box[ 0 ] <= x <= box[ 2 ] and box[ 1 ] <= y <= box[ 3 ] and inside( x, y, polygon ) ), None )
        tags_on = {}
        for depiction in holder.values():
            if depiction is not None:
                tags_on[ depiction ] = tags_on.get( depiction, 0 ) + 1
        for depiction in list( verdict ):
            count = tags_on.get( depiction, 0 )
            if verdict[ depiction ][ 0 ] != 'accepted':
                continue
            if verdict[ depiction ][ 2 ] == 'group':
                if not rules[ 'keep_groups' ]:
                    verdict[ depiction ] = [ 'rejected', 'group_of_individuals', 'group', NOT_APPLICABLE ]
            elif count > rules[ 'most_tags_on_an_individual' ]:
                verdict[ depiction ] = [ 'rejected', 'more_than_one_tag', 'not_determined', NOT_APPLICABLE ]
            elif count < rules[ 'fewest_tags_on_an_individual' ]:
                verdict[ depiction ] = [ 'rejected', 'no_tag', 'not_determined', NOT_APPLICABLE ]
        for depiction, belongs in holder.items():
            if belongs is None:
                verdict[ depiction ] = [ 'rejected', 'not_on_an_individual', NOT_APPLICABLE, NOT_APPLICABLE ]
            elif verdict[ belongs ][ 0 ] == 'accepted':
                verdict[ depiction ] = [ 'accepted', NOT_APPLICABLE, NOT_APPLICABLE, belongs ]
            else:
                verdict[ depiction ] = [ 'rejected', 'on_a_rejected_depiction', NOT_APPLICABLE, belongs ]
        counts = { 'individual': 0, 'group': 0, 'tag': 0, 'rejected': 0 }
        for row in rows:
            decision, reason, content, belongs = verdict[ row[ 'depiction_number' ] ]
            decisions.append( [ row[ 'depictions_identifier' ], row[ 'experiment_identifier' ], dataset, row[ 'camera_number' ], number, row[ 'depiction_number' ], row[ 'class' ],
                                decision, reason, content, belongs, 'python_rule' ] )
            if decision == 'rejected':
                counts[ 'rejected' ] += 1
                reasons[ reason ] = reasons.get( reason, 0 ) + 1
            elif row[ 'class' ] == tag:
                counts[ 'tag' ] += 1
            else:
                counts[ content ] += 1
        image_rows.append( [ dataset, number, str( counts[ 'individual' ] ), str( counts[ 'group' ] ), str( counts[ 'tag' ] ), str( counts[ 'rejected' ] ) ] )
    return dataset, decisions, image_rows, reasons, median


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'config', 'datasets', 'depictions', 'manifest_identifier' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_summary', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    datasets = [ row[ 'dataset_identifier' ] for row in read_table( arguments.input_datasets ) ]
    os.makedirs( arguments.output_folder, exist_ok = True )
    reason_names = [ 'size_outside_allowed_range', 'group_of_individuals', 'more_than_one_tag', 'no_tag', 'not_on_an_individual', 'on_a_rejected_depiction' ]
    summary = []
    jobs = [ ( config, arguments.input_depictions, arguments.input_manifest_identifier, dataset ) for dataset in datasets ]
    with concurrent.futures.ProcessPoolExecutor( max_workers = max( 1, int( config.get( 'cores', 4 ) ) ) ) as pool:
        for dataset, decisions, image_rows, reasons, median in pool.map( filter_dataset, jobs ):
            base = os.path.join( arguments.output_folder, '2-' + arguments.input_manifest_identifier + '-' + dataset )
            with open( base + '-depiction_filter_decisions.tsv', 'w' ) as output_file:
                output_file.write( '\t'.join( DECISION_HEADERS ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in decisions ) )
            with open( base + '-images.tsv', 'w' ) as output_file:
                output_file.write( '\t'.join( IMAGE_HEADERS ) + '\n' + ''.join( '\t'.join( row ) + '\n' for row in image_rows ) )
            images = len( image_rows ) or 1
            summary.append( [ dataset, str( len( image_rows ) ), str( len( decisions ) ), '%.0f' % median ] +
                            [ '%.2f' % ( sum( int( row[ k ] ) for row in image_rows ) / images ) for k in ( 2, 3, 4 ) ] +
                            [ str( reasons.get( name, 0 ) ) for name in reason_names ] )
            print( dataset + ': ' + ' | '.join( summary[ -1 ][ 1 : ] ), flush = True )
    with open( arguments.output_summary, 'w' ) as output_file:
        output_file.write( '\t'.join( [ 'dataset_identifier', 'images', 'depictions', 'median_individual_area_in_pixels (the yardstick of the size rules)', 'mean_accepted_individuals_per_image',
                                        'mean_accepted_groups_per_image', 'mean_accepted_tags_per_image' ] + [ 'rejected_' + name for name in reason_names ] ) + '\n' +
                           ''.join( '\t'.join( row ) + '\n' for row in summary ) )


if __name__ == '__main__':
    main()
