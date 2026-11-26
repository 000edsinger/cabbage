#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: write the short list of everything imported from outside, from which the human selects the datasets for behavior analysis
# Human: Eric Edsinger
# 2026-11-24: two columns, the path and Include (Eric): nothing the human should not touch.

"""
CABBAGE phase 1, step 1, script 003: write the selection list

For non-programmers: this writes the short list from which the human selects datasets (Eric, 2026-11-24). It has one row
for every single file and every image set in human/input/added/outside_data/, and two columns: its path (for an image set,
the path of its folder) and Include. The human sets Include to Yes on the datasets to analyze; it starts as No on every row.
Nothing else is in the list, so there is nothing the human should not touch (Eric, 2026-11-24): CABBAGE looks up the rest in
the map from the path. The rows are grouped: image sets first, then videos, single images, tables, documents and other
files, each by path. Step 2 then reads the facts of the selected
datasets only, and makes their contact sheets and manifest template.

Files the human made for CABBAGE (added/cabbage_inputs/, such as earlier versions of this list) are not datasets, and are
left out.

Usage (normally called by the Snakefile):
    python3 003-python-write_selection_list.py --input_rows output/2-output/2-rows_filtered_from_map_and_expanded.tsv \
        --output_list output/3-output/3-cabbage-phase_01-human_dataset_selection-import_YYYYMMDD_HHMMSS.tsv
"""

import argparse
import os
import sys

DATASET_IDENTIFIER_START = 'cabbage_outside_data_'
INCLUDE_HEADER = 'Human Input Required: Include (Yes or No, No to begin with: set Yes on each dataset to analyze for behavior; rows with No may also simply be deleted)'
PATH_HEADER = 'Added_Path (path in added/, relative to human/input/; for an image set: the folder holding its images; not for editing)'
NEEDED_COLUMNS = [ 'Added_Path', 'Identifier' ]


def main():
    parser = argparse.ArgumentParser( description = 'Write the list from which the human selects datasets' )
    parser.add_argument( '--input_rows', required = True )
    parser.add_argument( '--output_list', required = True )
    arguments = parser.parse_args()

    with open( arguments.input_rows, 'r' ) as input_file:
        headers = input_file.readline().rstrip( '\n' ).split( '\t' )
        rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
    names = [ header.split( ' (' )[ 0 ] for header in headers ]
    missing = [ column for column in NEEDED_COLUMNS if column not in names ]
    if missing:
        print( 'CRITICAL ERROR: the rows from script 002 lack: ' + ', '.join( missing ), file = sys.stderr )
        sys.exit( 1 )
    datasets = [ row for row in rows if row[ names.index( 'Identifier' ) ].startswith( DATASET_IDENTIFIER_START ) ]

    os.makedirs( os.path.dirname( arguments.output_list ) or '.', exist_ok = True )
    with open( arguments.output_list, 'w' ) as output_file:
        output_file.write( PATH_HEADER + '\t' + INCLUDE_HEADER + '\n' )
        for row in datasets:
            output_file.write( row[ names.index( 'Added_Path' ) ] + '\tNo\n' )
    print( 'Listed ' + str( len( datasets ) ) + ' files and image sets (' + str( len( rows ) - len( datasets ) ) + ' files made for CABBAGE left out)' )
    print( 'Wrote ' + arguments.output_list )


if __name__ == '__main__':
    main()
