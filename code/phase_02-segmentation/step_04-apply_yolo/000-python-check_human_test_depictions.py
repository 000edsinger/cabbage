#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: the check that RUN-add_human_input.sh runs before a table of the human's depictions of test images is added and imported, for the final test of phase 2 step 4
# Human: Eric Edsinger

"""
CABBAGE phase 2, step 4, script 000: check a table of human test depictions (before it is added and imported)

For non-programmers: the human draws, by hand, every animal and tag in a few images of the test recordings, without seeing any
model's output (Eric, 2026-11-30), and step 2's tool 000 copies the outlines into a table, cabbage-phase_02-human_test_depictions-
<details>.tsv, with image_use test. This checks it, listing every problem at once: the columns of tool 000; every cell filled in;
image_use test; each dataset a test recording that phase 1 step 4 prepared; each image inside the usable part and of the size shown;
classes animal and tag, or none for an image that shows nothing; polygons of 3 or more points, inside the image. Step 4 checks the
table again in its run, against the model's classes and the run's final_test approval.

Usage (normally called by RUN-add_human_input.sh):
    python3 000-python-check_human_test_depictions.py --input_human_test_depictions <table> --input_project_root <project>
"""

import argparse
import glob
import os
import sys

HANDOFF = os.path.join( 'analysis', 'phase_01-human_input', 'output_to_input', 'step_04-prepare_datasets' )
COLUMNS = [ 'depiction_name', 'dataset_identifier', 'image_number', 'image_use', 'class', 'shape_type', 'points_in_pixels', 'description', 'image_width_in_pixels', 'image_height_in_pixels', 'drawn_by', 'source_file' ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument( '--input_human_test_depictions', required = True )
    parser.add_argument( '--input_project_root', required = True )
    arguments = parser.parse_args()
    prepared = {}
    for path in sorted( glob.glob( os.path.join( arguments.input_project_root, HANDOFF, '*', '4-*-prepared_datasets.tsv' ) ) ):
        with open( path ) as input_file:
            names = [ name.split( ' (' )[ 0 ] for name in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
            for line in input_file:
                row = dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) )
                prepared.setdefault( row[ 'Dataset_Identifier' ], row )
    with open( arguments.input_human_test_depictions ) as input_file:
        lines = input_file.read().splitlines()
    problems, counts, seen = [], {}, set()
    if [ name.split( ' (' )[ 0 ] for name in lines[ 0 ].split( '\t' ) ] != COLUMNS:
        problems.append( 'The columns are not those of a table of human depictions (step 2\'s tool 000 writes them).' )
        lines = lines[ : 1 ]
    for line_number, line in enumerate( lines[ 1 : ], start = 2 ):
        cells = line.split( '\t' )
        if len( cells ) != len( COLUMNS ) or any( not cell.strip() for cell in cells ):
            problems.append( 'line %d: %d cells, or an empty one.' % ( line_number, len( cells ) ) )
            continue
        row = dict( zip( COLUMNS, cells ) )
        where = 'line %d (%s image %s)' % ( line_number, row[ 'dataset_identifier' ], row[ 'image_number' ] )
        if row[ 'depiction_name' ] in seen:
            problems.append( where + ': the depiction_name is there twice.' )
        seen.add( row[ 'depiction_name' ] )
        if row[ 'image_use' ] != 'test':
            problems.append( where + ': image_use is ' + row[ 'image_use' ] + ', not test.' )
        info = prepared.get( row[ 'dataset_identifier' ] )
        if info is None or info[ 'Manifest_data_split' ] != 'test':
            problems.append( where + ': not a test recording that phase 1 step 4 prepared.' )
            continue
        if not row[ 'image_number' ].isdigit() or not int( info[ 'First_Image' ] ) <= int( row[ 'image_number' ] ) <= int( info[ 'Last_Image' ] ):
            problems.append( where + ': not an image of the usable part (%s to %s).' % ( info[ 'First_Image' ], info[ 'Last_Image' ] ) )
        if ( row[ 'image_width_in_pixels' ], row[ 'image_height_in_pixels' ] ) != ( info[ 'Width_In_Pixels_As_Shown' ], info[ 'Height_In_Pixels_As_Shown' ] ):
            problems.append( where + ': the image is %s x %s pixels; the dataset is %s x %s as shown.' % ( row[ 'image_width_in_pixels' ], row[ 'image_height_in_pixels' ], info[ 'Width_In_Pixels_As_Shown' ], info[ 'Height_In_Pixels_As_Shown' ] ) )
        counts[ row[ 'class' ] ] = counts.get( row[ 'class' ], 0 ) + 1
        if row[ 'class' ] == 'none':
            continue
        if row[ 'class' ] not in ( 'animal', 'tag' ):
            problems.append( where + ': the class ' + row[ 'class' ] + ' is not animal or tag.' )
            continue
        try:
            points = [ tuple( float( value ) for value in pair.split( ',' ) ) for pair in row[ 'points_in_pixels' ].split( ';' ) ]
        except ValueError:
            points = []
        if row[ 'shape_type' ] != 'polygon' or len( points ) < 3:
            problems.append( where + ': not a polygon of 3 or more points.' )
            continue
        width, height = int( row[ 'image_width_in_pixels' ] ), int( row[ 'image_height_in_pixels' ] )
        if any( not ( -1 <= x <= width + 1 and -1 <= y <= height + 1 ) for x, y in points ):
            problems.append( where + ': the outline reaches outside the image.' )
    if len( lines ) < 2:
        problems.append( 'The table holds no depictions.' )
    if problems:
        for problem in [ str( len( problems ) ) + ( ' problem:' if len( problems ) == 1 else ' problems:' ) ] + problems[ : 40 ]:
            print( 'CRITICAL ERROR: ' + problem, file = sys.stderr )
        sys.exit( 1 )
    images = { ( line.split( '\t' )[ 1 ], line.split( '\t' )[ 2 ] ) for line in lines[ 1 : ] }
    print( 'The human test depictions are fine: %d images; %s.' % ( len( images ), ', '.join( '%d %s' % ( count, name ) for name, count in sorted( counts.items() ) ) ) )


if __name__ == '__main__':
    main()
