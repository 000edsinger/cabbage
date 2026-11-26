#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: write the run log for a CABBAGE phase 1 step 2 run: what ran, from which template, with what changes, software versions, what the template was made from, and points for the human to evaluate
# Human: Eric Edsinger
# 2026-11-24: in step 2, describe datasets, with the contact sheets (Eric).
# 2026-11-22: working copy from 007's marked line; protocol version, environment, run tools, attempts; evaluation points last (reviews of 2026-11-21 and 2026-11-22, decided by Eric).

"""
CABBAGE phase 1, step 2, script 010: write the run log (always the last script of a step)

For non-programmers: this records, in one readable file, everything needed to understand and
repeat this run: when it ran, which template it was copied from (and the git commit), which
files in this run folder were changed after copying, the software versions, the selection the
manifest template was made from, the working copy and the contact sheets step 2 put in the human's
input_preparation folder (all it writes outside its run folder, by design), the template's report,
and what the human should look at. RUN-workflow.sh prints the evaluation points from this log at
the end of the run, just before the message for the human. They are the log's last section
(CONVENTIONS.md convention 37).

It also records what is needed to repeat the run exactly (reviews of 2026-11-22): the protocol
version the step follows (the newest protocols/current/CABBAGE_Protocol-version_*.md), the run tools'
checksums and whether they had changes not yet committed (the identity tool decides the run's
data), every attempt at the run (the console logs in logs/), and the whole software environment,
written to output/10-output/10-environment.txt (conda list --explicit).

Usage (normally called by the Snakefile):
    python3 010-python-write_run_log.py --input_run_folder . --input_config START_HERE-human_config.yaml \
        --input_check_table output/1-output/1-input_check.tsv --input_template output/6-output/6-<template>.tsv \
        --input_report output/6-output/6-template_report.md --input_message output/9-output/9-for_the_human.md \
        --input_sheets_table output/7-output/7-contact_sheets.tsv --input_light_summary output/8-output/8-light_summary.tsv --input_project_root ../../../.. \
        --output_run_log output/10-output/10-run_log.md --output_environment output/10-output/10-environment.txt
"""

import argparse
import datetime
import glob
import hashlib
import os
import platform
import re
import subprocess
import sys

import PIL
import pillow_heif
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
    return ( 'version ' + '.'.join( str( part ) for part in versions[ -1 ][ 0 ] ) + ' (protocols/current/' + versions[ -1 ][ 1 ] + '), section "Phase 1", step 2' ) if versions else 'not found in protocols/current/'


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
        output_file.write( '# Software environment of this run (' + os.path.basename( prefix ) + '), written by 009\n' + text )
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
    parser = argparse.ArgumentParser( description = 'Write the run log for a CABBAGE phase 1 step 2 run' )
    parser.add_argument( '--input_run_folder', required = True )
    parser.add_argument( '--input_config', required = True )
    parser.add_argument( '--input_check_table', required = True )
    parser.add_argument( '--input_template', required = True )
    parser.add_argument( '--input_report', required = True )
    parser.add_argument( '--input_message', required = True )
    parser.add_argument( '--input_sheets_table', required = True )
    parser.add_argument( '--input_light_summary', required = True )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--output_run_log', required = True )
    parser.add_argument( '--output_environment', required = True )
    arguments = parser.parse_args()

    input_run_folder = os.path.abspath( arguments.input_run_folder )
    record_lines, files___checksums_at_copy = read_copy_record( input_run_folder )
    changed_files, added_files, removed_files = compare_with_copy( input_run_folder, files___checksums_at_copy )

    with open( arguments.input_config, 'r' ) as input_file:
        config_text = input_file.read()
    with open( arguments.input_check_table, 'r' ) as input_file:
        input_file.readline()
        check_lines = [ line.rstrip( '\n' ).split( '\t', 1 ) for line in input_file if line.strip() ]
    with open( arguments.input_template, 'r' ) as input_file:
        number_of_columns = len( input_file.readline().split( '\t' ) )
        number_of_rows = sum( 1 for line in input_file if line.strip() )
    with open( arguments.input_report, 'r' ) as input_file:
        report_lines = input_file.read().splitlines()
    with open( arguments.input_message, 'r' ) as input_file:
        message_lines = input_file.read().splitlines()
    # The copy step 2 made: 008's marked line (not the latest version, which may be the human's revision)
    working_copy = next( ( line.split( ': ', 1 )[ 1 ] for line in message_lines if line.startswith( 'Step 2\'s copy of the template: ' ) ), 'not found in the message' )
    with open( arguments.input_sheets_table, 'r' ) as input_file:
        number_of_sheets = sum( 1 for line in input_file if line.strip() ) - 1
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
        '- ffprobe: ' + first_line_of_command( [ 'ffprobe', '-version' ] ),
        '- ffmpeg: ' + first_line_of_command( [ 'ffmpeg', '-version' ] ),
        '- Pillow: ' + PIL.__version__,
        '- pillow-heif: ' + pillow_heif.__version__,
        '- exiftool: ' + first_line_of_command( [ 'exiftool', '-ver' ] ),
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
    ]
    log_lines += [ '- ' + item + ': ' + value for item, value in check_lines ]
    log_lines += [
        '',
        '## Output',
        '',
        '- Manifest template: `' + arguments.input_template + '` (' + str( number_of_rows ) + ' rows, ' + str( number_of_columns ) + ' columns; SHA-256 ' + checksum_of_file( arguments.input_template ) + ')',
        '- Report: `' + arguments.input_report + '` (summarized below)',
        '- Contact sheets: `output/7-output/7-contact_sheets/` (' + str( number_of_sheets ) + '), `output/7-output/7-overview.jpg`, listed in `' + arguments.input_sheets_table + '`; copied for the human beside the working copy',
        '- The light of every image (script 008): `' + os.path.join( os.path.dirname( arguments.input_light_summary ), '8-brightness_of_every_image.tsv' ) + '`; per dataset: `' + arguments.input_light_summary + '`; sheets by brightness: `' + os.path.join( os.path.dirname( arguments.input_light_summary ), '8-light_sheets' ) + '/`, copied for the human in the contact sheets\' folder light/',
        '- What the human does next: `' + arguments.input_message + '` (printed at the end of the run, and below)',
        '- Working copy for the human (outside the run folder, by design; never overwritten): `' + working_copy + '`',
        '- Software environment: `' + arguments.output_environment + '`',
        '- Facts per image of each image set: `output/4-output/4-image_set_images/`; capture times from companion files: `output/5-output/5-image_set_capture_times/`',
        '',
        '## What the human does next',
        '',
    ]
    log_lines += [ line.replace( '# ', '### ', 1 ) if line.startswith( '#' ) else line for line in message_lines ]
    log_lines += [
        '',
        '## Template report',
        '',
    ]
    log_lines += [ line.replace( '# ', '### ', 1 ) if line.startswith( '#' ) else line for line in report_lines ]
    log_lines += [ '', '## Configuration used', '', '```yaml', config_text.rstrip( '\n' ), '```', '' ]
    # Last, as convention 37 asks: the evaluation points (RUN-workflow.sh prints them from here)
    log_lines += [
        '## Evaluation points (for the human)',
        '',
        '1. Rows: every dataset you selected has one row, and the counts by kind look right (report, first lines).',
        '2. Facts: open the template and look at a few videos and image sets you know; their sizes, times and intervals should match what you know of them.',
        '3. Worth a look: each item in the report\'s "Worth a look" list is understood, or noted for the manifest.',
        '4. Contact sheets: the overview and one sheet per dataset are there, and each shows the dataset you think it is.',
        '5. The working copy: the message names the manifest to work on and the next version\'s name; any earlier manifests it lists are not this one.',
        '6. Then the manifest: describe each dataset, with the sheets beside you, and the AI adds and imports it with your approval.',
        '',
    ]

    os.makedirs( os.path.dirname( arguments.output_run_log ) or '.', exist_ok = True )
    with open( arguments.output_run_log, 'w' ) as output_file:
        output_file.write( '\n'.join( log_lines ) )
    print( 'Wrote ' + arguments.output_run_log )


if __name__ == '__main__':
    main()
