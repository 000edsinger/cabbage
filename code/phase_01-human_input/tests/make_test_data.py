#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: make the made-up test data for the phase 1 step 1 tests: tiny videos with and without Apple's recording time and with a rotation tag, an unreadable video, a time-lapse image set with EXIF times (one turned image, one gap), sets with whole-second times and no time zone (a name with spaces and brackets), no readable image, or mixed time zones, Skyflow-like exports (config.plist, frames.dat with two recording segments, images and previews; one of a single image; one whose frames.dat does not match its images; one with another record size; one with an unreadable config.plist), sets turned, in reverse time order, or with one image without a time, videos turned both ways and with two streams, a turned HEIC, EXIF time zones written +HHMM or blank, single images (PNG, HEIC, a multi-picture JPEG, one with an HDR gain map, an unreadable one) and other files
# Human: Eric Edsinger
#
# Usage (called by RUN-test_step_01-select_datasets.sh, RUN-test_step_02-describe_datasets.sh and RUN-test_step_03-verify_datasets.sh):
#     python3 make_test_data.py <folder that becomes human/input/added/outside_data>

import datetime
import os
import plistlib
import struct
import subprocess
import sys

from PIL import Image
import pillow_heif

EXIF_POINTER = 0x8769
GAIN_MAP_XMP = ( b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
                 b'<rdf:Description rdf:about="" xmlns:apdi="http://ns.apple.com/pixeldatainfo/1.0/"'
                 b' apdi:AuxiliaryImageType="urn:com:apple:photo:2020:aux:hdrgainmap"/></rdf:RDF></x:xmpmeta>' )


def image_with_times( path, local_time, offset = '-07:00', orientation = 1, size = ( 64, 48 ), color = 'gray', fraction = True, location = False ):
    """A small JPEG with EXIF DateTimeOriginal and, unless left out, its fraction of a second and its time zone."""
    image = Image.new( 'RGB', size, color )
    exif = image.getexif()
    exif[ 0x0112 ] = orientation
    exif[ 0x010F ] = 'Test'
    exif[ 0x0110 ] = 'Camera'
    inner = exif.get_ifd( EXIF_POINTER )
    inner[ 36867 ] = local_time.strftime( '%Y:%m:%d %H:%M:%S' )
    if fraction:
        inner[ 37521 ] = '%03d' % ( local_time.microsecond // 1000 )
    if offset:
        inner[ 36881 ] = offset
    if location:
        exif.get_ifd( 0x8825 ).update( { 1: 'N', 2: ( 48.0, 32.0, 45.0 ), 3: 'W', 4: ( 123.0, 0.0, 45.0 ) } )
    image.save( path, exif = exif, quality = 90 )


def video( path, frames = 20, metadata = (), rotation = None, two_streams = False ):
    command = [ 'ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=64x48:rate=30', '-frames:v', str( frames ), '-pix_fmt', 'yuv420p' ]
    if two_streams:
        command += [ '-map', '0:v', '-map', '0:v' ]
    apple = any( key.startswith( 'com.apple' ) for key, _ in metadata )
    for key, value in metadata:
        if not ( apple and key == 'creation_time' ):
            command += [ '-metadata', key + '=' + value ]
    if apple:
        command += [ '-movflags', 'use_metadata_tags' ]
    target = path if rotation is None else path + '.unrotated.mov'
    subprocess.run( command + [ target ], check = True )
    if apple and any( key == 'creation_time' for key, _ in metadata ):
        # with Apple's tags, ffmpeg keeps creation_time only when it is written in a second pass
        subprocess.run( [ 'ffmpeg', '-v', 'error', '-y', '-i', target, '-c', 'copy', '-map_metadata', '0', '-metadata',
                          'creation_time=' + dict( metadata )[ 'creation_time' ], '-movflags', 'use_metadata_tags', target + '.second.mov' ], check = True )
        os.replace( target + '.second.mov', target )
    if rotation is not None:
        subprocess.run( [ 'ffmpeg', '-v', 'error', '-y', '-display_rotation:v:0', str( rotation ), '-i', target, '-c', 'copy', path ], check = True )
        os.remove( target )


def skyflow_export( folder, capture_seconds, segments = None, previews = False, image_time_zone = True, image_times = True, number_of_images = None ):
    """A Skyflow-like export: config.plist, frames.dat (a 4-byte record size, then 56-byte records), images/ and, if asked, previews/."""
    os.makedirs( os.path.join( folder, 'images' ), exist_ok = True )
    first_utc = datetime.datetime( 2025, 8, 24, 20, 21, 0, tzinfo = datetime.timezone.utc )
    apple_reference = datetime.datetime( 2001, 1, 1, tzinfo = datetime.timezone.utc )
    with open( os.path.join( folder, 'config.plist' ), 'wb' ) as output_file:
        plistlib.dump( { 'captureSettings': { 'interval': 3.0, 'format': 'jpeg' }, 'frameCount': len( capture_seconds ), 'version': '2.05',
                         'date': datetime.datetime( 2025, 8, 24, 20, 21, 0 ) }, output_file )
    records = struct.pack( '<i', 56 )
    for index, seconds in enumerate( capture_seconds ):
        moment = first_utc + datetime.timedelta( seconds = seconds )
        records += struct.pack( '<iidf', index, segments[ index ] if segments else 0, ( moment - apple_reference ).total_seconds(), 3.0 ) + bytes( 36 )
    with open( os.path.join( folder, 'frames.dat' ), 'wb' ) as output_file:
        output_file.write( records )
    if previews:
        os.makedirs( os.path.join( folder, 'previews' ), exist_ok = True )
    for number in range( 1, ( number_of_images or len( capture_seconds ) ) + 1 ):
        image_path = os.path.join( folder, 'images', 'SF_%06d.jpg' % number )
        if image_times:
            seconds = capture_seconds[ min( number, len( capture_seconds ) ) - 1 ]
            local = ( first_utc + datetime.timedelta( seconds = seconds ) ).astimezone( datetime.timezone( datetime.timedelta( hours = -7 ) ) ).replace( tzinfo = None )
            image_with_times( image_path, local, size = ( 80, 45 ), offset = '-07:00' if image_time_zone else None )
        else:
            Image.new( 'RGB', ( 80, 45 ), 'gray' ).save( image_path )
        if previews:
            Image.new( 'RGB', ( 40, 22 ), 'gray' ).save( os.path.join( folder, 'previews', 'SF_%06d.jpg' % number ) )


def main():
    root = sys.argv[ 1 ]
    pillow_heif.register_heif_opener()
    for folder in ( 'videos', 'timelapse_A', 'singles', 'documents',
                    'timelapse B (2.5K)/images', 'unreadable_set', 'mixed_zone_set' ):
        os.makedirs( os.path.join( root, folder ), exist_ok = True )

    # Videos: a phone video (Apple's recording time), an exported time-lapse (only a file creation time), a turned video, an unreadable one
    video( os.path.join( root, 'videos', 'phone_clip.MOV' ), metadata = ( ( 'com.apple.quicktime.creationdate', '2025-05-17T17:44:42-0700' ),
                                                                          ( 'com.apple.quicktime.make', 'Apple' ), ( 'com.apple.quicktime.model', 'Test Phone' ),
                                                                          ( 'creation_time', '2025-05-18T01:00:00.000000Z' ) ) )
    video( os.path.join( root, 'videos', 'exported_timelapse.MOV' ), metadata = ( ( 'creation_time', '2025-08-21T17:09:27.000000Z' ), ) )
    video( os.path.join( root, 'videos', 'located_clip.MOV' ), metadata = ( ( 'com.apple.quicktime.location.ISO6709', '+48.5459-123.0126+000/' ), ), frames = 21 )
    video( os.path.join( root, 'videos', 'portrait_clip.MOV' ), rotation = 90 )   # ffmpeg's display_rotation is counterclockwise: 270 clockwise
    video( os.path.join( root, 'videos', 'phone_portrait.MOV' ), rotation = -90 )   # as a portrait phone video: 90 clockwise
    video( os.path.join( root, 'videos', 'two_streams.mp4' ), two_streams = True )
    with open( os.path.join( root, 'videos', 'broken_clip.MOV' ), 'wb' ) as output_file:   # a video ffprobe cannot read
        output_file.write( b'this is not a video' )

    # A time-lapse image set: 7 seconds apart, a 30-second gap before the last image, image 4 turned (orientation 6)
    start = datetime.datetime( 2025, 8, 21, 11, 0, 0 )
    for number, seconds in enumerate( ( 0, 7, 14, 21, 28, 58 ), start = 1 ):
        image_with_times( os.path.join( root, 'timelapse_A', 'IMG_%04d.jpg' % number ), start + datetime.timedelta( seconds = seconds ),
                          orientation = 6 if number == 4 else 1, location = number in ( 2, 3 ) )

    # A set named with spaces and brackets, as real exports are: whole-second times, no time zone, 7 seconds apart
    for number in range( 1, 5 ):
        image_with_times( os.path.join( root, 'timelapse B (2.5K)', 'images', 'IMG %04d.jpg' % number ), start + datetime.timedelta( seconds = 7 * number ),
                          offset = None, fraction = False )
    # A set none of whose images can be read, and a set mixing times with and without a time zone
    for number in range( 1, 3 ):
        with open( os.path.join( root, 'unreadable_set', 'IMG_%04d.jpg' % number ), 'wb' ) as output_file:
            output_file.write( b'not an image ' + bytes( [ number ] ) )
    for number in range( 1, 4 ):
        image_with_times( os.path.join( root, 'mixed_zone_set', 'IMG_%04d.jpg' % number ), start + datetime.timedelta( seconds = 7 * number ),
                          offset = None if number == 2 else '-07:00' )

    # Sets for the report: every image turned (tag 6); times in reverse order; one image of three without a time
    os.makedirs( os.path.join( root, 'turned_set' ), exist_ok = True )
    os.makedirs( os.path.join( root, 'reversed_set' ), exist_ok = True )
    os.makedirs( os.path.join( root, 'one_without_time_set' ), exist_ok = True )
    for number in range( 1, 4 ):
        image_with_times( os.path.join( root, 'turned_set', 'IMG_%04d.jpg' % number ), start + datetime.timedelta( seconds = 5 * number ), orientation = 6 )
        image_with_times( os.path.join( root, 'reversed_set', 'IMG_%04d.jpg' % number ), start - datetime.timedelta( seconds = 5 * number ) )
        if number == 2:
            Image.new( 'RGB', ( 64, 48 ), 'gray' ).save( os.path.join( root, 'one_without_time_set', 'IMG_%04d.jpg' % number ) )
        else:
            image_with_times( os.path.join( root, 'one_without_time_set', 'IMG_%04d.jpg' % number ), start + datetime.timedelta( seconds = 5 * number ) )

    # A Skyflow-like export: 5 images 3 seconds apart, a pause before image 4 (a new recording segment)
    skyflow_export( os.path.join( root, 'skyflow_export' ), ( 0.0, 3.0, 6.0, 37.6, 40.6 ), segments = ( 0, 0, 0, 1, 1 ), previews = True )
    # A Skyflow-like export of one image, whose EXIF time has no time zone: no interval, and no comparison with the EXIF time
    skyflow_export( os.path.join( root, 'skyflow_one_image' ), ( 0.0, ), image_time_zone = False )
    # A Skyflow-like export whose frames.dat has fewer records than the set has images, and whose images have no times:
    # only the interval setting (3 seconds) can be used
    skyflow_export( os.path.join( root, 'skyflow_wrong_count' ), ( 0.0, 3.0 ), number_of_images = 3, image_times = False )
    # A Skyflow-like export whose frames.dat has another record size, and one whose config.plist cannot be read
    skyflow_export( os.path.join( root, 'skyflow_bad_layout' ), ( 0.0, 3.0 ) )
    with open( os.path.join( root, 'skyflow_bad_layout', 'frames.dat' ), 'r+b' ) as output_file:
        output_file.write( struct.pack( '<i', 48 ) )
    skyflow_export( os.path.join( root, 'skyflow_bad_plist' ), ( 0.0, 3.0 ) )
    with open( os.path.join( root, 'skyflow_bad_plist', 'config.plist' ), 'wb' ) as output_file:
        output_file.write( b'this is not a property list' )

    # Single images: PNG, HEIC, a multi-picture JPEG (Pillow reads it as MPO), an unreadable file
    Image.new( 'RGB', ( 32, 24 ), 'green' ).save( os.path.join( root, 'singles', 'photo.png' ) )
    Image.new( 'RGB', ( 32, 24 ), 'blue' ).save( os.path.join( root, 'singles', 'photo.heic' ) )
    Image.new( 'RGB', ( 32, 24 ), 'red' ).save( os.path.join( root, 'singles', 'multi_picture.jpg' ), format = 'MPO', save_all = True,
                                                 append_images = [ Image.new( 'L', ( 16, 12 ), 128 ) ] )
    # EXIF time zones written +HHMM, and blank (the EXIF placeholder for an unknown zone): the time is kept either way
    image_with_times( os.path.join( root, 'singles', 'zone_compact.jpg' ), datetime.datetime( 2025, 8, 21, 11, 0, 0, 250000 ), offset = '-0700' )
    image_with_times( os.path.join( root, 'singles', 'zone_blank.jpg' ), datetime.datetime( 2025, 8, 21, 11, 0, 0, 250000 ), offset = '   :  ' )
    # A HEIC stored turned (orientation 6): pillow-heif turns it when reading; the facts must be as stored (32 x 24, tag 6)
    heic_exif = Image.Exif()
    heic_exif[ 0x0112 ] = 6
    Image.new( 'RGB', ( 32, 24 ), 'purple' ).save( os.path.join( root, 'singles', 'turned.heic' ), exif = heic_exif.tobytes() )
    # Like an iPhone JPEG: the second picture is an HDR gain map, named in that picture's own XMP (not the first's)
    gain_map = Image.new( 'L', ( 16, 12 ), 128 )
    gain_map.encoderinfo = { 'xmp': GAIN_MAP_XMP }
    Image.new( 'RGB', ( 32, 24 ), 'orange' ).save( os.path.join( root, 'singles', 'hdr_photo.jpg' ), format = 'MPO', save_all = True, append_images = [ gain_map ] )
    with open( os.path.join( root, 'singles', 'broken.jpg' ), 'wb' ) as output_file:
        output_file.write( b'this is not a JPEG' )

    # Other files: a table, a document, a text file (deleted after the first import, so it is retired) and an unknown kind
    with open( os.path.join( root, 'documents', 'table.tsv' ), 'w' ) as output_file:
        output_file.write( 'a\tb\n1\t2\n' )
    with open( os.path.join( root, 'documents', 'report.pdf' ), 'wb' ) as output_file:
        output_file.write( b'%PDF-1.4 test' )
    with open( os.path.join( root, 'documents', 'old_notes.txt' ), 'w' ) as output_file:
        output_file.write( 'notes to be deleted\n' )
    with open( os.path.join( root, 'documents', 'measurements.dat' ), 'wb' ) as output_file:
        output_file.write( b'\x00\x01\x02' )


if __name__ == '__main__':
    main()
