#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 25 | Purpose: write the run log for a CABBAGE phase 2 step 2 run: what ran, from which template, with what changes, software versions, the labels checked, the training set written, and points for the human to evaluate
# Human: Eric Edsinger
# 2026-11-30: human depictions instead of labels, with their depictions_identifier (D64); no brightness (D63) (Eric, 2026-11-27).
# Adapted from phase 2 step 1's script 006.

"""
CABBAGE phase 2, step 2, script 003: write the run log (always the last script of a step)

For non-programmers: this records, in one readable file, everything needed to understand and repeat this run: when it ran, which
template it was copied from (and the git commit), which files in this run folder were changed after copying, the software, the
table of human depictions it read (with its checksum and its depictions_identifier, framework D64), what is in the training set, and what the human should look at. RUN-workflow.sh prints
the evaluation points from this log at the end of the run. They are the log's last section (CONVENTIONS.md convention 37).

Usage (normally called by the Snakefile):
    python3 003-python-write_run_log.py --input_run_folder . --input_config START_HERE-human_config.yaml ... (see the Snakefile)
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
    return ( 'version ' + '.'.join( str( part ) for part in versions[ -1 ][ 0 ] ) + ' (protocols/current/' + versions[ -1 ][ 1 ] + '), section "Phase 2", step 2' ) if versions else 'not found in protocols/current/'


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
        output_file.write( '# Software environment of this run (' + os.path.basename( prefix ) + '), written by 003\n' + text )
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


def depictions_identifier( table_path, project_root ):
    """depictions_human_<the table's import identifier>_<the details of its file name> (framework D64), from the map of imported files."""
    identifier = os.path.splitext( os.path.basename( table_path ) )[ 0 ]
    details = 'status_not_determinable'
    map_path = os.path.join( project_root, 'human', 'input', 'imported', 'human_input_identifiers.tsv' )
    if os.path.exists( map_path ):
        with open( map_path ) as input_file:
            for line in input_file:
                parts = line.rstrip( '\n' ).split( '\t' )
                if parts[ 0 ] == identifier and len( parts ) > 2:
                    match = re.match( r'^cabbage-phase_02-human_depictions-(.+)\.tsv$', parts[ 2 ] )
                    details = match.group( 1 ) if match else details
    return 'depictions_human_' + identifier + '_' + details


def main():
    parser = argparse.ArgumentParser( description = 'Write the run log for a CABBAGE phase 2 step 2 run' )
    for name in ( 'run_folder', 'config', 'human_depictions', 'images', 'table', 'written', 'project_root' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_run_log', required = True )
    parser.add_argument( '--output_environment', required = True )
    arguments = parser.parse_args()

    input_run_folder = os.path.abspath( arguments.input_run_folder )
    record_lines, files___checksums_at_copy = read_copy_record( input_run_folder )
    changed_files, added_files, removed_files = compare_with_copy( input_run_folder, files___checksums_at_copy )

    with open( arguments.input_config, 'r' ) as input_file:
        config_text = input_file.read()
    with open( arguments.input_table, 'r' ) as input_file:
        table_head = input_file.readline().rstrip( '\n' ).split( '\t' )
        table_rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
    with open( arguments.input_written, 'r' ) as input_file:
        written_text = input_file.read().strip()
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
        '- Human depictions: `' + depictions_identifier( arguments.input_human_depictions, project_root ) + '`, the table `' + arguments.input_human_depictions + '` (SHA-256 ' + checksum_of_file( arguments.input_human_depictions ) + ')',
        '- Images with human depictions: ' + str( len( table_rows ) ) + ' (`' + arguments.input_images + '`); the check found no problem (script 001)',
        '',
        '## Output (script 002)',
        '',
        '- ' + written_text,
        '- Images (PNG, without loss and without metadata) and their outlines in the YOLO segmentation format: `' + os.path.dirname( arguments.input_table ) + '/`',
        '- Software environment here: `' + arguments.output_environment + '`',
        '',
        '## By recording and use',
        '',
        '| Dataset | Use | Images | ' + ' | '.join( name.replace( 'number_of_', '' ).replace( '_outlines', '' ) + ' outlines' for name in table_head[ 6 : ] ) + ' |',
        '|---|---|---|' + '---|' * len( table_head[ 6 : ] ),
    ]
    groups = {}
    for row in table_rows:
        groups.setdefault( ( row[ 0 ], row[ 2 ] ), [] ).append( row )
    for ( dataset, use ), rows in sorted( groups.items() ):
        log_lines.append( '| ' + ' | '.join( [ dataset, use, str( len( rows ) ) ] + [ str( sum( int( row[ 6 + index ] ) for row in rows ) ) for index in range( len( table_head[ 6 : ] ) ) ] ) + ' |' )
    log_lines += [ '', '## Configuration used', '', '```yaml', config_text.rstrip( '\n' ), '```', '' ]
    # Last, as convention 37 asks: the evaluation points (RUN-workflow.sh prints them from here)
    log_lines += [
        '## Evaluation points (for the human)',
        '',
        '1. The counts: as many outlines per image as there are individuals and tags to see (fewer in the dark is expected).',
        '2. Training and validation: day and night in both, and validation images only from the validation stretches.',
        '3. A few images with their outlines drawn over them (in X-AnyLabeling, or from the YOLO label files): the outlines sit on the animals.',
        '4. Nothing from a test recording.',
        '',
    ]

    os.makedirs( os.path.dirname( arguments.output_run_log ) or '.', exist_ok = True )
    with open( arguments.output_run_log, 'w' ) as output_file:
        output_file.write( '\n'.join( log_lines ) )
    print( 'Wrote ' + arguments.output_run_log )


if __name__ == '__main__':
    main()
