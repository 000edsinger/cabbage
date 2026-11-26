#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: check the configuration, read phase 1's prepared datasets, and list the images and frames to segment
# Human: Eric Edsinger
# 2026-11-26: the human's approvals (sending the images; the final test) are the run's own, in human_approvals.tsv, checked by code/cabbage_RUN_tools/RUN-record_human_approval.sh --check, not settings (Eric, 2026-11-25).

"""
CABBAGE phase 2, step 1, script 001: list the images to segment

For non-programmers: before anything is sent anywhere, this checks every setting, reads the table of the datasets that phase 1
step 4 prepared, and lists the images (or the frames, for a video) of their usable parts. It checks that each prepared file is
the one step 4 made (its checksum). Every problem is listed at once. The images are all of the usable part, a number of them evenly
spread, or those the human lists by number (for example images chosen for labeling: by light, or within validation stretches;
Eric, 2026-11-25). Listed numbers are in the configuration, so they are part of the run's settings and its log.

Images of more than 8 bits a value (as many microscopes make) are a problem for now: how they are scaled to 8 bits, which SAM 3
needs, changes the results, so it is to be a setting the human chooses (Eric, 2026-11-24). A video of more than 8 bits is read
in 8 bits by ffmpeg in the usual way.

Test recordings (data_split in the manifest) are refused until the human says that this run is the final test (Eric, 2026-11-25):
a recording used to choose a prompt or a threshold, or to train on, can't test that choice. The human's approvals, of sending the
images and of the final test, are the run's own (human_approvals.tsv), checked here against the session's transcript
(code/cabbage_RUN_tools/RUN-record_human_approval.sh --check); they are not settings (Eric, 2026-11-25).

The tables written here are all lowercase and have no empty cell: where there is no value, a status_ term says why (Eric, 2026-11-24).

Usage (normally called by the Snakefile):
    python3 001-python-list_images_to_segment.py --input_project_root ../../../.. --input_config START_HERE-human_config.yaml \
        --output_datasets output/1-output/1-<manifest>-datasets_to_segment.tsv --output_images output/1-output/1-<manifest>-images_to_segment.tsv
"""

import argparse
import concurrent.futures
import hashlib
import os
import re
import struct
import subprocess
import sys
import warnings

from PIL import Image
import yaml

HANDOFF = os.path.join( 'analysis', 'phase_01-human_input', 'output_to_input', 'step_04-prepare_datasets' )
NAME_PATTERN = re.compile( r'^[A-Za-z0-9_.]+$' )
NOT_SET = 'SET_BEFORE_RUNNING'
LOCATION_TAGS = [ '-a', '-G1', '-s', '-GPS:all', '-XMP:GPS*', '-Keys:GPSCoordinates', '-ItemList:GPSCoordinates', '-UserData:GPSCoordinates', '-QuickTime:GPSCoordinates', '-LocationInformation' ]


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def checksum_of_file( path ):
    digest = hashlib.sha256()
    with open( path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( 1048576 ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def evenly_spread( first, last, count ):
    number = last - first + 1
    if number <= count:
        return list( range( first, last + 1 ) )
    return [ first + round( position * ( number - 1 ) / ( count - 1 ) ) for position in range( count ) ] if count > 1 else [ first ]


def value_or_status( value ):
    """A value of the manifest; an empty cell, which the human may fill in later, is to be determined."""
    return value or 'status_to_be_determined'


def more_than_8_bits( path ):
    with open( path, 'rb' ) as input_file:
        start = input_file.read( 26 )
    if start[ : 8 ] == b'\x89PNG\r\n\x1a\n':
        return start[ 24 ] > 8
    if start[ : 4 ] in ( b'II*\0', b'MM\0*', b'II+\0', b'MM\0+' ):
        with warnings.catch_warnings(), Image.open( path ) as image:
            warnings.simplefilter( 'ignore' )
            return max( image.tag_v2.get( 258, ( 1, ) ) ) > 8
    return False


def whole_number( value ):
    return isinstance( value, int ) and not isinstance( value, bool ) and value >= 1


def approval_of( project_root, run_folder, approval ):
    """Whether the run has the human's approval, checked against the session's transcript: ( exit code, what the check said )."""
    result = subprocess.run( [ 'bash', os.path.join( project_root, 'code', 'cabbage_RUN_tools', 'RUN-record_human_approval.sh' ), '--check', run_folder, approval ],
                             capture_output = True, text = True )
    said = ( result.stdout.strip() or ' '.join( line.replace( 'ERROR: ', '' ) for line in result.stderr.strip().splitlines()[ : 1 ] ) )
    return result.returncode, said


def main():
    parser = argparse.ArgumentParser( description = 'List the images to segment' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_config', required = True )
    parser.add_argument( '--output_datasets', required = True )
    parser.add_argument( '--output_images', required = True )
    arguments = parser.parse_args()
    project_root = os.path.abspath( arguments.input_project_root )
    problems = []
    with open( arguments.input_config, 'r' ) as input_file:
        text = input_file.read()
    config = yaml.safe_load( text )

    # --- Settings ---
    if re.search( r'\bhf_[A-Za-z0-9]{20,}', text ):
        stop( [ 'The configuration seems to contain a Hugging Face token. Remove it: the token is entered only on the GPU machine (hf auth login).' ] )
    manifest = str( config[ 'datasets' ][ 0 ][ 'dataset_identifier' ] )
    experiment = str( config.get( 'experiment_identifier', '' ) )
    if experiment == NOT_SET or not NAME_PATTERN.match( experiment ):
        problems.append( 'experiment_identifier is not set, or has characters other than letters, numbers, "_" and ".".' )
    segmentation = config.get( 'segmentation' ) or {}
    prompts, threshold = segmentation.get( 'text_prompts' ) or [], segmentation.get( 'confidence_threshold' )
    if not prompts or not all( isinstance( prompt, str ) and prompt.strip() and '\t' not in prompt for prompt in prompts ) or len( set( prompts ) ) != len( prompts ):
        problems.append( 'segmentation: text_prompts lists one or more prompts, each once, none empty.' )
    if not isinstance( threshold, ( int, float ) ) or not 0 < threshold < 1:
        problems.append( 'segmentation: confidence_threshold is a number between 0 and 1.' )
    for number, setting in enumerate( config.get( 'crops' ) or [], start = 1 ):
        setting, name = setting if isinstance( setting, dict ) else {}, 'crops, number ' + str( number ) + ': '
        crop_prompts = setting.get( 'text_prompts' ) or []
        if setting.get( 'around' ) not in prompts:
            problems.append( name + 'around is one of the text_prompts of segmentation.' )
        if not crop_prompts or not all( isinstance( prompt, str ) and prompt.strip() and '\t' not in prompt for prompt in crop_prompts ) or len( set( crop_prompts ) ) != len( crop_prompts ):
            problems.append( name + 'text_prompts lists one or more prompts, each once, none empty.' )
        for key in ( 'lowest_score', 'confidence_threshold' ):
            if not isinstance( setting.get( key ), ( int, float ) ) or isinstance( setting.get( key ), bool ) or not 0 < setting[ key ] < 1:
                problems.append( name + key + ' is a number between 0 and 1.' )
        if not whole_number( setting.get( 'smallest_size_in_pixels' ) ) or not whole_number( setting.get( 'margin_in_pixels' ) ):
            problems.append( name + 'smallest_size_in_pixels and margin_in_pixels are whole numbers.' )
        unknown = sorted( str( key ) for key in setting if key not in ( 'around', 'lowest_score', 'smallest_size_in_pixels', 'margin_in_pixels', 'text_prompts', 'confidence_threshold' ) )
        if unknown:
            problems.append( name + 'not a setting of crops: ' + ', '.join( unknown ) + '.' )
    images = config.get( 'images' ) or {}
    listed = images.get( 'listed' ) if images.get( 'choose' ) == 'listed' else None
    if images.get( 'choose' ) not in ( 'all', 'evenly_spread', 'listed' ) or ( images.get( 'choose' ) == 'evenly_spread' and not whole_number( images.get( 'number_per_dataset' ) ) ):
        problems.append( 'images: choose is all, evenly_spread with number_per_dataset (a whole number), or listed with the image numbers of each dataset.' )
    elif listed is not None and ( not isinstance( listed, dict ) or not listed or not all( isinstance( numbers, list ) and numbers and all( whole_number( number ) for number in numbers ) for numbers in listed.values() ) ):
        problems.append( 'images: listed gives, for each dataset to segment, a list of its image numbers (whole numbers, 1 or more), for example   listed: { cabbage_outside_data_0000000004: [ 12, 340, 1001 ] }' )
        listed = None
    overlays = config.get( 'overlays' ) or {}
    if not whole_number( overlays.get( 'number_per_dataset' ) ) or not whole_number( overlays.get( 'width_in_pixels' ) ):
        problems.append( 'overlays: number_per_dataset and width_in_pixels are whole numbers.' )
    if not os.path.isfile( os.path.expanduser( str( config.get( 'private_key_file', '' ) ) ) ):
        problems.append( 'private_key_file is not on this machine: ' + str( config.get( 'private_key_file', '' ) ) )
    run_folder = os.path.dirname( os.path.abspath( arguments.input_config ) )
    for old_name in ( 'human_approved_upload', 'final_test_approved_by_the_human' ):
        if old_name in config:
            problems.append( old_name + ' is no longer a setting: the human\'s approvals are recorded for the run with code/cabbage_RUN_tools/RUN-record_human_approval.sh.' )
    upload = approval_of( project_root, run_folder, 'upload_to_rented_machines' )
    if upload[ 0 ] != 0:
        problems.append( 'The human has not approved sending these unpublished images to the rented machines (convention 26): ' + upload[ 1 ] )

    # --- The prepared datasets (phase 1 step 4's handoff) ---
    folder = os.path.join( project_root, HANDOFF, manifest )
    datasets_path = os.path.join( folder, '4-' + manifest + '-prepared_datasets.tsv' )
    files_path = os.path.join( folder, '3-' + manifest + '-prepared_files.tsv' )
    copies = os.path.join( HANDOFF, manifest, '3-' + manifest + '-prepared_datasets' )
    if not os.path.isfile( datasets_path ) or not os.path.isfile( files_path ):
        stop( [ 'Phase 1 step 4 has prepared no datasets of ' + manifest + ' (its handoff is not there): run it first.' ] + problems )
    rows = read_table( datasets_path )
    which = config.get( 'which_datasets', 'all' )
    splits = { row[ 'Manifest_data_split' ] for row in rows }
    if which in ( 'train', 'validation', 'test', 'none' ):
        rows = [ row for row in rows if row[ 'Manifest_data_split' ] == which ]
        if not rows:
            problems.append( 'which_datasets is ' + which + ', and no prepared dataset has that data_split in the manifest.' )
    elif which != 'all':
        wanted = [ str( identifier ) for identifier in which ] if isinstance( which, list ) else []
        unknown = [ identifier for identifier in wanted if identifier not in [ row[ 'Dataset_Identifier' ] for row in rows ] ]
        if not wanted or unknown:
            problems.append( 'which_datasets is train, validation, test, none, all, or a list of prepared datasets' + ( '; not prepared: ' + ', '.join( unknown ) if unknown else '' ) + '.' )
        rows = [ row for row in rows if row[ 'Dataset_Identifier' ] in wanted ]
    if '' in splits and len( splits ) > 1:
        problems.append( 'data_split is filled in for some datasets of the manifest and empty for others: fill in all of them, or none.' )
    test_rows = [ row for row in rows if row[ 'Manifest_data_split' ] == 'test' ]
    if test_rows and approval_of( project_root, run_folder, 'final_test' )[ 0 ] != 0:
        problems.append( 'TEST recordings are chosen, and the human has not said that this run is the final test (its final_test approval). They are kept untouched until the final test: ' + ', '.join( row[ 'Manifest_Added_File_Name' ] for row in test_rows ) )
    if listed is not None:
        listed = { str( identifier ): numbers for identifier, numbers in listed.items() }
        chosen_names = [ row[ 'Dataset_Identifier' ] for row in rows ]
        for identifier in sorted( set( listed ) - set( chosen_names ) ):
            problems.append( 'images: listed names ' + identifier + ', which is not among the datasets chosen by which_datasets.' )
        for row in rows:
            numbers, first, last = listed.get( row[ 'Dataset_Identifier' ] ), int( row[ 'First_Image' ] ), int( row[ 'Last_Image' ] )
            if numbers is None:
                problems.append( 'images: listed has no image numbers for ' + row[ 'Dataset_Identifier' ] + ', which which_datasets chooses.' )
                continue
            outside = sorted( { number for number in numbers if not first <= number <= last } )
            twice = sorted( { number for number in numbers if numbers.count( number ) > 1 } )
            if outside:
                problems.append( 'images: listed, ' + row[ 'Dataset_Identifier' ] + ': outside its usable part (' + str( first ) + ' to ' + str( last ) + '): ' + ', '.join( str( number ) for number in outside[ : 20 ] ) )
            if twice:
                problems.append( 'images: listed, ' + row[ 'Dataset_Identifier' ] + ': listed more than once: ' + ', '.join( str( number ) for number in twice[ : 20 ] ) )
    if problems:
        stop( [ str( len( problems ) ) + ( ' problem:' if len( problems ) == 1 else ' problems:' ) ] + problems )

    # --- Every image to segment, and its file ---
    prepared = {}
    for row in read_table( files_path ):
        prepared.setdefault( row[ 'Dataset_Identifier' ], [] ).append( row )
    chosen = {}
    for row in rows:
        first, last = int( row[ 'First_Image' ] ), int( row[ 'Last_Image' ] )
        if images[ 'choose' ] == 'listed':
            numbers = sorted( listed[ row[ 'Dataset_Identifier' ] ] )
        else:
            numbers = list( range( first, last + 1 ) ) if images[ 'choose' ] == 'all' else evenly_spread( first, last, images[ 'number_per_dataset' ] )
        entries = prepared[ row[ 'Dataset_Identifier' ] ]
        chosen[ row[ 'Dataset_Identifier' ] ] = [ ( number, entries[ number - 1 ] if row[ 'Dataset_Kind' ] == 'Image_Set' else entries[ 0 ] ) for number in numbers ]
    needed = { entry[ 'Prepared_Path' ]: entry for pairs in chosen.values() for _, entry in pairs }

    def problem_with( entry ):
        path = os.path.join( project_root, copies, entry[ 'Prepared_Path' ] )
        if not os.path.isfile( path ):
            return entry[ 'Prepared_Path' ] + ' is missing.'
        if checksum_of_file( path ) != entry[ 'Prepared_Checksum' ]:
            return entry[ 'Prepared_Path' ] + ' is not the file step 4 made (its checksum differs).'
        if entry[ 'Kind' ] != 'Video':
            try:
                if more_than_8_bits( path ):
                    return entry[ 'Prepared_Path' ] + ' has more than 8 bits a value. How it is scaled for SAM 3 changes the results, and there is no setting for it yet.'
            except ( OSError, ValueError, SyntaxError, IndexError, struct.error ) as problem:
                return entry[ 'Prepared_Path' ] + ' cannot be read: ' + str( problem )
        if entry[ 'Kind' ] == 'Video':
            result = subprocess.run( [ 'exiftool' ] + LOCATION_TAGS + [ path ], capture_output = True, text = True )
            if result.returncode != 0 or result.stdout.strip():
                return entry[ 'Prepared_Path' ] + ' holds the location where it was recorded (or it cannot be checked), so it is not sent. For the human to decide.'
        return ''
    with concurrent.futures.ThreadPoolExecutor( max_workers = max( 1, int( config.get( 'cores', 4 ) ) ) ) as pool:
        problems = [ problem for problem in pool.map( problem_with, needed.values() ) if problem ]
    if problems:
        stop( [ str( len( problems ) ) + ' of the prepared files have a problem:' ] + problems[ : 30 ] )

    os.makedirs( os.path.dirname( arguments.output_datasets ) or '.', exist_ok = True )
    with open( arguments.output_datasets, 'w' ) as output_file:
        output_file.write( '\t'.join( [
            'dataset_identifier', 'added_file_name (the name the human knows)', 'dataset_kind (image_set, video or image)', 'number_of_images_to_segment', 'first_image (of those to segment)', 'last_image (of those to segment)',
            'width_in_pixels (as shown, turned)', 'height_in_pixels (as shown, turned)', 'camera_number (from the manifest)', 'expected_individuals (number of individuals, from the manifest)',
            'interval_between_images_in_seconds (from the manifest)', 'interval_status (from the manifest)', 'data_quality (from the manifest)', 'data_split (from the manifest)', 'individuals_set (from the manifest)' ] ) + '\n' )
        for row in rows:
            pairs = chosen[ row[ 'Dataset_Identifier' ] ]
            output_file.write( '\t'.join( [ row[ 'Dataset_Identifier' ], row[ 'Manifest_Added_File_Name' ], row[ 'Dataset_Kind' ].lower(), str( len( pairs ) ), str( pairs[ 0 ][ 0 ] ), str( pairs[ -1 ][ 0 ] ),
                                            row[ 'Width_In_Pixels_As_Shown' ], row[ 'Height_In_Pixels_As_Shown' ], value_or_status( row[ 'Manifest_Camera_Number' ] ), value_or_status( row[ 'Manifest_Number_Of_Individuals' ] ),
                                            value_or_status( row[ 'Manifest_Interval_Between_Images_In_Seconds' ] ), value_or_status( row[ 'Manifest_Interval_Status' ] ).lower(), value_or_status( row[ 'Manifest_Data_Quality' ] ).lower(),
                                            value_or_status( row[ 'Manifest_data_split' ] ), value_or_status( row[ 'Manifest_individuals_set' ] ) ] ) + '\n' )
    with open( arguments.output_images, 'w' ) as output_file:
        output_file.write( '\t'.join( [ 'dataset_identifier', 'image_number (of the dataset; for a video, its frame number)', 'prepared_file (relative to the project root; for a video, the whole video)' ] ) + '\n' )
        for row in rows:
            for number, entry in chosen[ row[ 'Dataset_Identifier' ] ]:
                output_file.write( '\t'.join( [ row[ 'Dataset_Identifier' ], str( number ), os.path.join( copies, entry[ 'Prepared_Path' ] ) ] ) + '\n' )
    print( str( sum( len( pairs ) for pairs in chosen.values() ) ) + ' images of ' + str( len( rows ) ) + ' datasets to segment' )


if __name__ == '__main__':
    main()
