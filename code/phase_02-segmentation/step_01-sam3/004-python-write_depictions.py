#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: check that every image has its results, and write the depictions table and the masks table of every dataset
# Human: Eric Edsinger
# 2026-11-25: crops: where each depiction was found, and a table of the crops (Eric, 2026-11-25).

"""
CABBAGE phase 2, step 1, script 004: write the depictions and the masks

For non-programmers: the results came back as one line of text per image. This checks that every image that was to be segmented
has exactly one line, of the expected size, and writes three tables per dataset: the depictions (one row per object found, framework
section 5.4) and their masks (one row each, as COCO run-length encoding, which most tools can read). Nothing is judged or left out.
The third has one row per image, with its brightness and its number of depictions, so that an image in which nothing was found is
there too. With crops, a fourth has one row per crop, and each depiction says whether it was found in the whole image or in a crop: the
same object is then there more than once, and the filter phase decides what to use. The tables are all lowercase and have no empty cell (Eric, 2026-11-24).

Usage (normally called by the Snakefile):
    python3 004-python-write_depictions.py --input_config START_HERE-human_config.yaml --input_datasets <1-...-datasets_to_segment.tsv> \
        --input_images <1-...-images_to_segment.tsv> --input_results output/2-output/2-<manifest>-results --input_manifest_identifier <manifest> --output_folder output/4-output
"""

import argparse
import json
import os
import sys

import yaml

HEADERS = [
    'experiment_identifier (identifier of the experiment)',
    'dataset_identifier (identifier of the dataset)',
    'camera_number (number of the camera)',
    'image_number (number of the image in the dataset; for a video, its frame number)',
    'depiction_number (number of the depiction within the image, counting from 1 across all prompts)',
    'centroid_x_in_pixels (horizontal position of the mask centroid, from the left edge of the image as shown)',
    'centroid_y_in_pixels (vertical position of the mask centroid, from the top edge of the image as shown)',
    'area_in_pixels (number of pixels in the mask)',
    'outline_file_path (table of the masks, in the same folder; the row with the same image_number and depiction_number)',
    'segmentation_confidence_score (SAM 3 score for this depiction, 0 to 1)',
    'segmentation_tool_name (tool that made the depiction)',
    'segmentation_tool_version (version of that tool)',
    'content_type (what the depiction shows; status_to_be_determined until the filter phase)',
    'text_prompt (the text prompt that found this depiction)',
    'box_left_in_pixels (left edge of the SAM 3 bounding box; of the mask, for one found in a crop)',
    'box_top_in_pixels (top edge of the SAM 3 bounding box)',
    'box_right_in_pixels (right edge of the SAM 3 bounding box)',
    'box_bottom_in_pixels (bottom edge of the SAM 3 bounding box)',
    'found_in (whole_image or crop)',
    'crop_number (row of the crops table, for one found in a crop)',
    'overlap_with_the_find_cropped (for one found in a crop: the pixels in both masks over the pixels in either, 0 to 1)',
    'reaches_crop_edge (yes or no, for one found in a crop: it may go on outside the crop)',
]
CROP_HEADERS = [ 'image_number (number of the image in the dataset)', 'crop_number (number of the crop within the image)', 'crops_setting (its place in the list of crops in the configuration, counting from 1)',
                 'around_depiction_number (the depiction, found in the whole image, that was cropped)', 'crop_left_in_pixels (left edge of the crop in the whole image)', 'crop_top_in_pixels (top edge of the crop in the whole image)', 'crop_size_in_pixels (side of the crop, a square, in pixels of the whole image)' ]
MASK_HEADERS = [ 'image_number (number of the image in the dataset)', 'depiction_number (number of the depiction within the image)', 'image_width_in_pixels', 'image_height_in_pixels',
                 'mask_run_lengths (the mask as COCO run-length encoding, compressed: column by column from the top left, starting with the pixels outside)' ]

IMAGE_HEADERS = [ 'experiment_identifier (identifier of the experiment)', 'dataset_identifier (identifier of the dataset)', 'camera_number (number of the camera)', 'image_number (number of the image in the dataset; for a video, its frame number)',
                  'image_brightness (average gray value of all its pixels, 0 is black and 255 is white)', 'number_of_depictions (of all prompts, found in the whole image)', 'number_of_crops' ]


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def main():
    parser = argparse.ArgumentParser( description = 'Write the depictions and the masks' )
    for name in ( 'config', 'datasets', 'images', 'results', 'manifest_identifier' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config, 'r' ) as input_file:
        config = yaml.safe_load( input_file )
    datasets, wanted = read_table( arguments.input_datasets ), {}
    for row in read_table( arguments.input_images ):
        wanted.setdefault( row[ 'dataset_identifier' ], [] ).append( int( row[ 'image_number' ] ) )

    problems, contents = [], {}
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
                    version = content[ 'info' ][ 'sam3' ]
                    if content[ 'info' ][ 'prompts' ] != config[ 'segmentation' ][ 'text_prompts' ] or content[ 'info' ][ 'threshold' ] != float( config[ 'segmentation' ][ 'confidence_threshold' ] ) or content[ 'info' ].get( 'crops', [] ) != ( config.get( 'crops' ) or [] ):
                        problems.append( identifier + ': its results were made with other prompts, crops or another threshold.' )
                else:
                    if content[ 'image' ] in found:
                        problems.append( identifier + ': image ' + str( content[ 'image' ] ) + ' has more than one line of results.' )
                    if ( str( content[ 'width' ] ), str( content[ 'height' ] ) ) != ( row[ 'width_in_pixels' ], row[ 'height_in_pixels' ] ):
                        problems.append( identifier + ': image ' + str( content[ 'image' ] ) + ' had another size.' )
                    found[ content[ 'image' ] ] = content
        missing = [ number for number in wanted[ identifier ] if number not in found ]
        extra = [ number for number in found if number not in set( wanted[ identifier ] ) ]
        if missing:
            problems.append( identifier + ': ' + str( len( missing ) ) + ' images have no results, for example ' + str( missing[ 0 ] ) + '.' )
        if extra:
            problems.append( identifier + ': ' + str( len( extra ) ) + ' images have results and were not to be segmented, for example ' + str( extra[ 0 ] ) + '.' )
        contents[ identifier ] = ( found, version )
    if problems:
        stop( problems[ : 30 ] )

    os.makedirs( arguments.output_folder, exist_ok = True )
    total = 0
    for row in datasets:
        identifier = row[ 'dataset_identifier' ]
        found, version = contents[ identifier ]
        base = '4-' + arguments.input_manifest_identifier + '-' + identifier
        with open( os.path.join( arguments.output_folder, base + '-depictions.tsv' ), 'w' ) as output_file, open( os.path.join( arguments.output_folder, base + '-masks.tsv' ), 'w' ) as masks_file, open( os.path.join( arguments.output_folder, base + '-images.tsv' ), 'w' ) as images_file, open( os.path.join( arguments.output_folder, base + '-crops.tsv' ), 'w' ) as crops_file:
            images_file.write( '\t'.join( IMAGE_HEADERS ) + '\n' )
            output_file.write( '\t'.join( HEADERS ) + '\n' )
            masks_file.write( '\t'.join( MASK_HEADERS ) + '\n' )
            crops_file.write( '\t'.join( CROP_HEADERS ) + '\n' )
            for number in wanted[ identifier ]:
                images_file.write( '\t'.join( [ str( config[ 'experiment_identifier' ] ), identifier, row[ 'camera_number' ], str( number ), '%.3f' % found[ number ][ 'brightness' ], str( sum( 1 for depiction in found[ number ][ 'depictions' ] if not depiction[ 'crop' ] ) ), str( len( found[ number ][ 'crops' ] ) ) ] ) + '\n' )
                for crop in found[ number ][ 'crops' ]:
                    crops_file.write( '\t'.join( [ str( number ), str( crop[ 'number' ] ), str( crop[ 'setting' ] ), str( crop[ 'around' ] ), str( crop[ 'left' ] ), str( crop[ 'top' ] ), str( crop[ 'size' ] ) ] ) + '\n' )
                for depiction_number, depiction in enumerate( found[ number ][ 'depictions' ], start = 1 ):
                    output_file.write( '\t'.join( [
                        str( config[ 'experiment_identifier' ] ), identifier, row[ 'camera_number' ], str( number ), str( depiction_number ), '%.2f' % depiction[ 'x' ], '%.2f' % depiction[ 'y' ], str( depiction[ 'area' ] ),
                        base + '-masks.tsv', '%.5f' % depiction[ 'score' ], 'SAM 3 image model', version, 'status_to_be_determined', depiction[ 'prompt' ] ] + [ '%.2f' % value for value in depiction[ 'box' ] ] +
                        ( [ 'crop', str( depiction[ 'crop' ] ), '%.4f' % depiction[ 'overlap' ], 'yes' if depiction[ 'edge' ] else 'no' ] if depiction[ 'crop' ] else [ 'whole_image' ] + [ 'status_not_applicable' ] * 3 ) ) + '\n' )
                    masks_file.write( '\t'.join( [ str( number ), str( depiction_number ), str( found[ number ][ 'width' ] ), str( found[ number ][ 'height' ] ), depiction[ 'counts' ] ] ) + '\n' )
                    total += 1
    print( 'Wrote ' + str( total ) + ' depictions of ' + str( len( datasets ) ) + ' datasets' )


if __name__ == '__main__':
    main()
