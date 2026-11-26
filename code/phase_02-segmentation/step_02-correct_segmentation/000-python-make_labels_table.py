#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 25 | Purpose: a tool for the human's side: turn folders of X-AnyLabeling (LabelMe) outline files into one labels table, to be added and imported for phase 2 step 2
# Human: Eric Edsinger

"""
CABBAGE phase 2, step 2, tool 000: make the labels table (run by the AI in input_preparation/, before the add and the import)

For non-programmers: a person corrects outlines in X-AnyLabeling, which saves one file per image beside it (the LabelMe format).
This copies every outline from those files into one table, unchanged, with the image it belongs to and whether the image is for
training or validation (from a table the human decided). It judges nothing: problems (an outline still marked to fix, a point not
yet drawn, an unknown label) are left in, for the step's check to report. The step reads only the imported table.

The image is known from the file name, which ends in <dataset identifier>_image_<number> (as the preparation tools write them).

Usage:
    python3 000-python-make_labels_table.py --input_folders <folder> [ <folder> ... ] --input_label_use <table with dataset_identifier, image_number, label_use>
        --labeled_by <name> --output human/research_notebook/input_preparation/cabbage_inputs/phase_02/cabbage-phase_02-human_labels-<details>.tsv
"""

import argparse
import csv
import glob
import json
import os
import re
import sys

COLUMNS = [ 'label_identifier', 'dataset_identifier', 'image_number (of the dataset; for a video, its frame number)', 'label_use (train or validation)', 'label (the class)',
            'shape_type (polygon or point)', 'points_in_pixels (x,y separated by ";", in the image as shown, turned)', 'description (for a tag, the number read)',
            'image_width_in_pixels', 'image_height_in_pixels', 'labeled_by', 'source_file (the outline file)' ]
NAME = re.compile( r'(cabbage_outside_data_\d{10})_image_(\d+)$' )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument( '--input_folders', nargs = '+', required = True )
    parser.add_argument( '--input_label_use', required = True )
    parser.add_argument( '--labeled_by', required = True )
    parser.add_argument( '--output', required = True )
    arguments = parser.parse_args()
    if not re.match( r'^cabbage-phase_02-human_labels-[A-Za-z0-9_.-]+\.tsv$', os.path.basename( arguments.output ) ):
        sys.exit( 'CRITICAL ERROR: the output is named cabbage-phase_02-human_labels-<details>.tsv' )
    if os.path.exists( arguments.output ):
        sys.exit( 'CRITICAL ERROR: the output exists already; give the new table another name: ' + arguments.output )
    with open( arguments.input_label_use ) as input_file:
        reader = csv.reader( input_file, delimiter = '\t' )
        head = [ name.split( ' (' )[ 0 ] for name in next( reader ) ]
        use = { ( row[ 'dataset_identifier' ], int( row[ 'image_number' ] ) ): row[ 'label_use' ] for row in ( dict( zip( head, values ) ) for values in reader ) }
    lines, seen = [], set()
    for folder in arguments.input_folders:
        for path in sorted( glob.glob( os.path.join( folder, '*.json' ) ) ):
            match = NAME.search( os.path.splitext( os.path.basename( path ) )[ 0 ] )
            if not match:
                sys.exit( 'CRITICAL ERROR: the file name does not end in <dataset identifier>_image_<number>: ' + path )
            dataset, number = match.group( 1 ), int( match.group( 2 ) )
            if ( dataset, number ) in seen:
                sys.exit( 'CRITICAL ERROR: two outline files for the same image: ' + dataset + ' image ' + str( number ) )
            seen.add( ( dataset, number ) )
            with open( path ) as input_file:
                content = json.load( input_file )
            if not content.get( 'shapes' ):       # an image with nothing in it is a label too: it teaches what is not there
                lines.append( [ '%s_image_%d_label_000' % ( dataset, number ), dataset, str( number ), use.get( ( dataset, number ), 'status_not_in_the_label_use_table' ), 'status_no_labels',
                                'status_not_applicable', 'status_not_applicable', 'status_not_applicable', str( content.get( 'imageWidth' ) ), str( content.get( 'imageHeight' ) ), ' '.join( arguments.labeled_by.split() ), os.path.basename( path ) ] )
            for place, shape in enumerate( content.get( 'shapes' ) or [], start = 1 ):
                clean = lambda text: ' '.join( str( text if text is not None else '' ).split() ) or 'status_none_given'
                lines.append( [ '%s_image_%d_label_%03d' % ( dataset, number, place ), dataset, str( number ), use.get( ( dataset, number ), 'status_not_in_the_label_use_table' ), clean( shape.get( 'label' ) ),
                                clean( shape.get( 'shape_type' ) ), ';'.join( '%.2f,%.2f' % ( float( x ), float( y ) ) for x, y in shape.get( 'points' ) or [] ) or 'status_none_given',
                                clean( shape.get( 'description' ) ), str( content.get( 'imageWidth' ) ), str( content.get( 'imageHeight' ) ), clean( arguments.labeled_by ), os.path.basename( path ) ] )
    with open( arguments.output, 'w' ) as output_file:
        output_file.write( '\t'.join( COLUMNS ) + '\n' + ''.join( '\t'.join( line ) + '\n' for line in lines ) )
    print( '%d labels of %d images written to %s' % ( len( lines ), len( seen ), arguments.output ) )


if __name__ == '__main__':
    main()
