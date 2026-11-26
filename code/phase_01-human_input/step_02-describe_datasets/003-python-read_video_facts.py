#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: read what each imported video says about itself (size, frames, duration, the frame rate it reports, rotation tag, recording time, camera, number of video streams) with ffprobe, one row per video
# Human: Eric Edsinger
# 2026-11-24: in step 2, describe datasets: the selected datasets only (Eric).
# 2026-11-22: rotation clockwise, video streams, safe values; the -90 example corrected; a tag written twice is read (reviews of 2026-11-21 and 2026-11-22, decided by Eric).

"""
CABBAGE phase 1, step 2, script 003: read the facts of each video

For non-programmers: for every row of kind Video, ffprobe reads the video file's header (it does
not decode the frames, so this is quick). It records the frame size, the number of frames the
header gives, the duration, the frame rate the file reports, any rotation tag, the recording
time, the file's creation time and the camera, where the file has them.

Recording time: only Apple's creationdate tag, which a phone writes when it records. The file's
creation_time is kept apart (File_Created_UTC): for an exported video, such as a Skyflow
time-lapse, it is the export time. A recording start written in a file name is not read here.

The frame rate a file reports is its playback rate. For a real-time video that is also the
recording rate. For a time-lapse video it is not: a time-lapse captured every 7 seconds still
plays at, for example, 30 frames per second. So the rate is recorded as what the file says, and
never taken as the interval between images (CONVENTIONS.md convention 25).

Rotation: a video can carry a turn that players apply when showing it. It is recorded here
clockwise, 0, 90, 180 or 270, the same direction as the human's Rotation_In_Degrees_Clockwise.
ffprobe gives the display matrix's turn counterclockwise (a portrait phone video gives -90,
which is 90 clockwise here); the older rotate tag is already clockwise (review 2026-11-21,
finding 2.10; the example corrected after the reviews of 2026-11-22).

Video streams: the facts are of the first video stream. The number of video streams is recorded
too (attached cover pictures are not counted), so that a file with more than one can be looked at
(on 2026-11-21, every video of this study had one).

Location: whether the file holds the place it was recorded (exiftool: any location tag). Only yes or no is recorded, never the
place (Eric, 2026-11-24). Locations inside a video's own data tracks, as some action cameras and drones write, are not looked for.

A video ffprobe cannot read is recorded with the problem; the step does not stop, because the
template is for the human to decide on.

Usage (normally called by the Snakefile):
    python3 003-python-read_video_facts.py --input_project_root ../../../.. --input_rows output/2-output/2-rows_of_the_selection.tsv \
        --input_cores 8 --output_table output/3-output/3-video_facts.tsv
"""

import argparse
import concurrent.futures
import datetime
import json
import os
import subprocess

FACT_COLUMNS = [
    'Identifier (the video, as in the template)',
    'Width_In_Pixels (of the stored frames, before any rotation tag is applied)',
    'Height_In_Pixels (of the stored frames, before any rotation tag is applied)',
    'Format_Or_Codec (the video codec)',
    'Rotation_Tag_In_Degrees_Clockwise (the turn stored in the video, which players and ffmpeg apply when showing it, clockwise: 0, 90, 180 or 270; empty if none)',
    'Number_Of_Video_Frames (from the video header; not counted by decoding)',
    'Video_Duration_In_Seconds (from the video header)',
    'Video_Frame_Rate_Reported_By_File (average frames per second the file reports: the playback rate, which for a time-lapse is not the capture rate)',
    'Recording_Start_As_Recorded (the recording time written by the recording device, as Apple\'s creationdate tag; empty if the file has none)',
    'Recording_Start_UTC (the same time in UTC)',
    'File_Created_UTC (the creation time stored in the file; for an exported video, usually the export time, not the recording time)',
    'Camera (make and model the file names)',
    'Holds_Location (Yes if the file holds the location where it was recorded, No if not; never the location itself)',
    'Number_Of_Video_Streams (video streams in the file, attached cover pictures not counted; the facts above are of the first)',
    'Read_Problem (why the video could not be read; empty if it was read)',
]


def clean( value, project_root ):
    """A value safe for one table cell: no tabs or line breaks, and paths relative to the project (no home folder)."""
    for root in sorted( { project_root.rstrip( os.sep ), os.path.abspath( project_root ) }, key = len, reverse = True ):
        value = value.replace( root + os.sep, '' )
    return ' '.join( value.replace( '\t', ' ' ).splitlines() )


def clockwise_text( degrees, counterclockwise ):
    """A turn in degrees as clockwise 0 to 359; empty if it cannot be read."""
    try:
        value = int( round( float( degrees ) ) )
    except ( TypeError, ValueError ):
        return ''
    return str( ( -value if counterclockwise else value ) % 360 )


def frame_rate_text( rate ):
    try:
        numerator, denominator = rate.split( '/' )
        if float( denominator ) == 0:
            return ''
        return ( '%.6f' % ( float( numerator ) / float( denominator ) ) ).rstrip( '0' ).rstrip( '.' )
    except ( ValueError, AttributeError ):
        return ''


def utc_text( time_text ):
    time_text = time_text.split( ';' )[ 0 ].strip()   # a tag written twice is given as "value;value" by ffprobe
    for pattern in ( '%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S.%f%z' ):
        try:
            moment = datetime.datetime.strptime( time_text.replace( 'Z', '+0000' ), pattern )
            return moment.astimezone( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' )
        except ValueError:
            continue
    return ''


LOCATION_TAGS = [ '-GPS:all', '-XMP:GPS*', '-Keys:GPSCoordinates', '-ItemList:GPSCoordinates', '-UserData:GPSCoordinates', '-QuickTime:GPSCoordinates', '-LocationInformation' ]   # as phase 2 step 1 looks for before it sends a video


def holds_location( path ):
    result = subprocess.run( [ 'exiftool', '-a', '-s' ] + LOCATION_TAGS + [ path ], capture_output = True, text = True )
    return '' if result.returncode != 0 else 'Yes' if result.stdout.strip() else 'No'


def read_one_video( identifier, video_path ):
    result = subprocess.run(
        [ 'ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries',
          'format=duration:format_tags:stream=width,height,codec_name,nb_frames,avg_frame_rate:stream_side_data=rotation:stream_tags=rotate'
          ':stream_disposition=attached_pic',
          '-of', 'json', video_path ],
        capture_output = True, text = True )
    if result.returncode != 0:
        return [ identifier ] + [ '' ] * 13 + [ 'ffprobe: ' + ( result.stderr.strip().splitlines() or [ 'failed' ] )[ -1 ] ]
    try:
        probe = json.loads( result.stdout )
    except ValueError:
        return [ identifier ] + [ '' ] * 13 + [ 'ffprobe gave output that could not be read' ]
    streams = [ stream for stream in probe.get( 'streams', [] ) if not stream.get( 'disposition', {} ).get( 'attached_pic' ) ]
    if not streams:
        return [ identifier ] + [ '' ] * 12 + [ '0', 'no video stream in the file' ]
    stream = streams[ 0 ]
    format_section = probe.get( 'format', {} )
    tags = format_section.get( 'tags', {} )
    rotation = ''
    for side_data in stream.get( 'side_data_list', [] ):
        if 'rotation' in side_data:
            rotation = clockwise_text( side_data[ 'rotation' ], counterclockwise = True )   # the display matrix: counterclockwise
    if not rotation and stream.get( 'tags', {} ).get( 'rotate', '' ):
        rotation = clockwise_text( stream[ 'tags' ][ 'rotate' ], counterclockwise = False )   # the older rotate tag: clockwise
    # Only Apple's creationdate is a recording time (written by the phone when recording, local time with its offset).
    # creation_time is when the file was made: for an exported video, the export (2026-11-21: a Skyflow export of
    # 2025-08-16 has creation_time 2025-08-21), so it is kept apart as File_Created_UTC.
    recorded = tags.get( 'com.apple.quicktime.creationdate', '' )
    file_created = tags.get( 'creation_time', '' )
    camera = ' '.join( value for value in ( tags.get( 'com.apple.quicktime.make', '' ), tags.get( 'com.apple.quicktime.model', '' ) ) if value )
    duration = format_section.get( 'duration', '' )
    return [
        identifier,
        str( stream.get( 'width', '' ) ),
        str( stream.get( 'height', '' ) ),
        stream.get( 'codec_name', '' ),
        rotation,
        str( stream.get( 'nb_frames', '' ) ),
        duration,
        frame_rate_text( stream.get( 'avg_frame_rate', '' ) ),
        recorded,
        utc_text( recorded ) if recorded else '',
        utc_text( file_created ) if file_created else '',
        camera,
        holds_location( video_path ),
        str( len( streams ) ),
        '',
    ]


def main():
    parser = argparse.ArgumentParser( description = 'Read the facts of each imported video with ffprobe' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_rows', required = True )
    parser.add_argument( '--input_cores', type = int, default = 4 )
    parser.add_argument( '--output_table', required = True )
    arguments = parser.parse_args()

    videos = []
    with open( arguments.input_rows, 'r' ) as input_file:
        input_file.readline()
        for line in input_file:
            parts = line.rstrip( '\n' ).split( '\t' )
            if parts[ 0 ] == 'Video':
                videos.append( ( parts[ 1 ], os.path.join( arguments.input_project_root, 'human', 'input', parts[ 5 ] ) ) )

    with concurrent.futures.ThreadPoolExecutor( max_workers = max( 1, arguments.input_cores ) ) as executor:
        output_rows = list( executor.map( lambda video: read_one_video( *video ), videos ) )

    os.makedirs( os.path.dirname( arguments.output_table ) or '.', exist_ok = True )
    with open( arguments.output_table, 'w' ) as output_file:
        output_file.write( '\t'.join( FACT_COLUMNS ) + '\n' )
        for row in output_rows:
            output_file.write( '\t'.join( clean( value, arguments.input_project_root ) for value in row ) + '\n' )
    problems = sum( 1 for row in output_rows if row[ -1 ] )
    several_streams = sum( 1 for row in output_rows if row[ -2 ] not in ( '', '0', '1' ) )
    print( 'Read ' + str( len( output_rows ) ) + ' videos (' + str( problems ) + ' could not be read; ' + str( several_streams ) + ' with more than one video stream)' )
    print( 'Wrote ' + arguments.output_table )


if __name__ == '__main__':
    main()
