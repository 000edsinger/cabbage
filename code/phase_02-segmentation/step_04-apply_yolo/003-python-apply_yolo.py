#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: on the rented GPU machine: apply step 3's YOLO model to every listed image and video frame, and record each outline it finds, with its class, confidence, box, area and center
# Human: Eric Edsinger
# The reading of images and video frames, and carrying on after a stop, are phase 2 step 1's (script 003).

"""
CABBAGE phase 2, step 4, script 003: apply YOLO (runs on a GPU machine, started by script 002)

For non-programmers: for each image in the list, the model trained in step 3 finds the animals and the tags. Every find at least as
sure as lowest_confidence becomes one depiction (framework section 5.4, D26), with its outline (polygon, in pixels of the full
image), its class, its confidence, its box, and the area and center of its outline. Nothing is judged here: that is for the filter phase.

The images are read as in step 1 and step 2: an image of a set as a viewer shows it (its orientation tag applied), a video frame by
frame as a player shows it (ffmpeg applies the turn stored in the file); frame N is image N. The model gets them as the
training images were read (blue, green and red, in that order, as OpenCV reads a PNG).

Results are one line of text (JSON) per image, written as soon as the image is done. If the machine stops, starting this again
carries on with the images that have no complete line.

Usage (on the GPU machine):
    python 003-python-apply_yolo.py --input_tasks tasks.json --input_model model/best.pt --output_folder results
"""

import argparse
import datetime
import importlib.metadata
import json
import os
import queue
import subprocess
import sys
import threading

import imageio_ffmpeg
import numpy
from PIL import Image, ImageOps
import torch
from ultralytics import YOLO

MOST_FRAMES_NAMED_ONE_BY_ONE = 200   # above this, a video is read from its first wanted frame to its last
WAITING_IMAGES = 64


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr, flush = True )
    sys.exit( 1 )


def read_files( task, numbers ):
    for number in numbers:
        with Image.open( task[ 'files' ][ str( number ) ] ) as image:
            yield number, ImageOps.exif_transpose( image ).convert( 'RGB' )


def read_frames( task, numbers ):
    """The wanted frames of a video, in order."""
    wanted = set( numbers )
    if len( numbers ) <= MOST_FRAMES_NAMED_ONE_BY_ONE:
        choice, sequence = '+'.join( 'eq(n\\,%d)' % ( number - 1 ) for number in numbers ), list( numbers )
    else:
        choice, sequence = 'between(n\\,%d\\,%d)' % ( numbers[ 0 ] - 1, numbers[ -1 ] - 1 ), range( numbers[ 0 ], numbers[ -1 ] + 1 )
    width, height = task[ 'width' ], task[ 'height' ]
    command = [ imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-i', task[ 'video' ], '-map', '0:v:0', '-vf', "select='" + choice + "'", '-fps_mode', 'passthrough',
                '-frames:v', str( len( sequence ) ), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-' ]
    process = subprocess.Popen( command, stdout = subprocess.PIPE, bufsize = 10 ** 8 )
    try:
        for number in sequence:
            data = process.stdout.read( width * height * 3 )
            if len( data ) != width * height * 3:
                raise RuntimeError( 'frame ' + str( number ) + ' could not be read from ' + os.path.basename( task[ 'video' ] ) )
            if number in wanted:
                yield number, Image.frombuffer( 'RGB', ( width, height ), data )
    finally:
        process.stdout.close()
        process.kill()
        process.wait()


def read_ahead( images ):
    """The same images, read in another thread so that the GPU does not wait for them."""
    waiting = queue.Queue( maxsize = WAITING_IMAGES )
    ended = object()

    def read():
        try:
            for item in images:
                waiting.put( item )
            waiting.put( ended )
        except BaseException as problem:   # handed to the main thread
            waiting.put( problem )
    threading.Thread( target = read, daemon = True ).start()
    while True:
        item = waiting.get()
        if item is ended:
            return
        if isinstance( item, BaseException ):
            raise item
        yield item


def complete_lines( path ):
    """The complete lines of an earlier attempt, and the images they cover."""
    lines, done = [], set()
    if os.path.exists( path ):
        with open( path, 'r' ) as input_file:
            for line in input_file:
                try:
                    content = json.loads( line )
                except ValueError:
                    continue
                if not line.endswith( '\n' ) or content.get( 'image' ) in done:
                    continue
                lines.append( line )
                if 'image' in content:
                    done.add( content[ 'image' ] )
    return lines, done


def area_and_center( points ):
    """The area inside an outline and its center (the shoelace formula), in pixels."""
    twice, x_sum, y_sum = 0.0, 0.0, 0.0
    for ( x1, y1 ), ( x2, y2 ) in zip( points, points[ 1 : ] + points[ : 1 ] ):
        cross = x1 * y2 - x2 * y1
        twice, x_sum, y_sum = twice + cross, x_sum + ( x1 + x2 ) * cross, y_sum + ( y1 + y2 ) * cross
    if abs( twice ) < 1e-9:
        return 0.0, ( sum( x for x, _ in points ) / len( points ), sum( y for _, y in points ) / len( points ) ) if points else ( 0.0, 0.0 )
    return abs( twice ) / 2, ( x_sum / ( 3 * twice ), y_sum / ( 3 * twice ) )


def line_of( number, result ):
    """One image's finds, as a line of text."""
    found = []
    if result.masks is not None and len( result.boxes.cls ):
        boxes, classes, confidences = result.boxes.xyxy.tolist(), result.boxes.cls.tolist(), result.boxes.conf.tolist()
        for index, polygon in enumerate( result.masks.xy ):
            points = [ ( round( float( x ), 2 ), round( float( y ), 2 ) ) for x, y in polygon ]
            area, ( x, y ) = area_and_center( points )
            found.append( { 'class': int( classes[ index ] ), 'confidence': round( float( confidences[ index ] ), 5 ), 'box': [ round( float( value ), 2 ) for value in boxes[ index ] ],
                            'area': round( area, 1 ), 'x': round( x, 2 ), 'y': round( y, 2 ), 'points': [ list( point ) for point in points ] } )
    return json.dumps( { 'image': number, 'found': found } ) + '\n'


def main():
    parser = argparse.ArgumentParser( description = 'Apply a YOLO segmentation model to images and video frames' )
    parser.add_argument( '--input_tasks', required = True )
    parser.add_argument( '--input_model', required = True )
    parser.add_argument( '--output_folder', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_tasks, 'r' ) as input_file:
        plan = json.load( input_file )
    if not torch.cuda.is_available():
        stop( [ 'No CUDA GPU is available to PyTorch on this machine.' ] )
    os.makedirs( arguments.output_folder, exist_ok = True )
    settings = plan[ 'yolo' ]
    model = YOLO( arguments.input_model )
    info = { 'info': { 'started': datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' ), 'gpu': torch.cuda.get_device_name( 0 ), 'torch': str( torch.__version__ ),
                       'ultralytics': importlib.metadata.version( 'ultralytics' ), 'classes': { str( key ): value for key, value in model.names.items() }, 'settings': settings } }
    for task in plan[ 'tasks' ]:
        path = os.path.join( arguments.output_folder, task[ 'dataset' ] + '.jsonl' )
        lines, done = complete_lines( path )
        remaining = [ number for number in task[ 'images' ] if number not in done ]
        print( task[ 'dataset' ] + ': ' + str( len( done ) ) + ' images done before, ' + str( len( remaining ) ) + ' to do', flush = True )
        with open( path + '.new', 'w' ) as output_file:
            output_file.writelines( lines )
        os.replace( path + '.new', path )
        if not remaining:
            continue
        with open( path, 'a' ) as output_file:
            output_file.write( json.dumps( info ) + '\n' )
            batch = []

            def apply( batch ):
                results = model.predict( [ numpy.ascontiguousarray( numpy.asarray( image )[ :, :, ::-1 ] ) for _, image in batch ], imgsz = settings[ 'image_size_in_pixels' ],
                                         conf = settings[ 'lowest_confidence' ], retina_masks = True, verbose = False )
                for ( number, _ ), result in zip( batch, results ):
                    output_file.write( line_of( number, result ) )
                output_file.flush()
            for number, image in read_ahead( ( read_frames if task[ 'video' ] else read_files )( task, remaining ) ):
                if image.size != ( task[ 'width' ], task[ 'height' ] ):
                    stop( [ task[ 'dataset' ] + ' image ' + str( number ) + ' is %d x %d pixels, and %d x %d were expected.' % ( image.size + ( task[ 'width' ], task[ 'height' ] ) ) ] )
                batch.append( ( number, image ) )
                if len( batch ) == settings[ 'batch_size' ]:
                    apply( batch )
                    batch = []
            if batch:
                apply( batch )
    print( 'All datasets of this machine are done.', flush = True )


if __name__ == '__main__':
    main()
