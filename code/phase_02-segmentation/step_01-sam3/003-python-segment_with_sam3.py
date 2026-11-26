#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: on the GPU machine, segment the listed images and video frames with SAM 3 from text prompts, writing one line of results per image, and carrying on where it stopped
# Human: Eric Edsinger
# 2026-11-25: crops: SAM 3 again, at full resolution, around what it found in the whole image (Eric, 2026-11-25).

"""
CABBAGE phase 2, step 1, script 003: segment with SAM 3 (runs on a GPU machine, started by script 002)

For non-programmers: for each image in the list, SAM 3 is asked to find everything matching each text prompt (for example
"sand dollar"). Every object it finds above the confidence threshold becomes one depiction (framework section 5.4), with its
outline (mask), its center, its area and its score. Nothing is judged here: that is for the filter phase.

The brightness of each image is measured too (Eric, 2026-11-24): the average of its gray values, 0 (black) to 255 (white), over
all its pixels. Nothing is left out because of it; it can tell later phases which images are too dark to see anything in.

A video is read frame by frame as a player shows it (ffmpeg applies the turn stored in the file); frame N is image N.

**Crops** (Eric, 2026-11-25; optional). SAM 3 makes every image 1008 x 1008 pixels, so a small object in a large image has few pixels
left. With crops, what SAM 3 found in the whole image is cropped from the full-resolution image, and SAM 3 is asked again about each
crop. What it finds there is put back into its place in the whole image. Nothing is replaced: the finds of the whole image and those
of the crops are all kept, each with where it was found. Crops are neither turned nor mirrored.

Results are one line of text (JSON) per image, written as soon as the image is done. If the machine stops, starting this again
carries on with the images that have no complete line. Masks are stored compactly as COCO run-length encoding.

SAM 3 is called as in its own example at the pinned commit: 16-bit (bfloat16) calculation, set_image, set_text_prompt.

Usage (on the GPU machine):
    python 003-python-segment_with_sam3.py --input_tasks tasks.json --output_folder results
"""

import argparse
import collections
import concurrent.futures
import datetime
import importlib.metadata
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time

import imageio_ffmpeg
import numpy
import torch
from PIL import Image, ImageOps
from pycocotools import mask as coco_mask
from sam3.model.sam3_image_processor import Sam3Processor
from sam3.model_builder import build_sam3_image_model

SAM3_COMMIT = '31cb7e624e4fe95301b1be1d4e809111593d2e45'
MOST_FRAMES_NAMED_ONE_BY_ONE = 200   # above this, a video is read from its first wanted frame to its last
WAITING_IMAGES = 8
ENCODING_THREADS = 4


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


def depiction_of( mask, box, score, prompt ):
    rows_with, columns_with = mask.any( axis = 1 ).nonzero()[ 0 ], mask.any( axis = 0 ).nonzero()[ 0 ]
    top, left = int( rows_with[ 0 ] ), int( columns_with[ 0 ] )
    part = mask[ top : rows_with[ -1 ] + 1, left : columns_with[ -1 ] + 1 ]
    rows, columns = part.nonzero()
    encoded = coco_mask.encode( numpy.asfortranarray( mask.astype( numpy.uint8 ) ) )
    return { 'prompt': prompt, 'score': round( float( score ), 5 ), 'box': [ round( float( value ), 2 ) for value in box ], 'area': int( len( rows ) ),
             'x': round( float( columns.mean() ) + left, 2 ), 'y': round( float( rows.mean() ) + top, 2 ), 'counts': encoded[ 'counts' ].decode( 'ascii' ) }


def segment( processor, image, prompts ):
    """What SAM 3 finds: [ ( mask, box, score, prompt ), ... ], without empty masks."""
    state, found = processor.set_image( image ), []
    for prompt in prompts:
        processor.reset_all_prompts( state )
        output = processor.set_text_prompt( state = state, prompt = prompt )
        masks = output[ 'masks' ].detach().cpu().numpy().reshape( -1, image.height, image.width ).astype( bool )
        boxes = output[ 'boxes' ].detach().float().cpu().numpy().reshape( -1, 4 )      # float: 16-bit numbers cannot be read otherwise
        scores = output[ 'scores' ].detach().float().cpu().numpy().reshape( -1 )
        found += [ ( mask, box, float( score ), prompt ) for mask, box, score in zip( masks, boxes, scores ) if mask.any() ]
    return found


def crop_around( image, box, setting ):
    """( the crop, its place ): a square around the find, at full resolution, moved to lie inside the image."""
    size = max( setting[ 'smallest_size_in_pixels' ], math.ceil( max( box[ 2 ] - box[ 0 ], box[ 3 ] - box[ 1 ] ) ) + 2 * setting[ 'margin_in_pixels' ] )
    left = max( 0, min( round( float( box[ 0 ] + box[ 2 ] - size ) / 2 ), image.width - size ) )
    top = max( 0, min( round( float( box[ 1 ] + box[ 3 ] - size ) / 2 ), image.height - size ) )
    return image.crop( ( left, top, left + size, top + size ) ), { 'left': left, 'top': top, 'size': size }


def back_in_image( mask, crop, width, height ):
    """A mask found in a crop, in its place in the whole image."""
    whole = numpy.zeros( ( height, width ), dtype = bool )
    part = whole[ crop[ 'top' ] : crop[ 'top' ] + crop[ 'size' ], crop[ 'left' ] : crop[ 'left' ] + crop[ 'size' ] ]
    part[ : ] = mask[ : part.shape[ 0 ], : part.shape[ 1 ] ]
    return whole


def line_of( number, image, found, crops, found_in_crops, seconds ):
    size, brightness = image.size, float( numpy.asarray( image.convert( 'L' ) ).mean() )
    depictions = [ dict( depiction_of( *item ), crop = 0 ) for item in found ]
    for mask, _, score, prompt, crop in found_in_crops:
        whole = back_in_image( mask, crop, *size )
        if not whole.any():
            continue
        rows, columns = whole.any( axis = 1 ).nonzero()[ 0 ], whole.any( axis = 0 ).nonzero()[ 0 ]
        around = found[ crop[ 'around' ] - 1 ][ 0 ]
        depictions.append( dict( depiction_of( whole, ( columns[ 0 ], rows[ 0 ], columns[ -1 ] + 1, rows[ -1 ] + 1 ), score, prompt ), crop = crop[ 'number' ],
                                 overlap = round( float( ( whole & around ).sum() ) / float( ( whole | around ).sum() ), 4 ), edge = bool( mask[ 0 ].any() or mask[ -1 ].any() or mask[ :, 0 ].any() or mask[ :, -1 ].any() ) ) )
    return json.dumps( { 'image': number, 'width': size[ 0 ], 'height': size[ 1 ], 'seconds': round( seconds, 4 ), 'brightness': round( brightness, 3 ), 'crops': crops, 'depictions': depictions } ) + '\n'


def complete_lines( path ):
    """The complete lines of an earlier start, and the images they are of. An unfinished last line is left out."""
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


def main():
    parser = argparse.ArgumentParser( description = 'Segment images and video frames with SAM 3 from text prompts' )
    parser.add_argument( '--input_tasks', required = True )
    parser.add_argument( '--output_folder', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_tasks, 'r' ) as input_file:
        plan = json.load( input_file )
    if not torch.cuda.is_available():
        stop( [ 'No CUDA GPU is available to PyTorch on this machine.' ] )
    os.makedirs( arguments.output_folder, exist_ok = True )
    info = { 'info': { 'started': datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' ), 'gpu': torch.cuda.get_device_name( 0 ), 'torch': str( torch.__version__ ),
                       'sam3': importlib.metadata.version( 'sam3' ) + ', code commit ' + SAM3_COMMIT[ : 7 ] + ', checkpoint facebook/sam3 sam3.pt', 'prompts': plan[ 'prompts' ], 'threshold': plan[ 'threshold' ], 'crops': plan[ 'crops' ] } }

    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    model = build_sam3_image_model()
    processor = Sam3Processor( model, confidence_threshold = plan[ 'threshold' ] )
    crop_processors = [ Sam3Processor( model, confidence_threshold = setting[ 'confidence_threshold' ] ) for setting in plan[ 'crops' ] ]   # the same model, with each setting's own threshold
    with torch.autocast( 'cuda', dtype = torch.bfloat16 ), concurrent.futures.ThreadPoolExecutor( max_workers = ENCODING_THREADS ) as pool:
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
                waiting = collections.deque()
                for number, image in read_ahead( ( read_frames if task[ 'video' ] else read_files )( task, remaining ) ):
                    if image.size != ( task[ 'width' ], task[ 'height' ] ):
                        stop( [ task[ 'dataset' ] + ' image ' + str( number ) + ' is %d x %d pixels, and %d x %d were expected.' % ( image.size + ( task[ 'width' ], task[ 'height' ] ) ) ] )
                    began = time.time()
                    found, crops, found_in_crops = segment( processor, image, plan[ 'prompts' ] ), [], []
                    for setting_number, ( setting, crop_processor ) in enumerate( zip( plan[ 'crops' ], crop_processors ), start = 1 ):
                        for depiction_number, ( mask, box, score, prompt ) in enumerate( found, start = 1 ):
                            if prompt == setting[ 'around' ] and score >= setting[ 'lowest_score' ]:
                                picture, place = crop_around( image, box, setting )
                                crops.append( dict( place, number = len( crops ) + 1, setting = setting_number, around = depiction_number ) )
                                found_in_crops += [ item + ( crops[ -1 ], ) for item in segment( crop_processor, picture, setting[ 'text_prompts' ] ) ]
                    waiting.append( pool.submit( line_of, number, image, found, crops, found_in_crops, time.time() - began ) )
                    while waiting and ( waiting[ 0 ].done() or len( waiting ) > WAITING_IMAGES ):
                        output_file.write( waiting.popleft().result() )
                        output_file.flush()
                while waiting:
                    output_file.write( waiting.popleft().result() )
    print( 'All datasets of this machine are done.', flush = True )


if __name__ == '__main__':
    main()
