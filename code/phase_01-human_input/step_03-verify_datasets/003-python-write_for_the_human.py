#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: tell the human exactly what to do in a round of phase 1 step 3: where the contact sheets are, what to look at, and what to do if everything is right and if it is not; put a copy of the sheets in the human's input_preparation folder
# Human: Eric Edsinger

"""
CABBAGE phase 1, step 3, script 003: write what the human does next

For non-programmers: step 3 goes in rounds. Each run checks one version of your manifest and shows you the datasets as that
version describes them. This script writes what you do with it, the same for every user and every AI (RUN-workflow.sh prints
it as the last thing of the run, and the AI relays it):

1. what was checked, what is worth a look, and which columns later phases still need;
2. where the contact sheets are: a copy of them, put in human/research_notebook/input_preparation/cabbage_inputs/phase_01/
   as <manifest name>-contact_sheets/ (never overwriting a folder there);
3. what to look at;
4. what to do if everything is right, and if not: the version to download and the name of the next one.

With --refresh_only, nothing is copied: the message is written again with the manifest's latest version and next name as they
are now. RUN-workflow.sh uses it when a finished run is run again.

Usage (normally called by the Snakefile):
    python3 003-python-write_for_the_human.py --input_project_root ../../../.. --input_manifest_name <...-updated_01.tsv> \
        --input_manifest output/1-output/1-manifest_checked.tsv --input_findings output/1-output/1-findings.tsv \
        --input_contact_sheets output/2-output/2-contact_sheets --input_overview output/2-output/2-overview.jpg \
        --output_message output/3-output/3-for_the_human.md
"""

import argparse
import collections
import os
import re
import shutil
import sys

PREPARATION_RELATIVE = os.path.join( 'human', 'research_notebook', 'input_preparation', 'cabbage_inputs', 'phase_01' )
MAXIMUM_NAMES = 5


def count_text( count, one, many ):
    return str( count ) + ' ' + ( one if count == 1 else many )


def copy_contact_sheets( folder, name, sheets, overview, refresh_only ):
    """Put a copy of the sheets in folder, unless there is one. Return a note."""
    target = os.path.join( folder, name )
    if os.path.isdir( target ):
        return 'already there'
    if refresh_only:
        return 'not found: moved or deleted since the run; the run\'s own copy is in its output'
    unfinished = target + '-being_copied'
    if os.path.isdir( unfinished ):
        shutil.rmtree( unfinished )   # left by an interrupted run of this script
    shutil.copytree( sheets, unfinished )
    shutil.copyfile( overview, os.path.join( unfinished, '0-overview.jpg' ) )
    os.rename( unfinished, target )
    return 'copied there by this run'


def main():
    parser = argparse.ArgumentParser( description = 'Write what the human does in a round of phase 1 step 3' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_manifest_name', required = True, help = 'the name the human gave this version' )
    parser.add_argument( '--input_manifest', required = True, help = 'the checked manifest (the rows with Include Yes)' )
    parser.add_argument( '--input_findings', required = True )
    parser.add_argument( '--input_contact_sheets', required = True )
    parser.add_argument( '--input_overview', required = True )
    parser.add_argument( '--output_message', required = True, help = 'the message file, or - to print it' )
    parser.add_argument( '--refresh_only', action = 'store_true', help = 'copy nothing; write the message with the current versions' )
    arguments = parser.parse_args()

    match = re.fullmatch( r'(.+)-updated_([0-9]{2,})\.tsv', arguments.input_manifest_name )
    if not match:
        print( 'CRITICAL ERROR: the manifest\'s name does not end in -updated_NN.tsv: ' + arguments.input_manifest_name, file = sys.stderr )
        sys.exit( 1 )
    base, number = match.group( 1 ), int( match.group( 2 ) )
    preparation_folder = os.path.join( arguments.input_project_root, PREPARATION_RELATIVE )
    os.makedirs( preparation_folder, exist_ok = True )
    sheets_name = arguments.input_manifest_name[ : -len( '.tsv' ) ] + '-contact_sheets'
    sheets_note = copy_contact_sheets( preparation_folder, sheets_name, arguments.input_contact_sheets, arguments.input_overview, arguments.refresh_only )
    versions = sorted( { number } | { int( found.group( 1 ) ) for found in ( re.fullmatch( re.escape( base ) + r'-updated_([0-9]{2,})\.tsv', name ) for name in os.listdir( preparation_folder ) ) if found } )
    latest_name, next_name = base + '-updated_%02d.tsv' % versions[ -1 ], base + '-updated_%02d.tsv' % ( versions[ -1 ] + 1 )

    with open( arguments.input_manifest, 'r', encoding = 'utf-8' ) as input_file:
        number_of_datasets = sum( 1 for line in input_file if line.strip() ) - 1
    groups = { 'Worth a look': collections.OrderedDict(), 'Still empty': collections.OrderedDict() }
    with open( arguments.input_findings, 'r', encoding = 'utf-8' ) as input_file:
        input_file.readline()
        for line in input_file:
            kind, column, value, message, name, _ = line.rstrip( '\n' ).split( '\t' )
            if kind in groups:
                groups[ kind ].setdefault( ( column, value, message ), [] ).append( name )

    lines = [
        '# Phase 1 step 3: verify your datasets (manifest version ' + '%02d' % number + ')',
        '',
        '## What was checked',
        '',
        '- ' + arguments.input_manifest_name + ': ' + count_text( number_of_datasets, 'dataset', 'datasets' ) + ', no problems.',
    ]
    for ( column, value, message ), names in groups[ 'Worth a look' ].items():
        lines.append( '- Worth a look: ' + column + ( ' "' + value + '"' if value else '' ) + ': ' + message + ' (' + '; '.join( names[ : MAXIMUM_NAMES ] ) +
                      ( '; and ' + str( len( names ) - MAXIMUM_NAMES ) + ' more' if len( names ) > MAXIMUM_NAMES else '' ) + ')' )
    if groups[ 'Still empty' ]:
        lines.append( '- Still empty, and can wait: ' + '; '.join( column + ' (' + message + ( '' if len( names ) == number_of_datasets else '; ' + count_text( len( names ), 'dataset', 'datasets' ) ) + ')'
                                                                   for ( column, _, message ), names in groups[ 'Still empty' ].items() ) )
    lines += [
        '',
        '## What you do (protocol, section "Phase 1", step 3)',
        '',
        'Look at the contact sheets (0-overview.jpg first, then one sheet per dataset). They show the datasets as this version of your manifest describes them:',
        '   ' + os.path.join( PREPARATION_RELATIVE, sheets_name ) + '/  (' + sheets_note + ')',
        '',
        '- The same way up: every dataset shows the scene the same way round.',
        '- The usable part: each starts and ends where you said; every image in between will be processed.',
        '- The right dataset: each is the recording you think it is, with the conditions you gave.',
        '',
        '**If everything is right,** tell the AI so. That ends the rounds, and step 4 prepares the datasets from this version.',
        '',
        '**If something is not right:**',
        '1. Download the manifest. Its latest version is:',
        '   ' + os.path.join( PREPARATION_RELATIVE, latest_name ),
        '2. Correct it, and upload it to the same folder with the number raised by one:',
        '   ' + os.path.join( PREPARATION_RELATIVE, next_name ),
        '   or tell the AI in your own words what to correct; it shows you every change before saving.',
        '3. Tell the AI it is ready. The AI checks it, adds and imports it with your approval, and runs step 3 again on it.',
        '',
    ]
    if versions[ -1 ] > number:
        lines += [ 'Note: a later version than the one checked here is already in your folder (' + latest_name + '). If it is ready, tell the AI.', '' ]
    if arguments.output_message == '-':
        sys.stdout.write( '\n'.join( lines ) )
        return
    os.makedirs( os.path.dirname( arguments.output_message ) or '.', exist_ok = True )
    with open( arguments.output_message, 'w', encoding = 'utf-8' ) as output_file:
        output_file.write( '\n'.join( lines ) )
    print( 'Wrote ' + arguments.output_message + '; contact sheets: ' + os.path.join( PREPARATION_RELATIVE, sheets_name ) + ' (' + sheets_note + ')' )


if __name__ == '__main__':
    main()
