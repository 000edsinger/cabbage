#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: make a made-up handoff of phase 1 step 4 (an image set and a turned video of black discs) for the tests of phase 2 step 1
# Human: Eric Edsinger
#
# Usage (called by RUN-test_step_01-sam3.sh):  python3 make_test_handoff.py <scratch project> <manifest identifier> <repository folder>

import hashlib
import importlib.util
import os
import subprocess
import sys

from PIL import Image, ImageDraw

project, manifest, repository = sys.argv[ 1 : ]
specification = importlib.util.spec_from_file_location( 'prepare', os.path.join( repository, 'code', 'phase_01-human_input', 'step_04-prepare_datasets', '003-python-prepare_copies.py' ) )
prepare = importlib.util.module_from_spec( specification )
specification.loader.exec_module( prepare )
folder = os.path.join( project, 'analysis', 'phase_01-human_input', 'output_to_input', 'step_04-prepare_datasets', manifest )
copies = os.path.join( folder, '3-' + manifest + '-prepared_datasets' )
os.makedirs( os.path.join( copies, 'cabbage_outside_data_0000000001-prepared' ) )


def discs( step, number = 3 ):
    image = Image.new( 'RGB', ( 320, 240 ), 'white' )
    for disc in range( number ):
        left, top = 20 + 90 * disc + step, 30 + 60 * disc
        ImageDraw.Draw( image ).ellipse( [ left, top, left + 40, top + 40 ], fill = 'black' )
    return image


files = []
for number in range( 1, 9 ):
    path = os.path.join( 'cabbage_outside_data_0000000001-prepared', 'cabbage_outside_data_0000000001_image_%d-prepared.jpg' % number )
    image = discs( number, 2 if number == 5 else 3 )
    exif = image.getexif()
    exif.get_ifd( 0x8825 ).update( { 1: 'N', 2: ( 48.0, 32.0, 45.0 ), 3: 'W', 4: ( 123.0, 0.0, 45.0 ) } )   # a location, which must not be sent
    if number == 6:   # as a JPEG of an odd size: turned by its orientation tag
        image = image.transpose( Image.Transpose.ROTATE_180 )
        exif[ 0x0112 ] = 3
    image.save( os.path.join( copies, path ), 'JPEG', quality = 92, exif = exif )
    files.append( ( 'cabbage_outside_data_0000000001', 'Image_Set', path ) )
frames = os.path.join( project, 'frames' )
os.makedirs( frames )
for number in range( 1, 31 ):
    discs( number ).transpose( Image.Transpose.ROTATE_180 ).save( os.path.join( frames, '%03d.png' % number ) )
for name, extra in ( ( 'plain', [] ), ( 'located', [ '-metadata', 'com.apple.quicktime.location.ISO6709=+48.5459-123.0126+000/', '-movflags', 'use_metadata_tags' ] ) ):
    subprocess.run( [ 'ffmpeg', '-v', 'error', '-y', '-framerate', '30', '-i', os.path.join( frames, '%03d.png' ), '-c:v', 'libx264', '-qp', '0', '-pix_fmt', 'yuv420p' ] + extra + [ os.path.join( project, name + '.MOV' ) ], check = True, stderr = subprocess.DEVNULL )
for number, name in ( ( 2, 'plain' ), ( 3, 'located' ) ):
    path = 'cabbage_outside_data_000000000%d-prepared.MOV' % number
    prepare.prepare_video( os.path.join( project, name + '.MOV' ), os.path.join( copies, path ), 180 )
    files.append( ( 'cabbage_outside_data_000000000%d' % number, 'Video', path ) )

with open( os.path.join( folder, '3-' + manifest + '-prepared_files.tsv' ), 'w' ) as output_file:
    output_file.write( 'Dataset_Identifier (x)\tKind (x)\tPrepared_Path (x)\tPrepared_Checksum (x)\n' )
    for identifier, kind, path in files:
        output_file.write( '\t'.join( [ identifier, kind, path, prepare.checksum_of_file( os.path.join( copies, path ) ) ] ) + '\n' )
with open( os.path.join( folder, '4-' + manifest + '-prepared_datasets.tsv' ), 'w' ) as output_file:
    output_file.write( '\t'.join( name + ' (x)' for name in ( 'Dataset_Identifier', 'Dataset_Kind', 'Prepared_Path', 'Number_Of_Images', 'First_Image', 'Last_Image', 'Number_Of_Usable_Images', 'Width_In_Pixels_As_Shown', 'Height_In_Pixels_As_Shown',
                                                              'Manifest_Added_File_Name', 'Manifest_Camera_Number', 'Manifest_Number_Of_Individuals', 'Manifest_Interval_Between_Images_In_Seconds', 'Manifest_Interval_Status', 'Manifest_Data_Quality', 'Manifest_data_split', 'Manifest_individuals_set' ) ) + '\n' )
    for identifier, kind, path, number, first, last, name in ( ( 'cabbage_outside_data_0000000001', 'Image_Set', 'cabbage_outside_data_0000000001-prepared', 8, 2, 8, 'a set (2.5K)/images' ),
                                                               ( 'cabbage_outside_data_0000000002', 'Video', 'cabbage_outside_data_0000000002-prepared.MOV', 30, 1, 30, 'plain.MOV' ),
                                                               ( 'cabbage_outside_data_0000000003', 'Video', 'cabbage_outside_data_0000000003-prepared.MOV', 30, 1, 30, 'located.MOV' ) ):
        output_file.write( '\t'.join( [ identifier, kind, path, str( number ), str( first ), str( last ), str( last - first + 1 ), '320', '240', name, '1', '3', '7', 'Nominal', 'High', { '1': 'train', '2': 'train', '3': 'test' }[ identifier[ -1 ] ], 'individuals_set_smith_1' ] ) + '\n' )
