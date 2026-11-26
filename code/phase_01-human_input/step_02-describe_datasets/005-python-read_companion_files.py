#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: read companion files that recording apps write beside an image set (first: Skyflow time-lapse exports) for the capture interval setting and each image's capture time
# Human: Eric Edsinger
# 2026-11-24: in step 2, describe datasets: the selected datasets only (Eric).
# 2026-11-22: no interval for one image; comparison only with a time zone; frameCount compared; safe values (reviews of 2026-11-21 and 2026-11-22, decided by Eric).

"""
CABBAGE phase 1, step 2, script 005: read companion files of image sets

For non-programmers: some recording apps write files beside their images that say how and when
the images were taken. This script looks for known ones next to each image set and reads them.
Each reader says exactly what it read. A set with no known companion files is simply left out.
The companion files themselves are not datasets, so they are looked up among everything imported, not in the selection.

Readers so far:

- Skyflow (time-lapse app) exports: a folder holding config.plist, frames.dat and the image
  folders images/ and previews/.
  - config.plist (an Apple property list) gives the capture interval setting, the number of
    images (compared with frames.dat; a difference is noted in Companion_Source) and the app
    version.
  - frames.dat gives each image's capture time. Its layout is not published. It was worked out by
    Claude on 2026-11-21 from the files and checked against the EXIF times of the images: a
    4-byte record size (56), then one 56-byte record per image, holding the image index (4-byte
    integer), a recording segment number (4-byte integer), the capture time (8-byte float,
    seconds since 2001-01-01 UTC) and the interval setting (4-byte float); the rest of each
    record was zero in every file read. The segment number is inferred: in the 2025-08-25 export
    it changes from 0 to 1 at image 4627, exactly where the EXIF times show a 31.6-second pause.
    This script checks that the record size is 56, that the indexes run 0, 1, 2, ..., and that
    the number of records equals the number of images in the set. Where
    the images also carry EXIF times with a time zone (script 004), it reports how far the two
    disagree. EXIF times without a time zone are not compared: they are local times, and the
    capture times are UTC (review 2026-11-21, finding 2.13).

A set of one image has no interval: the interval columns are left empty, never 0 (finding 2.8).
Every value written is made safe for one table cell, and file paths in problem texts are written
relative to the project.

Usage (normally called by the Snakefile):
    python3 005-python-read_companion_files.py --input_project_root ../../../.. --input_rows output/2-output/2-rows_of_the_selection.tsv \
        --input_all_rows output/2-output/2-rows_of_everything_imported.tsv \
        --input_image_set_folder output/4-output/4-image_set_images \
        --output_table output/5-output/5-companion_facts.tsv --output_set_folder output/5-output/5-image_set_capture_times
"""

import argparse
import datetime
import os
import plistlib
import statistics
import struct

APPLE_REFERENCE_DATE = datetime.datetime( 2001, 1, 1, tzinfo = datetime.timezone.utc )
FACT_COLUMNS = [
    'Identifier (the image set, as in the template)',
    'Companion_Source (which companion files were read, by identifier, and by which reader)',
    'Capture_Interval_Setting_In_Seconds (the interval the recording app was set to: a nominal value)',
    'Number_Of_Capture_Times (capture times found, one per image)',
    'Recording_Start_UTC (capture time of the first image)',
    'Recording_End_UTC (capture time of the last image)',
    'Interval_From_Capture_Times_Median_In_Seconds (median time between consecutive images, from the capture times)',
    'Interval_From_Capture_Times_Range_In_Seconds (smallest and largest time between consecutive images)',
    'Number_Of_Possible_Gaps (intervals more than 1.5 times the median)',
    'Recording_Segments (segments in the companion file and the image each starts at; a new segment is likely a pause and resume)',
    'Agreement_With_Image_Times (largest difference between these capture times and the images\' own EXIF times, where both exist)',
    'Companion_Problem (why the companion files could not be used; empty if they were)',
]
TIME_COLUMNS = [
    'Image_Number (position in the set, from 1)', 'Capture_Time_UTC (from the companion file)',
    'Capture_Time_In_Seconds (seconds since 1970-01-01 UTC)', 'Interval_Setting_In_Seconds (stored with this image)',
    'Recording_Segment (segment number stored with this image; inferred meaning)',
]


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


def count_text( count, one, many ):
    return str( count ) + ' ' + ( one if count == 1 else many )


def utc_text( moment ):
    return moment.strftime( '%Y-%m-%d %H:%M:%S.%f' )[ : -3 ] + ' UTC'


def read_skyflow( config_path, frames_path, number_of_images ):
    """Return ( facts, capture_times, problem ): facts as a dict, capture_times as [ ( utc, seconds, interval ) ]."""
    with open( config_path, 'rb' ) as input_file:
        config = plistlib.load( input_file )
    capture_settings = config.get( 'captureSettings', {} )
    facts = { 'interval_setting': str( capture_settings.get( 'interval', '' ) ), 'frame_count': config.get( 'frameCount', '' ), 'version': str( config.get( 'version', '' ) ) }
    with open( frames_path, 'rb' ) as input_file:
        data = input_file.read()
    if len( data ) < 4 or struct.unpack( '<i', data[ : 4 ] )[ 0 ] != 56 or ( len( data ) - 4 ) % 56 != 0:
        return facts, [], 'frames.dat does not have the expected layout (record size 56)'
    records = [ struct.unpack( '<iidf', data[ 4 + index * 56 : 4 + index * 56 + 20 ] ) for index in range( ( len( data ) - 4 ) // 56 ) ]
    if [ record[ 0 ] for record in records ] != list( range( len( records ) ) ):
        return facts, [], 'frames.dat record indexes do not run 0, 1, 2, ...'
    if len( records ) != number_of_images:
        return facts, [], 'frames.dat has ' + str( len( records ) ) + ' records but the set has ' + str( number_of_images ) + ' images'
    capture_times = []
    for _, segment, seconds_since_2001, interval in records:
        moment = APPLE_REFERENCE_DATE + datetime.timedelta( seconds = seconds_since_2001 )
        capture_times.append( ( utc_text( moment ), '%.3f' % moment.timestamp(), ( '%.3f' % interval ).rstrip( '0' ).rstrip( '.' ), str( segment ) ) )
    return facts, capture_times, ''


def main():
    parser = argparse.ArgumentParser( description = 'Read companion files of image sets' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_rows', required = True, help = 'the selected datasets' )
    parser.add_argument( '--input_all_rows', required = True, help = 'everything imported, to find the companion files in' )
    parser.add_argument( '--input_image_set_folder', required = True )
    parser.add_argument( '--output_table', required = True )
    parser.add_argument( '--output_set_folder', required = True )
    arguments = parser.parse_args()
    input_folder = os.path.join( arguments.input_project_root, 'human', 'input' )

    image_sets, added_paths___rows = [], {}
    with open( arguments.input_rows, 'r' ) as input_file:
        input_file.readline()
        for line in input_file:
            parts = line.rstrip( '\n' ).split( '\t' )
            if parts[ 0 ] == 'Image_Set':
                image_sets.append( parts )
    with open( arguments.input_all_rows, 'r' ) as input_file:
        input_file.readline()
        for line in input_file:
            parts = line.rstrip( '\n' ).split( '\t' )
            if parts[ 0 ] != 'Image_Set':
                added_paths___rows[ parts[ 2 ] ] = parts

    output_rows = []
    os.makedirs( arguments.output_set_folder, exist_ok = True )
    for image_set in image_sets:
        set_identifier, set_folder, number_of_images = image_set[ 1 ], image_set[ 2 ], int( image_set[ 16 ] )
        parent = os.path.dirname( set_folder )
        config_row = added_paths___rows.get( parent + '/config.plist' )
        frames_row = added_paths___rows.get( parent + '/frames.dat' )
        if not ( config_row and frames_row ):
            continue
        source = 'Skyflow export: config.plist ' + config_row[ 1 ] + ', frames.dat ' + frames_row[ 1 ] + ' (reader: script 005)'
        try:
            facts, capture_times, problem = read_skyflow( os.path.join( input_folder, config_row[ 5 ] ), os.path.join( input_folder, frames_row[ 5 ] ), number_of_images )
        except Exception as error:
            output_rows.append( [ set_identifier, source ] + [ '' ] * 9 + [ type( error ).__name__ + ': ' + str( error )[ : 300 ] ] )
            continue
        if problem:
            output_rows.append( [ set_identifier, source, facts[ 'interval_setting' ] ] + [ '' ] * 8 + [ problem ] )
            continue
        source += ', Skyflow version ' + facts[ 'version' ]
        if str( facts[ 'frame_count' ] ) not in ( '', str( len( capture_times ) ) ):
            source += '; config.plist gives ' + str( facts[ 'frame_count' ] ) + ' images, frames.dat ' + str( len( capture_times ) )
        write_table( os.path.join( arguments.output_set_folder, '5-' + set_identifier + '-capture_times.tsv' ), TIME_COLUMNS,
                     [ [ str( number ) ] + list( capture_time ) for number, capture_time in enumerate( capture_times, start = 1 ) ], arguments.input_project_root )
        seconds = [ float( capture_time[ 1 ] ) for capture_time in capture_times ]
        differences = [ later - earlier for earlier, later in zip( seconds, seconds[ 1 : ] ) ]
        median = statistics.median( differences ) if differences else None   # one image: no interval
        segment_starts = [ ( capture_times[ 0 ][ 3 ], 1 ) ] + [ ( capture_times[ index ][ 3 ], index + 1 ) for index in range( 1, len( capture_times ) ) if capture_times[ index ][ 3 ] != capture_times[ index - 1 ][ 3 ] ]
        segments = str( len( segment_starts ) ) + ( ': ' + ', '.join( 'segment ' + segment + ' from image ' + str( start ) for segment, start in segment_starts ) if len( segment_starts ) > 1 else '' )
        agreement = 'no image times to compare'
        image_table = os.path.join( arguments.input_image_set_folder, '4-' + set_identifier + '-images.tsv' )
        if os.path.exists( image_table ):
            with open( image_table, 'r' ) as input_file:
                input_file.readline()
                # Time_Taken_UTC (position 8, from 0) is filled only where the image gives its time zone; Time_Taken_In_Seconds is position 9
                image_times = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file ]
            pairs = [ ( float( image_time[ 9 ] ), capture_second ) for image_time, capture_second in zip( image_times, seconds ) if image_time[ 8 ] and image_time[ 9 ] ]
            without_zone = sum( 1 for image_time in image_times if image_time[ 9 ] and not image_time[ 8 ] )
            if pairs:
                largest = max( abs( image_second - capture_second ) for image_second, capture_second in pairs )
                agreement = 'largest difference %.3f seconds over %s' % ( largest, count_text( len( pairs ), 'image', 'images' ) )
                if without_zone:
                    agreement += '; ' + count_text( without_zone, 'image', 'images' ) + ' not compared (no time zone)'
            elif without_zone:
                agreement = 'not compared: the images\' times have no time zone (' + count_text( without_zone, 'image', 'images' ) + ')'

        output_rows.append( [
            set_identifier, source, facts[ 'interval_setting' ], str( len( capture_times ) ), capture_times[ 0 ][ 0 ], capture_times[ -1 ][ 0 ],
            '%.3f' % median if differences else '', ( '%.3f to %.3f' % ( min( differences ), max( differences ) ) ) if differences else '',
            str( sum( 1 for difference in differences if difference > 1.5 * median ) ) if differences else '', segments, agreement, '',
        ] )

    os.makedirs( os.path.dirname( arguments.output_table ) or '.', exist_ok = True )
    write_table( arguments.output_table, FACT_COLUMNS, output_rows, arguments.input_project_root )
    print( 'Read companion files for ' + str( len( output_rows ) ) + ' of ' + count_text( len( image_sets ), 'image set', 'image sets' ) + ' (' +
           str( sum( 1 for row in output_rows if row[ -1 ] ) ) + ' with problems)' )
    print( 'Wrote ' + arguments.output_table + ' and ' + arguments.output_set_folder + '/' )


if __name__ == '__main__':
    main()
