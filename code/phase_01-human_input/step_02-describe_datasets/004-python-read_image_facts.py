#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: read what each imported image says about itself (size, format, orientation tag, time taken, camera) with Pillow, for single images and for every image of each sequential image set, and summarize each set
# Human: Eric Edsinger
# 2026-11-24: in step 2, describe datasets: the selected datasets only (Eric).
# 2026-11-22: HEIC facts as stored; time zones +HHMM, Z or blank; DateTimeDigitized, never DateTime; large images; median once; safe values; exiftool failures stop (reviews of 2026-11-21 and 2026-11-22, decided by Eric).

"""
CABBAGE phase 1, step 2, script 004: read the facts of each image

For non-programmers: for every single image and every image of every image set, Pillow reads the
image header and its EXIF metadata (it does not decode the pixels, so this is quick). HEIC images
are read with pillow-heif. It records the size, the format, the orientation tag, the time the
image was taken and the camera, where the file has them.

For an image set, the template gets one summary row: whether all images have the same size and
format, the first and last times taken, and the interval between images worked out from those
times (median, smallest and largest). Every image's own facts go in a table per set, in image
order, for later steps.

Times taken: EXIF DateTimeOriginal, with its fraction of a second (SubSecTimeOriginal) and its
time zone (OffsetTimeOriginal) where present; DateTimeDigitized (with its own fraction and zone)
otherwise. EXIF DateTime is never used: it is when the file was last changed, not when the image
was taken (Eric, 2026-11-22; on that day no image of this study had DateTime alone). A time zone is
read as +HH:MM, +HHMM or Z; a blank or other value counts as no time zone, and the time is kept.
Times in UTC are written to the millisecond where the image gives a fraction of a second. Without a fraction of a second
the times are whole seconds, so an interval worked out from them is only good to about a second.
Image_Time_Precision says, for a set, how many images give a fraction of a second and a time zone;
script 006 fills in an interval from these times only if every image gives a fraction. Times with
and without a time zone cannot be compared, so for a set mixing them no interval is worked out
(review 2026-11-21, findings 2.8 and 2.13).

HEIC images: pillow-heif turns the picture as its orientation tag says and resets the tag to 1.
The size and orientation tag recorded here are as stored, like every other format: the tag from
pillow-heif's original_orientation, and the size turned back for tags 5 to 8 (reviews of
2026-11-22; on that day 109 of this study's 303 HEIC images were stored turned).

Location: whether an image holds the place it was taken (EXIF GPS, or GPS in its XMP). Only yes or no is recorded, for a set how
many of its images do, never the place (Eric, 2026-11-24).

Very large images (over Pillow's limit of about 179 million pixels) are read too: only headers
are read, so the limit, which guards against decoding huge images, does not apply.

An image that cannot be read is recorded with the problem; the step does not stop. A set none of
whose images can be read says so, instead of "varies".

Every value written is made safe for one table cell (no tabs or line breaks), and file paths in
problem texts are written relative to the project, so no home folder appears.

Live Photos: an iPhone Live Photo is a still and a short movie, linked by the same ContentIdentifier
tag in both files. This script reads that tag (with exiftool) from every single image and every video,
and pairs a still with a movie when exactly one of each shares it. The pairs go into
4-live_photo_pairs.tsv, and each still's row names its movie. If exiftool's output cannot be read,
or leaves out a file it was given, the script stops: missing pairs would otherwise go unnoticed.

Multi-picture JPEGs: what Pillow calls "MPO" is a JPEG holding more than one picture. iPhone JPEGs hold
the photo and an HDR gain map; their format is written "JPEG with an HDR gain map" (Eric, 2026-11-21).

Usage (normally called by the Snakefile):
    python3 004-python-read_image_facts.py --input_project_root ../../../.. --input_rows output/2-output/2-rows_of_the_selection.tsv \
        --input_cores 8 --output_table output/4-output/4-image_facts.tsv --output_set_folder output/4-output/4-image_set_images \
        --output_live_photo_pairs output/4-output/4-live_photo_pairs.tsv
"""

import argparse
import collections
import concurrent.futures
import datetime
import json
import os
import re
import statistics
import subprocess
import sys

from PIL import Image
import pillow_heif

Image.MAX_IMAGE_PIXELS = None   # headers only: nothing is decoded, so the guard against huge decodes is not needed

MAP_RELATIVE_PATH = os.path.join( 'human', 'input', 'imported', 'human_input_identifiers.tsv' )
EXIF_POINTER = 0x8769
GPS_POINTER = 0x8825
TAGS = { 'orientation': 274, 'make': 271, 'model': 272, 'date_time_original': 36867, 'date_time_digitized': 36868,
         'offset_time_original': 36881, 'offset_time_digitized': 36882, 'subsec_time_original': 37521, 'subsec_time_digitized': 37522 }

SUMMARY_COLUMNS = [
    'Identifier (the image or image set, as in the template)',
    'Width_In_Pixels (as stored, before any orientation tag is applied; for a set, if every image has the same size)',
    'Height_In_Pixels (as stored, before any orientation tag is applied; for a set, if every image has the same size)',
    'Format_Or_Codec (image format; for a set, if every image has the same format)',
    'Orientation_Tag (EXIF orientation: 1 = as stored, 3 = turned 180 degrees, 6 = turned 90 degrees clockwise, 8 = turned 90 degrees counterclockwise, 2, 4, 5 and 7 mirrored; empty if none)',
    'Recording_Start_As_Recorded (time the image, or a set\'s first image, was taken, as the file gives it)',
    'Recording_Start_UTC (the same time in UTC, where the file gives its time zone)',
    'Recording_End_UTC (for a set: time its last image was taken, in UTC)',
    'Camera (make and model the files name)',
    'Number_Of_Images_With_Time (for a set: how many of its images give the time they were taken)',
    'Image_Times_In_Order (for a set: Yes if every image was taken after the one before it, in image order)',
    'Interval_From_Image_Times_Median_In_Seconds (for a set: median time between consecutive images, from the times taken)',
    'Interval_From_Image_Times_Range_In_Seconds (for a set: smallest and largest time between consecutive images)',
    'Number_Of_Possible_Gaps (for a set: intervals more than 1.5 times the median, which may be missing images or a pause in recording)',
    'Image_Time_Precision (for a set: how many of the images with a time give a fraction of a second, and how many a time zone)',
    'Image_Set_Consistency (for a set: whether every image has the same size, format and orientation tag; the variants if not)',
    'Holds_Location (Yes if the image holds the location where it was taken, No if not, for a set with how many of its images do; never the location itself)',
    'Live_Photo_Pair (for a single image: the identifier of its Live Photo movie, matched by Apple\'s ContentIdentifier tag; empty if none)',
    'Read_Problem (why an image could not be read, or how many images of a set could not be; empty if all were read)',
]
PAIR_COLUMNS = [ 'Still_Identifier (the Live Photo still)', 'Movie_Identifier (its movie)', 'Content_Identifier (Apple\'s ContentIdentifier tag, the same in both files)' ]
IMAGE_COLUMNS = [
    'Image_Number (position in the set, from 1)', 'Identifier (of the image, from the map)', 'Added_File_Name (from the map)',
    'Width_In_Pixels', 'Height_In_Pixels', 'Format', 'Orientation_Tag (EXIF orientation; empty if none)',
    'Time_Taken_As_Recorded (EXIF; empty if none)', 'Time_Taken_UTC (where the file gives its time zone)',
    'Time_Taken_In_Seconds (seconds since 1970-01-01, UTC where the time zone is known, otherwise as recorded)',
    'Read_Problem (empty if read)',
]


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def clean( value, project_root ):
    """A value safe for one table cell: no tabs or line breaks, and paths relative to the project (no home folder)."""
    for root in sorted( { project_root.rstrip( os.sep ), os.path.abspath( project_root ) }, key = len, reverse = True ):
        value = value.replace( root + os.sep, '' )
    return ' '.join( value.replace( '\t', ' ' ).splitlines() )


def write_table( path, headers, rows, project_root ):
    with open( path, 'w' ) as output_file:
        output_file.write( '\t'.join( headers ) + '\n' )
        for row in rows:
            output_file.write( '\t'.join( clean( value, project_root ) for value in row ) + '\n' )


def multi_picture_label( image ):
    """Name a multi-picture JPEG (Pillow's "MPO") by what its extra picture is (Eric, 2026-11-21).

    iPhone JPEGs hold the photo and, as a second picture, an HDR gain map (Apple's metadata names it
    urn:com:apple:photo:2020:aux:hdrgainmap): a half-size grayscale map that tells an HDR screen how much
    brighter to show each part. The photo is the first picture, which is what is read here. After seek( 1 ),
    Pillow gives the second picture's own XMP (checked on this study's iPhone JPEGs, 2026-11-21: only the
    second picture's XMP names the gain map).
    """
    count = getattr( image, 'n_frames', 1 )
    try:
        image.seek( 1 )
        extra = image.info.get( 'xmp', b'' )
        extra = extra.decode( 'utf-8', 'replace' ) if isinstance( extra, bytes ) else str( extra )
        image.seek( 0 )
    except Exception:
        extra = ''
    if count == 2 and 'hdrgainmap' in extra.lower():
        return 'JPEG with an HDR gain map'
    return 'JPEG with ' + str( count ) + ' pictures (multi-picture)'


def read_live_photo_pairs( stills, movies ):
    """Pair Live Photo stills with their movies by Apple's ContentIdentifier tag (read with exiftool), not by name.

    stills and movies are lists of ( identifier, path ). Returns [ ( still identifier, movie identifier, content identifier ) ].
    """
    identifiers___content = {}
    entries = stills + movies
    for start in range( 0, len( entries ), 500 ):
        chunk = entries[ start : start + 500 ]
        result = subprocess.run( [ 'exiftool', '-j', '-q', '-fast', '-ContentIdentifier' ] + [ path for _, path in chunk ], capture_output = True, text = True )
        try:
            records = json.loads( result.stdout )
        except ValueError:
            records = None
        # exiftool gives a record for every file it could open, also one it cannot read; it leaves out only files it could
        # not open. Either failure would lose Live Photo pairs without a word (review 2026-11-21, finding 2.14).
        returned_paths = { record.get( 'SourceFile' ) for record in records or [] }
        missing = [ path for _, path in chunk if path not in returned_paths ]
        if records is None or missing:
            stop( [ 'exiftool did not read every file it was given, so Live Photo pairs cannot be found reliably (exit code ' + str( result.returncode ) + ').',
                    'Files left out: ' + str( len( missing ) ) + ( ', for example ' + missing[ 0 ] if missing else '' ),
                    'exiftool said: ' + ( ' '.join( result.stderr.split() )[ : 300 ] or 'nothing' ) ] )
        paths___content = { record.get( 'SourceFile' ): str( record.get( 'ContentIdentifier', '' ) ) for record in records }
        for identifier, path in chunk:
            if paths___content.get( path ):
                identifiers___content[ identifier ] = paths___content[ path ]
    still_identifiers = { identifier for identifier, _ in stills }
    content___stills, content___movies = collections.defaultdict( list ), collections.defaultdict( list )
    for identifier, content in identifiers___content.items():
        ( content___stills if identifier in still_identifiers else content___movies )[ content ].append( identifier )
    pairs = []
    for content, still_list in content___stills.items():
        if len( still_list ) == 1 and len( content___movies.get( content, [] ) ) == 1:
            pairs.append( ( still_list[ 0 ], content___movies[ content ][ 0 ], content ) )
    return sorted( pairs )


def time_zone( text ):
    """A datetime.timezone from an EXIF offset (+HH:MM, +HHMM or Z), or None for a blank or other value."""
    text = text.strip()
    if text == 'Z':
        return datetime.timezone.utc
    match = re.match( r'^([+-])([0-9]{2}):?([0-9]{2})$', text )
    if not match:
        return None
    sign = -1 if match.group( 1 ) == '-' else 1
    return datetime.timezone( sign * datetime.timedelta( hours = int( match.group( 2 ) ), minutes = int( match.group( 3 ) ) ) )


def read_one_image( path ):
    """Return width, height, format, orientation, time as recorded, time UTC, seconds, camera, problem,
    then whether the time has a fraction of a second, whether it has a time zone and whether the image holds a location ('Yes' or '')."""
    try:
        with Image.open( path ) as image:
            width, height = image.size
            image_format = image.format or ''
            exif = image.getexif()
            exif_inner = exif.get_ifd( EXIF_POINTER ) if exif else {}
            gps = exif.get_ifd( GPS_POINTER ) if exif else {}
            xmp = image.info.get( 'xmp', b'' )
            location = 'Yes' if 2 in gps or 4 in gps or b'GPSLatitude' in ( xmp if isinstance( xmp, bytes ) else str( xmp ).encode( errors = 'replace' ) ) else ''
            if image_format == 'MPO':
                image_format = multi_picture_label( image )
            stored_orientation = image.info.get( 'original_orientation' ) if image_format == 'HEIF' else None
    except Exception as error:
        return [ '', '', '', '', '', '', '', '', type( error ).__name__ + ': ' + str( error )[ : 300 ], '', '', '' ]
    values = {}
    for name, tag in TAGS.items():
        value = exif_inner.get( tag, exif.get( tag, '' ) if exif else '' )
        values[ name ] = value.decode( errors = 'replace' ) if isinstance( value, bytes ) else str( value ).strip( '\x00 ' )
    if stored_orientation:
        # pillow-heif has turned the picture and reset the tag: give the size and tag as stored
        values[ 'orientation' ] = str( stored_orientation )
        if int( stored_orientation ) in ( 5, 6, 7, 8 ):
            width, height = height, width
    if values[ 'date_time_original' ]:
        time_text, subsec, offset = values[ 'date_time_original' ], values[ 'subsec_time_original' ], values[ 'offset_time_original' ]
    else:
        time_text, subsec, offset = values[ 'date_time_digitized' ], values[ 'subsec_time_digitized' ], values[ 'offset_time_digitized' ]
    subsec = subsec.strip()
    as_recorded = utc = seconds = ''
    if time_text:
        as_recorded = time_text + ( '.' + subsec if subsec else '' ) + ( ' ' + offset.strip() if offset.strip() else '' )
        try:
            moment = datetime.datetime.strptime( time_text, '%Y:%m:%d %H:%M:%S' )
            if subsec.isdigit():
                moment += datetime.timedelta( seconds = float( '0.' + subsec ) )
            zone = time_zone( offset )
            if zone is not None:
                moment_utc = moment.replace( tzinfo = zone ).astimezone( datetime.timezone.utc )
                utc = moment_utc.strftime( '%Y-%m-%d %H:%M:%S' ) + ( '.%03d' % ( moment_utc.microsecond // 1000 ) if subsec.isdigit() else '' ) + ' UTC'
                seconds = '%.3f' % moment_utc.timestamp()
            else:
                seconds = '%.3f' % moment.replace( tzinfo = datetime.timezone.utc ).timestamp()
        except ValueError:
            pass
    camera = ' '.join( value for value in ( values[ 'make' ], values[ 'model' ] ) if value )
    has_fraction = 'Yes' if seconds and subsec.isdigit() else ''
    has_zone = 'Yes' if utc else ''
    return [ str( width ), str( height ), image_format, values[ 'orientation' ], as_recorded, utc, seconds, camera, '', has_fraction, has_zone, location ]


def read_images( paths ):
    pillow_heif.register_heif_opener()
    return [ read_one_image( path ) for path in paths ]


def read_all( paths, cores ):
    chunks = [ paths[ index : index + 200 ] for index in range( 0, len( paths ), 200 ) ]
    results = []
    with concurrent.futures.ProcessPoolExecutor( max_workers = max( 1, cores ) ) as executor:
        for chunk_result in executor.map( read_images, chunks ):
            results.extend( chunk_result )
    return results


def same_or_varies( read, counter, position ):
    """For a set: the value its read images share, 'varies', or empty if none could be read."""
    return '' if not read else ( read[ 0 ][ position ] if len( counter ) == 1 else 'varies' )


def variants_text( counter ):
    return ', '.join( ( key or 'none' ) + ' (' + str( count ) + ')' for key, count in counter.most_common() )


def main():
    parser = argparse.ArgumentParser( description = 'Read the facts of each imported image with Pillow' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_rows', required = True )
    parser.add_argument( '--input_cores', type = int, default = 4 )
    parser.add_argument( '--output_table', required = True )
    parser.add_argument( '--output_set_folder', required = True )
    parser.add_argument( '--output_live_photo_pairs', required = True )
    arguments = parser.parse_args()
    input_folder = os.path.join( arguments.input_project_root, 'human', 'input' )

    single_images, set_identifiers, videos = [], [], []
    with open( arguments.input_rows, 'r' ) as input_file:
        input_file.readline()
        for line in input_file:
            parts = line.rstrip( '\n' ).split( '\t' )
            if parts[ 0 ] == 'Image':
                single_images.append( ( parts[ 1 ], os.path.join( input_folder, parts[ 5 ] ) ) )
            elif parts[ 0 ] == 'Video':
                videos.append( ( parts[ 1 ], os.path.join( input_folder, parts[ 5 ] ) ) )
            elif parts[ 0 ] == 'Image_Set':
                set_identifiers.append( parts[ 1 ] )

    set_identifiers___images = collections.defaultdict( list )
    with open( os.path.join( arguments.input_project_root, MAP_RELATIVE_PATH ), 'r' ) as input_file:
        input_file.readline()
        for line in input_file:
            parts = line.rstrip( '\n' ).split( '\t' )
            if parts[ 13 ] and parts[ 10 ] == 'Imported':
                set_identifiers___images[ parts[ 13 ].split( ' ' )[ 0 ] ].append( ( int( parts[ 0 ].rsplit( '_image_', 1 )[ 1 ] ), parts[ 0 ], parts[ 2 ], os.path.join( input_folder, parts[ 4 ] ) ) )

    set_images = [ image for set_identifier in set_identifiers for image in sorted( set_identifiers___images[ set_identifier ] ) ]
    results = read_all( [ path for _, path in single_images ] + [ image[ 3 ] for image in set_images ], arguments.input_cores )
    single_results, set_results = results[ : len( single_images ) ], results[ len( single_images ) : ]

    live_photo_pairs = read_live_photo_pairs( single_images, videos )
    stills___movies = { still: movie for still, movie, _ in live_photo_pairs }
    output_rows = []
    for ( identifier, _ ), result in zip( single_images, single_results ):
        width, height, image_format, orientation, as_recorded, utc, _, camera, problem = result[ : 9 ]
        output_rows.append( [ identifier, width, height, image_format, orientation, as_recorded, utc, '', camera, '', '', '', '', '', '', '',
                              '' if problem else result[ 11 ] or 'No', stills___movies.get( identifier, '' ), problem ] )

    os.makedirs( arguments.output_set_folder, exist_ok = True )
    position = 0
    for set_identifier in set_identifiers:
        images = sorted( set_identifiers___images[ set_identifier ] )
        image_results = set_results[ position : position + len( images ) ]
        position += len( images )
        write_table( os.path.join( arguments.output_set_folder, '4-' + set_identifier + '-images.tsv' ), IMAGE_COLUMNS,
                     [ [ str( number ), identifier, name ] + result[ 0 : 7 ] + [ result[ 8 ] ]
                       for ( number, identifier, name, _ ), result in zip( images, image_results ) ], arguments.input_project_root )

        read = [ result for result in image_results if not result[ 8 ] ]
        sizes = collections.Counter( result[ 0 ] + ' x ' + result[ 1 ] for result in read )
        formats = collections.Counter( result[ 2 ] for result in read )
        orientations = collections.Counter( result[ 3 ] for result in read )
        cameras = collections.Counter( result[ 7 ] for result in read )
        timed = [ result for result in image_results if result[ 6 ] ]
        with_fraction = sum( 1 for result in timed if result[ 9 ] )
        with_zone = sum( 1 for result in timed if result[ 10 ] )
        precision = ''
        if timed:
            precision = ( 'Fraction of a second: ' + str( with_fraction ) + ' of ' + str( len( timed ) ) +
                          '; time zone: ' + str( with_zone ) + ' of ' + str( len( timed ) ) )
            if len( timed ) < len( image_results ):
                precision += '; ' + str( len( image_results ) - len( timed ) ) + ' of ' + str( len( image_results ) ) + ' images have no time (no interval worked out)'
            if 0 < with_zone < len( timed ):
                precision += ' (no interval worked out: times with and without a time zone cannot be compared)'
        in_order = median = interval_range = gaps = ''
        if len( timed ) == len( image_results ) and len( timed ) > 1 and with_zone in ( 0, len( timed ) ):
            seconds = [ float( result[ 6 ] ) for result in timed ]
            differences = [ later - earlier for earlier, later in zip( seconds, seconds[ 1 : ] ) ]
            in_order = 'Yes' if all( difference > 0 for difference in differences ) else 'No'
            median_value = statistics.median( differences )   # once: per difference it took minutes on large sets
            median = '%.3f' % median_value
            interval_range = '%.3f to %.3f' % ( min( differences ), max( differences ) )
            gaps = str( sum( 1 for difference in differences if difference > 1.5 * median_value ) )
        consistent = len( sizes ) == 1 and len( formats ) == 1 and len( orientations ) == 1
        if not read:
            consistency = 'Not known: none of its images could be read'
        elif consistent:
            consistency = 'Same size, format and orientation tag' + ( ' (of the images that could be read)' if len( read ) < len( image_results ) else '' )
        else:
            consistency = 'Varies: sizes ' + variants_text( sizes ) + '; formats ' + variants_text( formats ) + '; orientation tags ' + variants_text( orientations )
        problems = len( image_results ) - len( read )
        first, last = image_results[ 0 ], image_results[ -1 ]
        output_rows.append( [
            set_identifier,
            same_or_varies( read, sizes, 0 ),
            same_or_varies( read, sizes, 1 ),
            same_or_varies( read, formats, 2 ),
            same_or_varies( read, orientations, 3 ),
            first[ 4 ], first[ 5 ], last[ 5 ],
            variants_text( cameras ) if len( cameras ) > 1 else ( read[ 0 ][ 7 ] if read else '' ),
            str( len( timed ) ), in_order, median, interval_range, gaps, precision, consistency,
            '' if not read else 'No' if not any( result[ 11 ] for result in read ) else 'Yes (' + str( sum( 1 for result in read if result[ 11 ] ) ) + ' of ' + str( len( image_results ) ) + ' images)', '',
            ( str( problems ) + ' of ' + str( len( image_results ) ) + ' images could not be read, for example: ' +
              next( result[ 8 ] for result in image_results if result[ 8 ] ) ) if problems else '',
        ] )

    write_table( arguments.output_live_photo_pairs, PAIR_COLUMNS, [ list( pair ) for pair in live_photo_pairs ], arguments.input_project_root )
    print( 'Found ' + str( len( live_photo_pairs ) ) + ' Live Photo pairs (still and movie with the same ContentIdentifier)' )
    os.makedirs( os.path.dirname( arguments.output_table ) or '.', exist_ok = True )
    write_table( arguments.output_table, SUMMARY_COLUMNS, output_rows, arguments.input_project_root )
    problems = sum( 1 for row in output_rows if row[ -1 ] )
    print( 'Read ' + str( len( single_images ) ) + ' single images and ' + str( len( set_images ) ) + ' images in ' + str( len( set_identifiers ) ) +
           ' image sets (' + str( problems ) + ' rows with read problems)' )
    print( 'Wrote ' + arguments.output_table + ' and ' + arguments.output_set_folder + '/' )


if __name__ == '__main__':
    main()
