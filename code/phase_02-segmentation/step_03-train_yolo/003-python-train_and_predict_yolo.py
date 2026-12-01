#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: on the rented GPU machine: train a YOLO segmentation model on the training set, then let the best model find outlines in every validation image and record them
# Human: Eric Edsinger
# 2026-11-30: overlap_mask from the setting merge_overlapping_outlines (Eric: fix at the source the animals learned without their tags).

"""
CABBAGE phase 2, step 3, script 003 (runs on the GPU machine, started by script 002)

For non-programmers: this trains YOLO on the training images, checking it on the validation images after every round (epoch), and
keeps the best model. Each outline is kept whole when merge_overlapping_outlines is false (Ultralytics' overlap_mask), so that an
animal is learned with its tag, as the human drew it (2026-11-30). The best model then finds the outlines in every validation image; they are written, in pixels of the full
image, for script 004 to compare with the human's outlines. The images are turned at random while training, never mirrored.

Usage:  python3 003-python-train_and_predict_yolo.py --input_settings settings.json --input_data data.yaml --output_folder results
"""

import argparse
import glob
import json
import os

from ultralytics import YOLO


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument( '--input_settings', required = True )
    parser.add_argument( '--input_data', required = True )
    parser.add_argument( '--output_folder', required = True )
    arguments = parser.parse_args()
    with open( arguments.input_settings ) as input_file:
        settings = json.load( input_file )
    output = os.path.abspath( arguments.output_folder )
    model = YOLO( settings[ 'starting_model' ] )
    model.train( data = os.path.abspath( arguments.input_data ), imgsz = settings[ 'image_size_in_pixels' ], epochs = settings[ 'epochs' ], patience = settings[ 'patience_in_epochs' ],
                 batch = settings[ 'batch_size' ], seed = settings[ 'seed' ], deterministic = True, degrees = settings[ 'turn_up_to_degrees' ], fliplr = 0.0, flipud = 0.0, overlap_mask = settings[ 'merge_overlapping_outlines' ],
                 project = output, name = 'train', exist_ok = True, plots = True, verbose = True )
    best = YOLO( os.path.join( output, 'train', 'weights', 'best.pt' ) )
    metrics = best.val( data = os.path.abspath( arguments.input_data ), imgsz = settings[ 'image_size_in_pixels' ], split = 'val', project = output, name = 'validation', exist_ok = True )
    with open( os.path.join( output, 'validation_metrics.json' ), 'w' ) as output_file:
        json.dump( { key: float( value ) for key, value in metrics.results_dict.items() }, output_file, indent = 1 )
    with open( os.path.join( output, 'predictions.jsonl' ), 'w' ) as output_file:
        for path in sorted( glob.glob( os.path.join( os.path.dirname( os.path.abspath( arguments.input_data ) ), 'images', 'val', '*.png' ) ) ):
            result = best.predict( path, imgsz = settings[ 'image_size_in_pixels' ], conf = 0.01, retina_masks = True, verbose = False )[ 0 ]
            found = []
            if result.masks is not None:
                for index, polygon in enumerate( result.masks.xy ):
                    found.append( { 'class': int( result.boxes.cls[ index ] ), 'confidence': round( float( result.boxes.conf[ index ] ), 5 ), 'points': [ [ round( float( x ), 2 ), round( float( y ), 2 ) ] for x, y in polygon ] } )
            output_file.write( json.dumps( { 'image': os.path.splitext( os.path.basename( path ) )[ 0 ], 'width': result.orig_shape[ 1 ], 'height': result.orig_shape[ 0 ], 'found': found } ) + '\n' )
    print( 'done' )


if __name__ == '__main__':
    main()
