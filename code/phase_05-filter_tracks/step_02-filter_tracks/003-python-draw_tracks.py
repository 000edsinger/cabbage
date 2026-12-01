#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 December 1 | Purpose: for the human to look at: per dataset, the accepted tracks as lines over the images, and their paths drawn on the dataset's middle image
# Adapted from phase 5 step 1's script 003.
# Human: Eric Edsinger

"""
CABBAGE phase 5, step 2, script 003: pictures of the accepted tracks

For non-programmers: two pictures per dataset, made from the tables of script 002 (nothing here changes them), for the accepted tracks:

  - the tracks as lines: across, the images in order; each track one row, drawn where it has depictions. Ten long rows mean ten
    individuals followed through the recording; many short rows mean tracks broken (by darkness, missed tags, long gaps).
  - the paths: every track's path, in its own colour, drawn on the middle image of the dataset (dark images brightened for the eye).

Usage (normally called by the Snakefile):
    python3 003-python-draw_tracks.py --input_config START_HERE-human_config.yaml --input_project_root ../../../.. --input_datasets <001's table> --input_images <001's table>
        --input_depictions <phase 2 step 4's handoff folder> --input_tracks output/2-output --input_manifest_identifier <manifest> --output_folder <folder>
"""

import argparse
import colorsys
import io
import os
import subprocess

from PIL import Image, ImageDraw, ImageOps, ImageStat
import yaml


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def picture_of( path, number, is_video ):
    if is_video:
        data = subprocess.run( [ 'ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-vf', "select='eq(n\\,%d)'" % ( number - 1 ), '-fps_mode', 'passthrough', '-frames:v', '1',
                                 '-f', 'image2pipe', '-c:v', 'bmp', '-' ], capture_output = True, check = True ).stdout
        return Image.open( io.BytesIO( data ) ).convert( 'RGB' )
    with Image.open( path ) as image:
        return ImageOps.exif_transpose( image ).convert( 'RGB' )


def colour( number ):
    red, green, blue = colorsys.hsv_to_rgb( ( number * 0.61803 ) % 1.0, 0.85, 1.0 )
    return ( int( red * 255 ), int( green * 255 ), int( blue * 255 ) )


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'config', 'project_root', 'datasets', 'images', 'depictions', 'tracks', 'manifest_identifier' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    width_out = int( config[ 'overlays' ][ 'width_in_pixels' ] )
    files = { ( row[ 'dataset_identifier' ], int( row[ 'image_number' ] ) ): row[ 'prepared_file' ] for row in read_table( arguments.input_images ) }
    os.makedirs( arguments.output_folder, exist_ok = True )
    for dataset in read_table( arguments.input_datasets ):
        identifier = dataset[ 'dataset_identifier' ]
        label = dataset[ 'added_file_name' ].split( ' --- ' )[ 0 ].split( '/' )[ 0 ]
        base = os.path.join( arguments.input_tracks, '2-' + arguments.input_manifest_identifier + '-' + identifier )
        linked = read_table( base + '-accepted_track_depictions.tsv' )
        first, last = int( dataset[ 'first_image' ] ), int( dataset[ 'last_image' ] )
        tracks = {}
        for row in linked:
            tracks.setdefault( int( row[ 'joined_track_number' ] ), [] ).append( ( int( row[ 'image_number' ] ), row[ 'depiction_number' ] ) )
        # The tracks as lines
        rows_drawn = max( 1, len( tracks ) )
        height = min( 1400, 80 + 6 * rows_drawn )
        picture = Image.new( 'RGB', ( 1600, height ), 'white' )
        drawing = ImageDraw.Draw( picture )
        left, right, top, bottom = 60, 20, 40, 30
        x_of = lambda image: left + ( 1600 - left - right ) * ( image - first ) / max( 1, last - first )
        step = ( height - top - bottom ) / rows_drawn
        for position, ( number, members ) in enumerate( sorted( tracks.items(), key = lambda item: min( item[ 1 ] )[ 0 ] ) ):
            y = top + step * ( position + 0.5 )
            images = sorted( image for image, _ in members )
            start = images[ 0 ]
            for previous, current in zip( images, images[ 1 : ] + [ None ] ):
                if current is None or current - previous > 1:
                    drawing.line( [ ( x_of( start ), y ), ( max( x_of( previous ), x_of( start ) + 1 ), y ) ], fill = colour( number ), width = max( 1, int( step * 0.7 ) ) )
                    start = current
        drawing.text( ( left, 12 ), '%s (%s): %d accepted tracks, one row each, over images %d to %d' % ( identifier, label, len( tracks ), first, last ), fill = 'black' )
        picture.save( os.path.join( arguments.output_folder, identifier + '-tracks_over_the_images.png' ) )
        # The paths on the middle image
        middle = ( first + last ) // 2
        if ( identifier, middle ) not in files:
            middle = min( ( key[ 1 ] for key in files if key[ 0 ] == identifier ), key = lambda image: abs( image - middle ) )
        path = os.path.join( os.path.abspath( arguments.input_project_root ), files[ ( identifier, middle ) ] )
        frame = picture_of( path, middle, dataset[ 'dataset_kind' ] == 'video' )
        brightness = ImageStat.Stat( frame.convert( 'L' ) ).mean[ 0 ]
        if brightness < 60:
            frame = frame.point( lambda value: min( 255, int( value * min( 8.0, 90.0 / max( brightness, 1.0 ) ) ) ) )
        centers = { ( row[ 'image_number' ], row[ 'depiction_number' ] ): ( float( row[ 'centroid_x_in_pixels' ] ), float( row[ 'centroid_y_in_pixels' ] ) )
                    for row in read_table( os.path.join( arguments.input_depictions, '4-' + arguments.input_manifest_identifier + '-' + identifier + '-depictions.tsv' ) ) }
        drawing = ImageDraw.Draw( frame )
        for number, members in tracks.items():
            if not members:
                continue
            points = [ centers[ ( str( image ), depiction ) ] for image, depiction in sorted( members ) ]
            if len( points ) > 1:
                drawing.line( points, fill = colour( number ), width = 3 )
            drawing.ellipse( ( points[ -1 ][ 0 ] - 6, points[ -1 ][ 1 ] - 6, points[ -1 ][ 0 ] + 6, points[ -1 ][ 1 ] + 6 ), outline = colour( number ), width = 3 )
        drawing.rectangle( ( 0, 0, frame.width, 70 ), fill = ( 0, 0, 0 ) )
        drawing.text( ( 15, 15 ), '%s (%s): paths of %d accepted tracks, on image %d' % ( identifier, label, len( tracks ), middle ), fill = ( 255, 255, 255 ), font_size = 40 )
        frame.resize( ( width_out, round( frame.height * width_out / frame.width ) ), Image.Resampling.LANCZOS ).save( os.path.join( arguments.output_folder, identifier + '-paths.jpg' ), quality = 88 )
    print( 'Pictures of the tracks written.' )


if __name__ == '__main__':
    main()
