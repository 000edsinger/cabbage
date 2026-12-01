#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 25 | Purpose: check a table of human depictions (phase 2 step 2): every class known and every depiction complete, every outline inside its image, every image of a prepared training recording
# Human: Eric Edsinger
# 2026-11-30: the human's labels are human depictions (Eric, 2026-11-27, framework D64): the table's columns, its name, the word.

"""
CABBAGE phase 2, step 2, script 001: check the human depictions

For non-programmers: the outlines a person draws or corrects are human depictions (framework D64). Before a table of them is added, and again when the step runs, this checks it and lists every problem at
once: the columns, no empty cell, each class one of the classes, or none for an image that shows nothing (an outline still marked to fix, or a point not yet drawn, is a
problem), each outline a polygon of 3 points or more inside its image, each image of a dataset that phase 1 step 4 prepared, inside
its usable part and of its size, and for training or validation only. Human depictions of a test recording may be added (they are made
without seeing any model's outlines, and kept apart), but a run refuses them until the human has approved that it is the final
test: the run's final_test approval, recorded with RUN-record_human_approval.sh (convention 44; Eric, 2026-11-25).

Usage:
    python3 001-python-check_human_depictions.py --input_human_depictions <table> --input_project_root <project>      (the add tool's check; any prepared manifest)
    python3 001-python-check_human_depictions.py --input_human_depictions <table> --input_project_root <project> --input_config START_HERE-human_config.yaml --output_images <table>
        (in a run folder: its final_test approval is checked if there are human depictions of test recordings)
"""

import argparse
import glob
import os
import subprocess
import sys

import yaml

HANDOFF = os.path.join( 'analysis', 'phase_01-human_input', 'output_to_input', 'step_04-prepare_datasets' )
COLUMNS = [ 'depiction_name', 'dataset_identifier', 'image_number', 'image_use', 'class', 'shape_type', 'points_in_pixels', 'description', 'image_width_in_pixels', 'image_height_in_pixels', 'drawn_by', 'source_file' ]
NOTHING = 'none'      # an image that shows nothing: a value, not a status_ term (convention 43)


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return names, [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]


def prepared_datasets( project_root, manifest = None ):
    """{ dataset identifier: its row in a prepared_datasets table, with the manifest }"""
    found = {}
    for path in sorted( glob.glob( os.path.join( project_root, HANDOFF, manifest or '*', '4-*-prepared_datasets.tsv' ) ) ):
        names, rows = read_table( path )
        for row in rows:
            row = dict( zip( names, row ) )
            row[ 'manifest' ] = os.path.basename( os.path.dirname( path ) )
            found.setdefault( row[ 'Dataset_Identifier' ], row )
    return found


def check( depictions_path, project_root, manifest = None, classes = ( 'animal', 'tag' ), approved = False ):
    """( problems, rows as dictionaries, { ( dataset, image ): its row of prepared_datasets } )"""
    problems = []
    names, rows = read_table( depictions_path )
    if names != COLUMNS:
        return [ 'The columns are not those of a table of human depictions (000-python-make_human_depictions_table.py writes them): ' + ', '.join( names ) ], [], {}
    prepared = prepared_datasets( project_root, manifest )
    if not prepared:
        return [ 'No prepared datasets were found' + ( ' of ' + manifest if manifest else '' ) + ': phase 1 step 4 runs first.' ], [], {}
    records, images, seen = [], {}, set()
    leftover, outside, unprepared, tests = {}, [], set(), set()
    for line_number, values in enumerate( rows, start = 2 ):
        if len( values ) != len( COLUMNS ) or any( not value.strip() for value in values ):
            problems.append( 'line %d: %d cells, or an empty one (every cell has a value or a status_ term).' % ( line_number, len( values ) ) )
            continue
        row = dict( zip( COLUMNS, values ) )
        if row[ 'depiction_name' ] in seen:
            problems.append( 'line %d: the depiction_name %s is there twice.' % ( line_number, row[ 'depiction_name' ] ) )
        seen.add( row[ 'depiction_name' ] )
        dataset = row[ 'dataset_identifier' ]
        try:
            number, width, height = int( row[ 'image_number' ] ), int( row[ 'image_width_in_pixels' ] ), int( row[ 'image_height_in_pixels' ] )
        except ValueError:
            problems.append( 'line %d: image_number, image_width_in_pixels and image_height_in_pixels are whole numbers.' % line_number )
            continue
        if row[ 'image_use' ] not in ( 'train', 'validation' ):
            problems.append( 'line %d: image_use is train or validation, not %s.' % ( line_number, row[ 'image_use' ] ) )
        if dataset not in prepared:
            unprepared.add( dataset )
            continue
        info = prepared[ dataset ]
        if info[ 'Manifest_data_split' ] == 'test' and approved is not True:
            tests.add( dataset )
            continue
        if not int( info[ 'First_Image' ] ) <= number <= int( info[ 'Last_Image' ] ):
            problems.append( 'line %d: image %d is outside the usable part of %s (%s to %s).' % ( line_number, number, dataset, info[ 'First_Image' ], info[ 'Last_Image' ] ) )
        if ( width, height ) != ( int( info[ 'Width_In_Pixels_As_Shown' ] ), int( info[ 'Height_In_Pixels_As_Shown' ] ) ):
            problems.append( 'line %d: the image is %d x %d pixels; %s is %s x %s as shown.' % ( line_number, width, height, dataset, info[ 'Width_In_Pixels_As_Shown' ], info[ 'Height_In_Pixels_As_Shown' ] ) )
        images[ ( dataset, number ) ] = info
        if row[ 'class' ] == NOTHING:
            records.append( row )
            continue
        if row[ 'class' ] not in classes:
            leftover.setdefault( row[ 'class' ], [] ).append( '%s image %d' % ( dataset[ -3 : ], number ) )
            continue
        try:
            points = [ tuple( float( value ) for value in pair.split( ',' ) ) for pair in row[ 'points_in_pixels' ].split( ';' ) ]
        except ValueError:
            problems.append( 'line %d: the points are x,y pairs separated by ";".' % line_number )
            continue
        if row[ 'shape_type' ] != 'polygon' or len( points ) < 3:
            problems.append( 'line %d: %s in %s image %d is a %s of %d points, not a polygon of 3 or more.' % ( line_number, row[ 'class' ], dataset, number, row[ 'shape_type' ], len( points ) ) )
            continue
        if any( not ( -1 <= x <= width + 1 and -1 <= y <= height + 1 ) for x, y in points ):
            outside.append( '%s image %d (line %d)' % ( dataset[ -3 : ], number, line_number ) )
        row[ 'points' ] = [ ( min( max( x, 0.0 ), width ), min( max( y, 0.0 ), height ) ) for x, y in points ]
        records.append( row )
    for name, where in sorted( leftover.items() ):
        problems.append( '%d human depictions are of "%s", not one of the classes (%s): %s' % ( len( where ), name, ', '.join( classes ), ', '.join( sorted( set( where ) ) )[ : 600 ] ) )
    if outside:
        problems.append( '%d outlines reach outside their image: %s' % ( len( outside ), ', '.join( outside[ : 20 ] ) ) )
    if unprepared:
        problems.append( 'Not datasets that phase 1 step 4 prepared' + ( ' (manifest ' + manifest + ')' if manifest else '' ) + ': ' + ', '.join( sorted( unprepared ) ) )
    if tests and approved is False:
        problems.append( 'Human depictions of TEST recordings, refused until the human has approved that this run is the final test (final_test, RUN-record_human_approval.sh): ' + ', '.join( sorted( tests ) ) )
    uses = {}
    for row in records:
        uses.setdefault( ( row[ 'dataset_identifier' ], row[ 'image_number' ] ), set() ).add( row[ 'image_use' ] )
    mixed = [ '%s image %s' % key for key, value in uses.items() if len( value ) > 1 ]
    if mixed:
        problems.append( 'Images with both train and validation human depictions: ' + ', '.join( mixed[ : 20 ] ) )
    return problems, records, images


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument( '--input_human_depictions', required = True )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_config' )
    parser.add_argument( '--output_images' )
    arguments = parser.parse_args()
    manifest, classes, approved = None, ( 'animal', 'tag' ), None      # None: adding a table, where human depictions of test recordings may come in
    if arguments.input_config:
        with open( arguments.input_config ) as input_file:
            config = yaml.safe_load( input_file )
        manifest, classes = str( config.get( 'prepared_by_manifest' ) ), tuple( str( name ) for name in config.get( 'classes' ) or [] )
        run_folder = os.path.dirname( os.path.abspath( arguments.input_config ) )
        approved = subprocess.run( [ 'bash', os.path.join( os.path.abspath( arguments.input_project_root ), 'code', 'cabbage_RUN_tools', 'RUN-record_human_approval.sh' ), '--check', run_folder, 'final_test' ],
                                   capture_output = True, text = True ).returncode == 0
        if not classes or len( set( classes ) ) != len( classes ) or any( name.startswith( 'status_' ) or name == NOTHING for name in classes ):
            sys.exit( 'CRITICAL ERROR: classes lists one or more class names, each once (none is not a class: it marks an image that shows nothing).' )
    problems, records, images = check( arguments.input_human_depictions, arguments.input_project_root, manifest, classes, approved )
    if problems:
        for problem in [ str( len( problems ) ) + ( ' problem:' if len( problems ) == 1 else ' problems:' ) ] + problems:
            print( 'CRITICAL ERROR: ' + problem, file = sys.stderr )
        sys.exit( 1 )
    counts = {}
    for row in records:
        counts[ row[ 'class' ] ] = counts.get( row[ 'class' ], 0 ) + 1
    if arguments.output_images:
        with open( arguments.output_images, 'w' ) as output_file:
            output_file.write( 'dataset_identifier\timage_number (of the dataset; for a video, its frame number)\timage_use (train or validation)\tdataset_kind (image_set or video)\tmanifest (that prepared it)\n' )
            for ( dataset, number ), info in sorted( images.items() ):
                use = next( row[ 'image_use' ] for row in records if row[ 'dataset_identifier' ] == dataset and int( row[ 'image_number' ] ) == number )
                output_file.write( '\t'.join( [ dataset, str( number ), use, info[ 'Dataset_Kind' ].lower(), info[ 'manifest' ] ] ) + '\n' )
    print( 'The human depictions are fine: %d images; %s.' % ( len( images ), ', '.join( '%d %s' % ( value, key ) for key, value in sorted( counts.items() ) ) ) )


if __name__ == '__main__':
    main()
