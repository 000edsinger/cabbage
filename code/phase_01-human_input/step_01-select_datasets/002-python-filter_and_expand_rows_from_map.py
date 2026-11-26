#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: filter the map of the imported human input to one row per single file or sequential image set (retired identifiers left out), and expand each row with its kind and, for a set, its number of images
# Human: Eric Edsinger
# 2026-11-24: unchanged, in step 1, select datasets (Eric).
# 2026-11-22: .mpo files are images (reviews of 2026-11-21 and 2026-11-22, decided by Eric).

"""
CABBAGE phase 1, step 1, script 002: filter and expand the rows from the map

For non-programmers: the map has one row for every imported file, including every image of a
sequential image set (one set can have thousands). The selection list has one row for each single
file and one row for each whole image set (Eric, 2026-11-21). This script builds those rows:

Filtered: the images of each set are gathered into one row, and retired identifiers are left out.
Expanded: each row gets its kind, and a set's row its number of images.


- Single files keep their map row exactly.
- An image set's row gathers its images: the folder in place of the file, the total size, the
  number of images, and a checksum over its images' checksums in order. The per-image rows stay
  in the map, and later steps look them up there.
- Retired identifiers (no longer in use) are left out.
- Each row gets a kind (Image_Set, Video, Image, Table, Document or Other) from its file ending,
  so the human can sort the list and find what is for behavior analysis.

Usage (normally called by the Snakefile):
    python3 002-python-filter_and_expand_rows_from_map.py --input_project_root ../../../.. --output_table output/2-output/2-rows_filtered_from_map_and_expanded.tsv
"""

import argparse
import hashlib
import os
import sys

MAP_RELATIVE_PATH = os.path.join( 'human', 'input', 'imported', 'human_input_identifiers.tsv' )

KINDS___ENDINGS = {
    'Video': ( '.mov', '.mp4', '.m4v', '.avi', '.mkv', '.mts', '.m2ts', '.wmv', '.mpg', '.mpeg', '.webm' ),
    'Image': ( '.jpg', '.jpeg', '.mpo', '.png', '.tif', '.tiff', '.heic', '.heif', '.bmp', '.gif', '.webp', '.dng' ),
    'Table': ( '.tsv', '.csv', '.xlsx', '.xls', '.ods' ),
    'Document': ( '.pdf', '.docx', '.doc', '.pptx', '.ppt', '.key', '.txt', '.md', '.html', '.rtf' ),
}
KIND_ORDER = [ 'Image_Set', 'Video', 'Image', 'Table', 'Document', 'Other' ]

# What each map column means in an image set's row (added to the map's own description in the header)
SET_MEANINGS = [
    'for an image set: the set identifier',
    'for an image set: the folder holding its images',
    'for an image set: the parent folder of its images, for example 2025-08-21 11.04.43 (2.5K)/images',
    'for an image set: SHA-256 over its images\' checksums, one per line in image order (each image\'s own checksum is in the map)',
    'for an image set: the pattern of its images\' links, N standing for the digits of the image number',
    'for an image set: the pattern of its images\' link names',
    'for an image set: the total over its images',
    'for an image set: the latest of its images',
    'for an image set: the latest of its images',
    'for an image set: the earliest of its images',
    'for an image set: Imported when every image is',
    'for an image set: the latest of its images',
    'for an image set: empty',
    'for an image set: the set and its folder',
    'for an image set: as for its images',
]


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def kind_of_file( file_name ):
    ending = os.path.splitext( file_name )[ 1 ].lower()
    for kind, endings in KINDS___ENDINGS.items():
        if ending in endings:
            return kind
    return 'Other'


def main():
    parser = argparse.ArgumentParser( description = 'Filter the map to one row per single file or image set, and expand each row with its kind and number of images' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--output_table', required = True )
    arguments = parser.parse_args()

    with open( os.path.join( arguments.input_project_root, MAP_RELATIVE_PATH ), 'r' ) as input_file:
        map_headers = input_file.readline().rstrip( '\n' ).split( '\t' )
        map_rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]

    output_rows = []
    set_identifiers___image_rows = {}
    for row in map_rows:
        if row[ 10 ] != 'Imported':
            continue
        if row[ 13 ]:
            set_identifiers___image_rows.setdefault( row[ 13 ].split( ' ' )[ 0 ], [] ).append( row )
        else:
            output_rows.append( [ kind_of_file( row[ 2 ] ) ] + row + [ '' ] )

    for set_identifier, image_rows in set_identifiers___image_rows.items():
        image_rows.sort( key = lambda row: int( row[ 0 ].rsplit( '_image_', 1 )[ 1 ] ) )
        numbers = [ int( row[ 0 ].rsplit( '_image_', 1 )[ 1 ] ) for row in image_rows ]
        if numbers != list( range( 1, len( numbers ) + 1 ) ):
            stop( [ 'The images of ' + set_identifier + ' are not numbered 1 to ' + str( len( numbers ) ) + ' without gaps in the map.' ] )
        folder = os.path.dirname( image_rows[ 0 ][ 1 ] )
        if any( os.path.dirname( row[ 1 ] ) != folder for row in image_rows ):
            stop( [ 'The images of ' + set_identifier + ' are not all in one folder.' ] )
        endings = sorted( { os.path.splitext( row[ 5 ] )[ 1 ] for row in image_rows } )
        ending_text = endings[ 0 ] if len( endings ) == 1 else '.<ending>'
        number_pattern = 'N' * len( image_rows[ 0 ][ 0 ].rsplit( '_image_', 1 )[ 1 ] )
        set_checksum = hashlib.sha256( '\n'.join( row[ 3 ] for row in image_rows ).encode() ).hexdigest()
        table_checksums = sorted( { row[ 14 ] for row in image_rows } )
        output_rows.append( [
            'Image_Set',
            set_identifier,
            folder,
            os.path.join( os.path.basename( os.path.dirname( folder ) ), os.path.basename( folder ) ),   # the parent folder of its images; "images" alone does not tell sets apart (Eric, 2026-11-21)
            set_checksum,
            'imported/' + set_identifier + '_image_' + number_pattern + ending_text,
            set_identifier + '_image_' + number_pattern + ending_text,
            str( sum( int( row[ 6 ] ) for row in image_rows ) ),
            max( ( row[ 7 ] for row in image_rows ), key = float ),
            max( ( row[ 8 ] for row in image_rows ), key = float ),
            min( row[ 9 ] for row in image_rows ),
            'Imported',
            max( row[ 11 ] for row in image_rows ),
            '',
            image_rows[ 0 ][ 13 ],
            ' | '.join( table_checksums ),
            str( len( image_rows ) ),
        ] )

    output_rows.sort( key = lambda row: ( KIND_ORDER.index( row[ 0 ] ), row[ 2 ] ) )

    headers = [ 'Kind (Image_Set, Video, Image, Table, Document or Other, from the file ending; sort on it to find what is for behavior analysis)' ]
    for map_header, set_meaning in zip( map_headers, SET_MEANINGS ):
        name, _, description = map_header.partition( ' (' )
        headers.append( name + ' (from the map: ' + description[ : -1 ] + '; ' + set_meaning + ')' )
    headers.append( 'Number_Of_Images_In_Set (number of sequential images in the image set; empty for a single file)' )

    os.makedirs( os.path.dirname( arguments.output_table ) or '.', exist_ok = True )
    with open( arguments.output_table, 'w' ) as output_file:
        output_file.write( '\t'.join( headers ) + '\n' )
        for row in output_rows:
            output_file.write( '\t'.join( row ) + '\n' )
    counts = { kind: sum( 1 for row in output_rows if row[ 0 ] == kind ) for kind in KIND_ORDER }
    print( 'Filtered and expanded to ' + str( len( output_rows ) ) + ' rows: ' + ', '.join( kind + ' ' + str( count ) for kind, count in counts.items() ) )
    print( 'Wrote ' + arguments.output_table )


if __name__ == '__main__':
    main()
