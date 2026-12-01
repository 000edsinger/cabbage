#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: for the human to look at: per dataset, a plot of the accepted individuals, groups and tags in every image, and overlays of a few images evenly spread, coloured by decision
# Adapted from phase 2 step 4's script 006.
# Human: Eric Edsinger

"""
CABBAGE phase 3, step 1, script 003: counts and overlays

For non-programmers: two things to look at, made from the tables of script 002 (nothing here changes them):

  - a plot per dataset: across, the images in order; up, how many accepted individuals, groups and tags each image has, with the
    number of individuals the manifest gives as a dotted line.
  - overlays: a few images of each dataset, evenly spread, with each depiction's outline drawn by its decision: an accepted individual
    cyan, a group yellow, an accepted tag magenta, anything rejected red; dark images brightened for the eye only.

Usage (normally called by the Snakefile):
    python3 003-python-draw_counts_and_overlays.py --input_config START_HERE-human_config.yaml --input_project_root ../../../.. --input_datasets <001's table>
        --input_images <001's table> --input_depictions <step 4's handoff folder> --input_decisions output/2-output --input_manifest_identifier <manifest>
        --output_plots <folder> --output_overlays <folder>
"""

import argparse
import io
import os
import subprocess

from PIL import Image, ImageDraw, ImageOps, ImageStat
import yaml

COLORS = { 'individual': ( 0, 230, 255 ), 'group': ( 255, 220, 0 ), 'tag': ( 255, 0, 255 ), 'rejected': ( 255, 40, 40 ) }
OTHER = ( 255, 220, 0 )
PLOT_COLORS = { 'individuals': ( 0, 110, 200 ), 'groups': ( 230, 150, 0 ), 'tags': ( 200, 0, 160 ) }
COLOR_NAMES = { ( 0, 110, 200 ): 'blue', ( 230, 150, 0 ): 'orange', ( 200, 0, 160 ): 'magenta' }


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def evenly_spread( items, count ):
    if len( items ) <= count:
        return list( items )
    return [ items[ round( position * ( len( items ) - 1 ) / ( count - 1 ) ) ] for position in range( count ) ] if count > 1 else [ items[ 0 ] ]


def picture_of( path, number, is_video ):
    if is_video:
        data = subprocess.run( [ 'ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-vf', "select='eq(n\\,%d)'" % ( number - 1 ), '-fps_mode', 'passthrough', '-frames:v', '1',
                                 '-f', 'image2pipe', '-c:v', 'bmp', '-' ], capture_output = True, check = True ).stdout
        return Image.open( io.BytesIO( data ) ).convert( 'RGB' )
    with Image.open( path ) as image:
        return ImageOps.exif_transpose( image ).convert( 'RGB' )


def plot( title, numbers, series, expected, path ):
    """A plain line plot: one line per class, the images across, the counts up."""
    width, height, left, right, top, bottom = 1600, 500, 70, 20, 50, 60
    picture = Image.new( 'RGB', ( width, height ), 'white' )
    drawing = ImageDraw.Draw( picture )
    highest = max( [ expected or 0 ] + [ max( values ) for values in series.values() if values ] + [ 1 ] ) + 1
    x_of = lambda index: left + ( width - left - right ) * index / max( 1, len( numbers ) - 1 )
    y_of = lambda value: height - bottom - ( height - top - bottom ) * value / highest
    for value in range( 0, highest + 1, max( 1, highest // 10 ) ):
        drawing.line( [ ( left, y_of( value ) ), ( width - right, y_of( value ) ) ], fill = ( 232, 232, 232 ) )
        drawing.text( ( left - 30, y_of( value ) - 7 ), str( value ), fill = 'black' )
    if expected:
        for x in range( left, width - right, 12 ):
            drawing.line( [ ( x, y_of( expected ) ), ( x + 6, y_of( expected ) ) ], fill = ( 90, 90, 90 ), width = 2 )
    for name, values in series.items():
        drawing.line( [ ( x_of( index ), y_of( value ) ) for index, value in enumerate( values ) ], fill = PLOT_COLORS.get( name, OTHER ), width = 1 )
    for index in evenly_spread( list( range( len( numbers ) ) ), 9 ):
        drawing.text( ( x_of( index ) - 15, height - bottom + 8 ), str( numbers[ index ] ), fill = 'black' )
    drawing.text( ( left, 15 ), title, fill = 'black' )
    drawing.text( ( width // 2 - 60, height - 25 ), 'image number', fill = 'black' )
    legend = '   '.join( 'accepted ' + name + ' (' + COLOR_NAMES.get( PLOT_COLORS.get( name, OTHER ), 'yellow' ) + ')' for name in series ) + ( '   individuals in the manifest (dotted)' if expected else '' )
    drawing.text( ( width - right - 8 * len( legend ), 15 ), legend, fill = 'black' )
    picture.save( path )


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'config', 'project_root', 'datasets', 'images', 'depictions', 'decisions', 'manifest_identifier' ):
        parser.add_argument( '--input_' + name, required = True )
    for name in ( 'plots', 'overlays' ):
        parser.add_argument( '--output_' + name, required = True )
    arguments = parser.parse_args()
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    per_dataset, width_out = int( config[ 'overlays' ][ 'number_per_dataset' ] ), int( config[ 'overlays' ][ 'width_in_pixels' ] )
    files = { ( row[ 'dataset_identifier' ], int( row[ 'image_number' ] ) ): row[ 'prepared_file' ] for row in read_table( arguments.input_images ) }
    os.makedirs( arguments.output_plots, exist_ok = True )
    os.makedirs( arguments.output_overlays, exist_ok = True )
    for dataset in read_table( arguments.input_datasets ):
        identifier = dataset[ 'dataset_identifier' ]
        decisions_base = os.path.join( arguments.input_decisions, '2-' + arguments.input_manifest_identifier + '-' + identifier )
        images = read_table( decisions_base + '-images.tsv' )
        expected = int( dataset[ 'expected_individuals' ] ) if dataset[ 'expected_individuals' ].isdigit() else None
        numbers = [ int( row[ 'image_number' ] ) for row in images ]
        series = { 'individuals': [ int( row[ 'accepted_individuals' ] ) for row in images ], 'groups': [ int( row[ 'accepted_groups' ] ) for row in images ],
                   'tags': [ int( row[ 'accepted_tags' ] ) for row in images ] }
        label = dataset[ 'added_file_name' ].split( ' --- ' )[ 0 ].split( '/' )[ 0 ]
        plot( identifier + ' (' + label + '): accepted per image', numbers, series, expected, os.path.join( arguments.output_plots, identifier + '-accepted_counts.png' ) )
        chosen = set( evenly_spread( numbers, per_dataset ) )
        kinds = {}
        for row in read_table( decisions_base + '-depiction_filter_decisions.tsv' ):
            if int( row[ 'image_number' ] ) in chosen:
                kinds[ ( row[ 'image_number' ], row[ 'depiction_number' ] ) ] = 'rejected' if row[ 'decision' ] == 'rejected' else ( row[ 'content_type' ] if row[ 'content_type' ] in ( 'individual', 'group' ) else 'tag' )
        outlines = {}
        for row in read_table( os.path.join( arguments.input_depictions, '4-' + arguments.input_manifest_identifier + '-' + identifier + '-outlines.tsv' ) ):
            if int( row[ 'image_number' ] ) in chosen and row[ 'points_in_pixels' ] != 'status_no_outline':
                outlines.setdefault( int( row[ 'image_number' ] ), [] ).append( ( kinds[ ( row[ 'image_number' ], row[ 'depiction_number' ] ) ], [ tuple( float( value ) for value in pair.split( ',' ) ) for pair in row[ 'points_in_pixels' ].split( ';' ) ] ) )
        for number in sorted( chosen ):
            path = os.path.join( os.path.abspath( arguments.input_project_root ), files[ ( identifier, number ) ] )
            picture = picture_of( path, number, dataset[ 'dataset_kind' ] == 'video' )
            brightness = ImageStat.Stat( picture.convert( 'L' ) ).mean[ 0 ]
            if brightness < 60:      # the overlay only, for the eye
                picture = picture.point( lambda value: min( 255, int( value * min( 8.0, 90.0 / max( brightness, 1.0 ) ) ) ) )
            drawing = ImageDraw.Draw( picture )
            for kind, points in sorted( outlines.get( number, [] ), key = lambda item: item[ 0 ] != 'rejected' ):
                if len( points ) >= 2:
                    drawing.line( points + points[ : 1 ], fill = COLORS[ kind ], width = 2 if kind == 'rejected' else 4 )
            counts = '  '.join( '%s %d' % ( kind, sum( 1 for one, _ in outlines.get( number, [] ) if one == kind ) ) for kind in ( 'individual', 'group', 'tag', 'rejected' ) )
            drawing.rectangle( ( 0, 0, picture.width, 70 ), fill = ( 0, 0, 0 ) )
            drawing.text( ( 15, 15 ), '%s (%s) image %d   %s' % ( identifier, label, number, counts ), fill = ( 255, 255, 255 ), font_size = 40 )
            picture.resize( ( width_out, round( picture.height * width_out / picture.width ) ), Image.Resampling.LANCZOS ).save( os.path.join( arguments.output_overlays, '%s_image_%d.jpg' % ( identifier, number ) ), quality = 88 )
    print( 'Plots and overlays written.' )


if __name__ == '__main__':
    main()
