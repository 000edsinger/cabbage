#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 25 | Purpose: write the training set of phase 2 step 2: each image with human depictions at full resolution (lossless) with its outlines in the YOLO segmentation format, split into training and validation, and a table of what is in it
# Human: Eric Edsinger
# 2026-11-30: human depictions instead of labels (D64); no brightness in the table (D63) (Eric, 2026-11-27).

"""
CABBAGE phase 2, step 2, script 002: write the training set

For non-programmers: for every image that has human depictions (the outlines a person drew or corrected), this reads the image from phase 1's prepared copy (a frame of a video, or an
image of a set, as shown, turned), saves it without loss and without metadata (PNG), and writes its outlines in the form YOLO reads
(one line per outline: the class number, then the points, as fractions of the image's width and height). Images for validation go
to their own folder: the model never learns from them. An image that shows nothing is kept, with an empty file: it teaches what is not
there. A table lists each image with its counts per class. YOLO calls its outline files labels: that is its folder name, kept.

Usage (normally called by the Snakefile):
    python3 002-python-write_training_set.py --input_project_root <project> --input_config START_HERE-human_config.yaml --input_human_depictions <table>
        --input_images <001's table> --output_folder output/2-output/2-<table>-training_set --output_table output/2-output/2-<table>-images.tsv
"""

import argparse
import concurrent.futures
import importlib.util
import io
import os
import subprocess

from PIL import Image, ImageOps
import yaml

HERE = os.path.dirname( os.path.abspath( __file__ ) )
specification = importlib.util.spec_from_file_location( 'check', os.path.join( HERE, '001-python-check_human_depictions.py' ) )
check = importlib.util.module_from_spec( specification )
specification.loader.exec_module( check )
HANDOFF = check.HANDOFF
FOLDER_OF_USE = { 'train': 'train', 'validation': 'val' }    # the folder names YOLO expects


def frames( path, numbers ):
    """{ frame number (from 1): picture as shown } of a video, read by ffmpeg, which turns it as its rotation tag says."""
    choice = '+'.join( 'eq(n\\,%d)' % ( number - 1 ) for number in numbers )
    result = subprocess.run( [ 'ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-vf', "select='" + choice + "'", '-fps_mode', 'passthrough', '-frames:v', str( len( numbers ) ),
                               '-f', 'image2pipe', '-c:v', 'bmp', '-' ], capture_output = True, check = True )
    pictures, data, position = {}, result.stdout, 0
    for number in sorted( numbers ):
        size = int.from_bytes( data[ position + 2 : position + 6 ], 'little' )
        if size == 0 or position + size > len( data ):
            raise ValueError( 'frame %d cannot be read from %s' % ( number, path ) )
        pictures[ number ] = Image.open( io.BytesIO( data[ position : position + size ] ) ).convert( 'RGB' )
        position += size
    return pictures


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'project_root', 'config', 'human_depictions', 'images' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_table', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    manifest, classes = str( config[ 'prepared_by_manifest' ] ), [ str( name ) for name in config[ 'classes' ] ]
    approved = subprocess.run( [ 'bash', os.path.join( os.path.abspath( arguments.input_project_root ), 'code', 'cabbage_RUN_tools', 'RUN-record_human_approval.sh' ), '--check', os.path.dirname( os.path.abspath( arguments.input_config ) ), 'final_test' ],
                               capture_output = True, text = True ).returncode == 0
    problems, records, _ = check.check( arguments.input_human_depictions, arguments.input_project_root, manifest, tuple( classes ), approved )
    if problems:
        raise SystemExit( 'CRITICAL ERROR: the human depictions have problems; script 001 lists them.' )
    _, image_rows = check.read_table( arguments.input_images )
    images = [ ( row[ 0 ], int( row[ 1 ] ), row[ 2 ], row[ 3 ] ) for row in image_rows ]
    folder = os.path.join( arguments.input_project_root, HANDOFF, manifest )
    names, file_rows = check.read_table( os.path.join( folder, '3-' + manifest + '-prepared_files.tsv' ) )
    entries = {}
    for values in file_rows:
        row = dict( zip( names, values ) )
        entries.setdefault( row[ 'Dataset_Identifier' ], [] ).append( row )
    copies = os.path.join( folder, '3-' + manifest + '-prepared_datasets' )
    for use in FOLDER_OF_USE.values():
        os.makedirs( os.path.join( arguments.output_folder, 'images', use ), exist_ok = True )
        os.makedirs( os.path.join( arguments.output_folder, 'labels', use ), exist_ok = True )
    by_image = {}
    for row in records:
        by_image.setdefault( ( row[ 'dataset_identifier' ], int( row[ 'image_number' ] ) ), [] ).append( row )

    def write( dataset, numbers_and_uses, kind ):
        lines = []
        if kind == 'video':
            pictures = frames( os.path.join( copies, entries[ dataset ][ 0 ][ 'Prepared_Path' ] ), [ number for number, _ in numbers_and_uses ] )
        for number, use in numbers_and_uses:
            if kind == 'video':
                picture = pictures[ number ]
            else:
                with Image.open( os.path.join( copies, entries[ dataset ][ number - 1 ][ 'Prepared_Path' ] ) ) as image:
                    picture = ImageOps.exif_transpose( image ).convert( 'RGB' )
            name = '%s_image_%d' % ( dataset, number )
            picture.save( os.path.join( arguments.output_folder, 'images', FOLDER_OF_USE[ use ], name + '.png' ) )   # lossless, no metadata
            width, height = picture.size
            counts = { name: 0 for name in classes }
            text = []
            for row in by_image[ ( dataset, number ) ]:
                if row[ 'class' ] == check.NOTHING:
                    continue
                if ( width, height ) != ( int( row[ 'image_width_in_pixels' ] ), int( row[ 'image_height_in_pixels' ] ) ):
                    raise SystemExit( 'CRITICAL ERROR: %s is %d x %d pixels as read, the human depictions say %s x %s.' % ( name, width, height, row[ 'image_width_in_pixels' ], row[ 'image_height_in_pixels' ] ) )
                counts[ row[ 'class' ] ] += 1
                text.append( str( classes.index( row[ 'class' ] ) ) + ' ' + ' '.join( '%.6f %.6f' % ( x / width, y / height ) for x, y in row[ 'points' ] ) )
            with open( os.path.join( arguments.output_folder, 'labels', FOLDER_OF_USE[ use ], name + '.txt' ), 'w' ) as output_file:
                output_file.write( ''.join( line + '\n' for line in text ) )
            lines.append( [ dataset, str( number ), use, 'images/%s/%s.png' % ( FOLDER_OF_USE[ use ], name ), str( width ), str( height ) ] + [ str( counts[ name ] ) for name in classes ] )
        return lines

    jobs = {}
    for dataset, number, use, kind in images:
        jobs.setdefault( ( dataset, kind ), [] ).append( ( number, use ) )
    with concurrent.futures.ThreadPoolExecutor( max_workers = max( 1, int( config.get( 'cores', 4 ) ) ) ) as pool:
        written = [ line for lines in pool.map( lambda job: write( job[ 0 ][ 0 ], sorted( job[ 1 ] ), job[ 0 ][ 1 ] ), jobs.items() ) for line in lines ]
    with open( os.path.join( arguments.output_folder, 'classes.yaml' ), 'w' ) as output_file:
        output_file.write( '# The classes of this training set, numbered as in the YOLO label files. Step 3 writes the file YOLO reads.\nnames:\n' + ''.join( '  %d: %s\n' % ( index, name ) for index, name in enumerate( classes ) ) )
    with open( arguments.output_table, 'w' ) as output_file:
        output_file.write( '\t'.join( [ 'dataset_identifier', 'image_number (of the dataset; for a video, its frame number)', 'image_use (train or validation)', 'image_file (in the training set)',
                                        'width_in_pixels', 'height_in_pixels' ] + [ 'number_of_' + name + '_outlines' for name in classes ] ) + '\n' )
        for line in sorted( written, key = lambda line: ( line[ 2 ], line[ 0 ], int( line[ 1 ] ) ) ):
            output_file.write( '\t'.join( line ) + '\n' )
    totals = { use: sum( 1 for line in written if line[ 2 ] == use ) for use in FOLDER_OF_USE }
    print( 'Training set: %d images for training, %d for validation; %s' % ( totals[ 'train' ], totals[ 'validation' ], ', '.join( '%d %s' % ( sum( int( line[ 6 + index ] ) for line in written ), name ) for index, name in enumerate( classes ) ) ) )


if __name__ == '__main__':
    main()
