#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: check that step 3 finished on exactly this manifest, that the human said everything is right, and that every dataset can be prepared without loss; list the files to prepare
# Human: Eric Edsinger
# 2026-11-26: the human's word is the run's datasets_verified approval, checked by code/cabbage_RUN_tools/RUN-record_human_approval.sh --check (Eric, 2026-11-25).

"""
CABBAGE phase 1, step 4, script 002: check that everything is ready to prepare

For non-programmers: before any copy is made, this checks, and lists every problem at once:

- Step 3 (verify datasets) finished on this manifest: the same identifier and the same contents, with the same rows.
- The human said that everything is right: the run's datasets_verified approval (human_approvals.tsv), checked against the
  session's transcript by code/cabbage_RUN_tools/RUN-record_human_approval.sh --check.
- Every dataset can be prepared without any loss. JPEG, PNG and TIFF images and MOV, MP4 and M4V videos can be turned. Any
  other file can only be copied as it is, so a dataset of another kind that would need a turn is a problem, for the human to
  decide about (Eric, 2026-11-21: CABBAGE lists such files and doesn't choose). So is a video with more than one video track,
  and a TIFF with more than one page, if it would need a turn: the headers of every such file are read here.
- There is enough space on the disk.

It changes nothing. It writes the list of files to prepare, one row per file.

Usage (normally called by the Snakefile):
    python3 002-python-check_ready_to_prepare.py --input_project_root ../../../.. --input_config START_HERE-human_config.yaml \
        --input_manifest output/1-output/1-manifest_checked.tsv --input_manifest_identifier cabbage_input_0000000003 \
        --input_manifest_file <imported file> --output_files output/2-output/2-files_to_prepare.tsv --output_check output/2-output/2-ready_check.tsv
"""

import argparse
import glob
import hashlib
import importlib.util
import os
import re
import shutil
import struct
import subprocess
import sys

from PIL import Image

MAP_RELATIVE_PATH = os.path.join( 'human', 'input', 'imported', 'human_input_identifiers.tsv' )
PREFIXES = ( 'Human Input Required: ', 'Human Input Optional: ' )
STEP_03 = 'step_03-verify_datasets'
IMAGE_ENDINGS = ( '.jpg', '.jpeg', '.png', '.tif', '.tiff' )   # images script 003 can turn
VIDEO_ENDINGS = ( '.mov', '.mp4', '.m4v' )   # files whose stored turn script 003 can set
SPARE_SPACE = 1.1                            # of the size of the originals


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def column_name( header ):
    for prefix in PREFIXES:
        if header.startswith( prefix ):
            header = header[ len( prefix ) : ]
    return header.split( ' (' )[ 0 ]


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ column_name( header ) for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def checksum_of_file( path ):
    digest = hashlib.sha256()
    with open( path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( 1048576 ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def load_script_003():
    """Script 003, for its own reading of a file's headers."""
    specification = importlib.util.spec_from_file_location( 'prepare', os.path.join( os.path.dirname( os.path.abspath( __file__ ) ), '003-python-prepare_copies.py' ) )
    module = importlib.util.module_from_spec( specification )
    sys.dont_write_bytecode = True
    specification.loader.exec_module( module )
    return module


def cannot_be_turned( prepare, path, kind ):
    """Why the headers of a file say that it cannot be turned; empty if they don't."""
    try:
        if kind == 'Video':
            with open( path, 'rb' ) as input_file:
                prepare.stored_turn( input_file, os.path.getsize( path ) )
        elif path.lower().endswith( ( '.tif', '.tiff' ) ):
            with Image.open( path ) as image:
                if getattr( image, 'n_frames', 1 ) != 1:
                    return 'it has ' + str( image.n_frames ) + ' pages; only a TIFF with one can be turned here'
        return ''
    except ( prepare.FileProblem, OSError, ValueError, SyntaxError, struct.error, IndexError ) as problem:
        return str( problem ) or type( problem ).__name__


def finished_step_03_run( project_root, manifest_identifier ):
    """( run folder name, its run log's text ) of the newest finished step 3 run on this manifest, or None. Its records only are read."""
    found = []
    for identity_path in glob.glob( os.path.join( project_root, 'analysis', 'phase_01-human_input', STEP_03, STEP_03 + '___data_*', 'run_identity.tsv' ) ):
        run_folder = os.path.dirname( identity_path )
        with open( identity_path, 'r' ) as input_file:
            data = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.startswith( 'data\t' ) ]
        logs = glob.glob( os.path.join( run_folder, 'output', '*-output', '*-run_log.md' ) )
        if data and data[ 0 ][ -1 ] == 'input datasets: ' + manifest_identifier and logs:
            with open( logs[ 0 ], 'r' ) as input_file:
                text = input_file.read()
            written = re.search( r'^- Log written: (.+)$', text, re.MULTILINE )
            found.append( ( written.group( 1 ) if written else '', os.path.basename( run_folder ), text ) )
    return max( found )[ 1 : ] if found else None


def main():
    parser = argparse.ArgumentParser( description = 'Check that everything is ready to prepare the datasets' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_config', required = True )
    parser.add_argument( '--input_manifest', required = True )
    parser.add_argument( '--input_manifest_identifier', required = True )
    parser.add_argument( '--input_manifest_file', required = True )
    parser.add_argument( '--output_files', required = True )
    parser.add_argument( '--output_check', required = True )
    arguments = parser.parse_args()
    project_root = os.path.abspath( arguments.input_project_root )
    problems = []

    # --- Step 3 finished on this manifest, and found the same rows ---
    manifest_checksum = checksum_of_file( arguments.input_manifest_file )
    rows_checksum = checksum_of_file( arguments.input_manifest )
    step_03 = finished_step_03_run( project_root, arguments.input_manifest_identifier )
    if step_03 is None:
        problems.append( 'Step 3 (verify datasets) has no finished run on ' + arguments.input_manifest_identifier + '. Run it first; the human looks at its contact sheets.' )
    else:
        if 'SHA-256 ' + manifest_checksum not in step_03[ 1 ]:
            problems.append( 'Step 3 run ' + step_03[ 0 ] + ' verified other contents of the manifest than those imported now.' )
        if 'SHA-256 ' + rows_checksum not in step_03[ 1 ]:
            problems.append( 'Step 3 run ' + step_03[ 0 ] + ' found other rows in the manifest than this run. If step 3 has changed since, run it again on this manifest.' )

    # --- The human said everything is right ---
    run_folder = os.path.dirname( os.path.abspath( arguments.input_config ) )
    approval = subprocess.run( [ 'bash', os.path.join( project_root, 'code', 'cabbage_RUN_tools', 'RUN-record_human_approval.sh' ), '--check', run_folder, 'datasets_verified' ],
                               capture_output = True, text = True )
    verified = approval.stdout.strip()
    if approval.returncode != 0:
        problems.append( 'The human has not said that the sheets of step 3 are right: ' + ' '.join( line.replace( 'ERROR: ', '' ) for line in approval.stderr.strip().splitlines()[ : 1 ] ) )

    # --- The files of every dataset, from the map ---
    rows = read_table( arguments.input_manifest )
    if not rows:
        problems.append( 'The manifest has no dataset with Include Yes.' )
    wanted = { row[ 'Identifier' ]: row for row in rows }
    files = { identifier: [] for identifier in wanted }
    for entry in read_table( os.path.join( project_root, MAP_RELATIVE_PATH ) ):
        if entry[ 'Status' ] != 'Imported':
            continue
        identifier = entry[ 'Image_Set_Sequential' ].split( ' ' )[ 0 ] or entry[ 'Identifier' ]
        if identifier in files:
            number = int( entry[ 'Identifier' ].rsplit( '_image_', 1 )[ 1 ] ) if entry[ 'Image_Set_Sequential' ] else 1
            files[ identifier ].append( ( number, entry ) )

    prepare = load_script_003()
    total_size = 0
    output_rows = []
    for identifier, row in wanted.items():
        name = row[ 'Added_File_Name' ] + ' (' + identifier + ')'
        entries = [ entry for _, entry in sorted( files[ identifier ], key = lambda pair: pair[ 0 ] ) ]
        if not entries:
            problems.append( name + ': no file of it is in the map.' )
            continue
        rotation, mirror, kind = row[ 'Rotation_In_Degrees_Clockwise' ], row[ 'Mirror' ] or 'None', row[ 'Kind' ]
        endings = sorted( { os.path.splitext( entry[ 'Added_File_Name' ] )[ 1 ].lower() for entry in entries } )
        turned = rotation != '0' or mirror != 'None'
        if kind == 'Video':
            others = [ ending for ending in endings if ending not in VIDEO_ENDINGS ]
            if others and turned:
                problems.append( name + ': the turn of a ' + others[ 0 ] + ' video cannot be set here without loss. For the human to decide.' )
        else:
            others = [ ending for ending in endings if ending not in IMAGE_ENDINGS ]
            if others and turned:
                problems.append( name + ': ' + others[ 0 ] + ' images cannot be turned here without loss. For the human to decide.' )
        for entry in entries if turned and not others else []:
            problem = cannot_be_turned( prepare, os.path.join( project_root, 'human', 'input', entry[ 'Imported_Path' ] ), kind )
            if problem:
                problems.append( name + ': ' + entry[ 'Added_File_Name' ] + ': ' + problem )
        for entry in entries:
            total_size += int( entry[ 'Size_In_Bytes' ] )
            output_rows.append( [ identifier, kind, entry[ 'Identifier' ], os.path.join( 'human', 'input', entry[ 'Imported_Path' ] ), entry[ 'Checksum' ],
                                  entry[ 'Size_In_Bytes' ], rotation, mirror ] )

    # --- Enough space ---
    free = shutil.disk_usage( os.path.dirname( os.path.abspath( arguments.input_manifest ) ) ).free
    if total_size * SPARE_SPACE > free:
        problems.append( 'Not enough space on the disk: the copies need %.1f GB, and %.1f GB are free.' % ( total_size / 1e9, free / 1e9 ) )

    if problems:
        stop( [ 'Not ready to prepare. ' + str( len( problems ) ) + ( ' problem:' if len( problems ) == 1 else ' problems:' ) ] + problems )

    os.makedirs( os.path.dirname( arguments.output_files ) or '.', exist_ok = True )
    with open( arguments.output_files, 'w' ) as output_file:
        output_file.write( '\t'.join( [
            'Dataset_Identifier (the image set, or the single file)', 'Kind (Image_Set, Video or Image)', 'Identifier (of the file)',
            'Imported_Path (of the original, relative to the project root)', 'Checksum (SHA-256 of the original, from the map)', 'Size_In_Bytes (of the original, from the map)',
            'Rotation_In_Degrees_Clockwise (from the manifest)', 'Mirror (from the manifest)' ] ) + '\n' )
        for output_row in output_rows:
            output_file.write( '\t'.join( output_row ) + '\n' )
    with open( arguments.output_check, 'w' ) as output_file:
        output_file.write( 'Item (what was checked)\tValue (what was found)\n' )
        for item, value in ( ( 'Manifest', arguments.input_manifest_identifier ), ( 'Manifest_Checksum', manifest_checksum ), ( 'Verified_By_The_Human', verified ),
                             ( 'Step_03_Run', step_03[ 0 ] ), ( 'Datasets', str( len( rows ) ) ), ( 'Files', str( len( output_rows ) ) ),
                             ( 'Size_In_Bytes', str( total_size ) ), ( 'Free_Space_In_Bytes', str( free ) ) ):
            output_file.write( item + '\t' + value + '\n' )
    print( 'Ready to prepare: ' + str( len( rows ) ) + ' datasets, ' + str( len( output_rows ) ) + ' files, %.1f GB' % ( total_size / 1e9 ) )


if __name__ == '__main__':
    main()
