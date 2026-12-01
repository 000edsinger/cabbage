#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: write the run log for a CABBAGE phase 2 step 3 run: what ran, from which template, with what changes, software, the GPU machine, the training, the scores on the validation images by brightness, and points for the human to evaluate
# Human: Eric Edsinger
# 2026-11-30: the validation scores are no longer by brightness (Eric, 2026-11-27, framework D63).
# Adapted from phase 2 step 2's script 003.

"""
CABBAGE phase 2, step 3, script 005: write the run log (always the last script of a step)

For non-programmers: this records, in one readable file, everything needed to understand and repeat this run: when it ran, which
template it was copied from (and the git commit), which files in this run folder were changed after copying, the software here and
on the GPU machine, the training set it read, how the training went, the scores on the validation images, and what the
human should look at. RUN-workflow.sh prints
the evaluation points from this log at the end of the run. They are the log's last section (CONVENTIONS.md convention 37).

Usage (normally called by the Snakefile):
    python3 005-python-write_run_log.py --input_run_folder . --input_config START_HERE-human_config.yaml ... (see the Snakefile)
"""

import argparse
import json
import datetime
import glob
import hashlib
import os
import platform
import re
import subprocess
import sys

import PIL
import yaml

COPY_RECORD_NAME = 'copied_from_template.tsv'
NOT_COMPARED_PATHS = ( 'output', 'logs', '.snakemake', COPY_RECORD_NAME, 'run_identity.tsv', '__pycache__' )


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def checksum_of_file( input_path ):
    digest = hashlib.sha256()
    with open( input_path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( 1048576 ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def first_line_of_command( command ):
    try:
        result = subprocess.run( command, capture_output = True, text = True )
        text = ( result.stdout or result.stderr ).strip()
        return text.splitlines()[ 0 ] if text else 'not available'
    except FileNotFoundError:
        return 'not available'


def run_tools_state( project_root ):
    """The run tools' git commit, whether they had uncommitted changes, and each tool's checksum."""
    tools_folder = os.path.join( project_root, 'code', 'cabbage_RUN_tools' )
    commit = subprocess.run( [ 'git', '-C', project_root, 'rev-parse', 'HEAD' ], capture_output = True, text = True )
    status = subprocess.run( [ 'git', '-C', project_root, 'status', '--porcelain', '--', os.path.join( 'code', 'cabbage_RUN_tools' ) ], capture_output = True, text = True )
    lines = [ '- Run tools at git commit ' + ( commit.stdout.strip() if commit.returncode == 0 else 'none (not a git repository)' ) +
              ( '; changes not yet committed: ' + ' '.join( status.stdout.split() ) if status.stdout.strip() else ( '; no changes not yet committed' if status.returncode == 0 else '' ) ) ]
    for path in sorted( glob.glob( os.path.join( tools_folder, 'RUN-*.sh' ) ) ):
        lines.append( '- ' + os.path.basename( path ) + ': SHA-256 ' + checksum_of_file( path ) )
    return lines


def protocol_version( project_root ):
    names = glob.glob( os.path.join( project_root, 'protocols', 'current', 'CABBAGE_Protocol-version_*.md' ) )   # the built protocol (layout of 2026-11-25)
    versions = sorted( ( tuple( int( part ) for part in re.findall( r'[0-9]+', os.path.basename( name ).split( 'version_' )[ 1 ] ) ), os.path.basename( name ) ) for name in names )
    return ( 'version ' + '.'.join( str( part ) for part in versions[ -1 ][ 0 ] ) + ' (protocols/current/' + versions[ -1 ][ 1 ] + '), section "Phase 2", step 3' ) if versions else 'not found in protocols/current/'


def write_environment( output_path ):
    """Every package of the active conda environment, exactly (conda list --explicit); returns a one-line summary."""
    conda = os.environ.get( 'CONDA_EXE', 'conda' )
    prefix = os.environ.get( 'CONDA_PREFIX', sys.prefix )
    try:
        result = subprocess.run( [ conda, 'list', '--explicit', '--prefix', prefix ], capture_output = True, text = True )
        text = result.stdout if result.returncode == 0 and result.stdout.strip() else ''
    except FileNotFoundError:
        text = ''
    if not text:
        result = subprocess.run( [ sys.executable, '-m', 'pip', 'freeze' ], capture_output = True, text = True )
        text = '# conda list --explicit was not available; pip freeze instead\n' + result.stdout
    os.makedirs( os.path.dirname( output_path ) or '.', exist_ok = True )
    with open( output_path, 'w' ) as output_file:
        output_file.write( '# Software environment of this run (' + os.path.basename( prefix ) + '), written by 005\n' + text )
    return str( sum( 1 for line in text.splitlines() if line and not line.startswith( ( '#', '@' ) ) ) ) + ' packages'


def read_copy_record( input_run_folder ):
    copy_record_path = os.path.join( input_run_folder, COPY_RECORD_NAME )
    if not os.path.exists( copy_record_path ):
        stop( [ COPY_RECORD_NAME + ' is missing from the run folder.',
                'Run folders are made with code/cabbage_RUN_tools/RUN-copy_step_template_to_analysis.sh, which writes it.' ] )
    record_lines = []
    files___checksums_at_copy = {}
    with open( copy_record_path, 'r' ) as input_file:
        for line in input_file:
            line = line.rstrip( '\n' )
            if line.startswith( '#' ):
                record_lines.append( line.lstrip( '# ' ) )
                continue
            parts = line.split( '\t' )
            if len( parts ) == 2 and not parts[ 0 ].startswith( 'File_Path' ):
                files___checksums_at_copy[ parts[ 0 ] ] = parts[ 1 ]
    return record_lines, files___checksums_at_copy


def compare_with_copy( input_run_folder, files___checksums_at_copy ):
    current_files = []
    for folder, subfolders, file_names in os.walk( input_run_folder ):
        relative_folder = os.path.relpath( folder, input_run_folder )
        subfolders[ : ] = [ subfolder for subfolder in subfolders
                            if os.path.normpath( os.path.join( relative_folder, subfolder ) ).split( os.sep )[ 0 ] not in NOT_COMPARED_PATHS ]
        for file_name in file_names:
            relative_path = os.path.normpath( os.path.join( relative_folder, file_name ) )
            if relative_path.split( os.sep )[ 0 ] in NOT_COMPARED_PATHS:
                continue
            current_files.append( relative_path )
    changed_files = [ path for path in current_files if path in files___checksums_at_copy
                      and checksum_of_file( os.path.join( input_run_folder, path ) ) != files___checksums_at_copy[ path ] ]
    added_files = sorted( path for path in current_files if path not in files___checksums_at_copy )
    removed_files = sorted( path for path in files___checksums_at_copy if path not in current_files )
    return sorted( changed_files ), added_files, removed_files


def main():
    parser = argparse.ArgumentParser( description = 'Write the run log for a CABBAGE phase 2 step 3 run' )
    for name in ( 'run_folder', 'config', 'images', 'results', 'record', 'summary', 'project_root' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_run_log', required = True )
    parser.add_argument( '--output_environment', required = True )
    arguments = parser.parse_args()

    input_run_folder = os.path.abspath( arguments.input_run_folder )
    record_lines, files___checksums_at_copy = read_copy_record( input_run_folder )
    changed_files, added_files, removed_files = compare_with_copy( input_run_folder, files___checksums_at_copy )

    with open( arguments.input_config, 'r' ) as input_file:
        config_text = input_file.read()
    with open( arguments.input_images, 'r' ) as input_file:
        input_file.readline()
        image_rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
    with open( arguments.input_record, 'r' ) as input_file:
        record_text = input_file.read()
    with open( arguments.input_summary, 'r' ) as input_file:
        summary_head = input_file.readline().rstrip( '\n' ).split( '\t' )
        summary_rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
    epochs_path = os.path.join( arguments.input_results, 'train', 'results.csv' )
    epochs_run = sum( 1 for line in open( epochs_path ) ) - 1 if os.path.exists( epochs_path ) else 0
    metrics_path = os.path.join( arguments.input_results, 'validation_metrics.json' )
    metrics = json.load( open( metrics_path ) ) if os.path.exists( metrics_path ) else {}
    project_root = os.path.abspath( arguments.input_project_root )
    environment_summary = write_environment( arguments.output_environment )
    attempts = sorted( os.path.basename( path ) for path in glob.glob( os.path.join( input_run_folder, 'logs', 'RUN-workflow-*.log' ) ) )

    started_at = os.environ.get( 'CABBAGE_RUN_STARTED_AT', 'not recorded (run without RUN-workflow.sh)' )
    finished_at = datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' )

    log_lines = [
        '# Run log: ' + os.path.basename( input_run_folder ),
        '',
        '- Step: ' + os.path.basename( os.path.dirname( input_run_folder ) ),
        '- Phase: ' + os.path.basename( os.path.dirname( os.path.dirname( input_run_folder ) ) ),
        '- Run folder: ' + input_run_folder,
        '- Started: ' + started_at,
        '- Log written: ' + finished_at,
        '- Status: success (this log is written only after every earlier rule finished)',
        '- Attempts: ' + str( len( attempts ) ) + ( ' (console logs in logs/: ' + ', '.join( attempts ) + ')' if attempts else ' (no console log: run without RUN-workflow.sh)' ),
        '- Protocol followed: ' + protocol_version( project_root ),
        '',
        '## Where this run came from',
        '',
    ]
    log_lines += [ '- ' + record_line for record_line in record_lines ]
    identity_path = os.path.join( input_run_folder, 'run_identity.tsv' )
    if os.path.exists( identity_path ):
        with open( identity_path, 'r' ) as input_file:
            input_file.readline()
            for line in input_file:
                parts = line.rstrip( '\n' ).split( '\t' )
                if len( parts ) == 3:
                    log_lines.append( '- Identity, ' + parts[ 0 ] + ': ' + parts[ 1 ] + ' (' + parts[ 2 ] + ')' )
    log_lines += [ '', '## Changes made in this run folder after copying', '' ]
    if not ( changed_files or added_files or removed_files ):
        log_lines.append( 'None: every file is as copied from the template.' )
    for path in changed_files:
        log_lines.append( '- Changed: ' + path )
    for path in added_files:
        log_lines.append( '- Added: ' + path )
    for path in removed_files:
        log_lines.append( '- Removed: ' + path )

    log_lines += [
        '',
        '## Software',
        '',
        '- Python: ' + platform.python_version() + ' (' + sys.executable + ')',
        '- Snakemake: ' + first_line_of_command( [ 'snakemake', '--version' ] ),
        '- ffmpeg: ' + first_line_of_command( [ 'ffmpeg', '-version' ] ),
        '- jpegtran: ' + first_line_of_command( [ 'jpegtran', '-version' ] ),
        '- Pillow: ' + PIL.__version__,
        '- PyYAML: ' + yaml.__version__,
        '- Machine: ' + platform.node() + ', ' + platform.platform(),
        '- Whole environment: `' + arguments.output_environment + '` (' + environment_summary + ', conda list --explicit)',
        '',
        '## Run tools (code/cabbage_RUN_tools/: the identity tool decides the run\'s data)',
        '',
    ]
    log_lines += run_tools_state( project_root )
    log_lines += [
        '',
        '## Input (script 001)',
        '',
        '- Training set (phase 2 step 2): ' + str( sum( row[ 2 ] == 'train' for row in image_rows ) ) + ' images for training, ' + str( sum( row[ 2 ] == 'validation' for row in image_rows ) ) + ' for validation (`' + arguments.input_images + '`)',
        '',
        '## GPU machine (whole record, with every package: `' + arguments.input_record + '`)',
        '',
    ]
    log_lines += [ line for line in record_text.splitlines() if line.startswith( ( '- GPU: ', '- Time, ' ) ) ]
    log_lines += [
        '',
        '## Training (script 003, on the GPU machine)',
        '',
        '- Epochs run: ' + str( epochs_run ) + ' (scores of each: `' + epochs_path + '`; Ultralytics\' plots beside it)',
        '- Best model: `' + os.path.join( arguments.input_results, 'train', 'weights', 'best.pt' ) + '`',
        '- Ultralytics\' scores of the best model on the validation images: ' + ( ', '.join( '%s %.3f' % ( key, value ) for key, value in sorted( metrics.items() ) ) if metrics else 'not recorded' ),
        '',
        '## On the validation images (script 004; overlays in output/4-output/)',
        '',
        '| ' + ' | '.join( name.split( ' (' )[ 0 ].replace( '_', ' ' ) for name in summary_head ) + ' |',
        '|' + '---|' * len( summary_head ),
    ]
    log_lines += [ '| ' + ' | '.join( row ) + ' |' for row in summary_rows ]
    log_lines += [ '', '## Configuration used', '', '```yaml', config_text.rstrip( '\n' ), '```', '' ]
    # Last, as convention 37 asks: the evaluation points (RUN-workflow.sh prints them from here)
    log_lines += [
        '## Evaluation points (for the human)',
        '',
        '1. The overlays of the validation images (output/4-output/): green the human, magenta the model. Misses and false finds, and where they are.',
        '2. Precision and recall per class, and the overlays per image: where the model fails, and whether more human depictions of such images would help.',
        '3. The training curves (results.png beside results.csv): whether the validation scores were still improving at the end.',
        '4. Only 10 or so validation images: the scores are rough. The final test on the test recordings comes later, with the human\'s approval.',
        '5. The pod: stopped.',
        '',
    ]

    os.makedirs( os.path.dirname( arguments.output_run_log ) or '.', exist_ok = True )
    with open( arguments.output_run_log, 'w' ) as output_file:
        output_file.write( '\n'.join( log_lines ) )
    print( 'Wrote ' + arguments.output_run_log )


if __name__ == '__main__':
    main()
