#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: tell the human exactly what to do after phase 1 step 2: where the contact sheets are, where the manifest template is and where to provide it, and which columns to address; put a working copy of both in the human's input_preparation folder
# Human: Eric Edsinger
# 2026-11-24: in step 2, describe datasets, with the contact sheets (Eric).
# 2026-11-22: identity-named copies and further names, other tables listed, --refresh_only, the marked line for step 1's copy (reviews of 2026-11-21 and 2026-11-22, decided by Eric).

"""
CABBAGE phase 1, step 2, script 009: write what the human does next

For non-programmers: an AI cannot be trusted to tell the human everything they need at the end
of a step (Eric, 2026-11-21), so this script writes it, the same for every user and every AI.
RUN-workflow.sh prints it as the last thing of the run, and the AI relays it. It says:

1. what was found, in a few lines (counts, and anything worth a look);
2. the table to update: a working copy of the template, which this script puts in
   human/research_notebook/input_preparation/cabbage_inputs/phase_01/ as
   <template name>-updated_00.tsv (exactly what step 2 produced; never overwriting a file there), and the contact sheets beside it, in
   <template name>-contact_sheets/ (the run's own copy stays in its output);
3. that each revision is saved with the number raised by one (-updated_01, -updated_02, ...),
   so earlier versions stay beside it (Eric, 2026-11-21), and which version is the latest;
4. which columns to address now, and that the rest can wait;
5. any earlier tables in the folder that this one does not include (from another selection, or
   another run on the same selection), so no earlier work is mistaken for this table or lost.

Another run on the same selection makes a template of the same name. If its -updated_00 is already
there and differs (for example, the scripts were corrected, or -updated_00 itself was edited), the
earlier files are left as they are, and this run's copy is named with the run's identity:
<template name>-<data_NN-code_NN-settings_NN>-updated_00.tsv, with its own revisions. If that name
too is taken by a different table, the copy is named <template name>-<identity>-made_<YYYYMMDD_HHMMSS>
-updated_00.tsv. The message says so plainly and names the earlier files (Eric, 2026-11-22;
reviews of 2026-11-21 and 2026-11-22). Its line "Step 2's copy of the template:" always names the
copy this step made, for the run log.

With --refresh_only, nothing is copied: the message is written again with the table's current
latest version and next name. RUN-workflow.sh uses it when a finished run is run again, so a
human who has saved revisions since is never told to save over one (Eric, 2026-11-22).

The version the human is happy with is the manifest: the AI adds that file, under its own name,
and imports it.

It follows the protocol (protocols/, section "Phase 1", step 2).

Usage (normally called by the Snakefile):
    python3 009-python-write_for_the_human.py --input_project_root ../../../.. --input_rows output/2-output/2-rows_of_the_selection.tsv \
        --input_template output/6-output/6-<template>.tsv --input_report output/6-output/6-template_report.md \
        --input_contact_sheets output/7-output/7-contact_sheets --input_overview output/7-output/7-overview.jpg \
        --input_run_identity data_01-code_01-settings_01 --output_message output/9-output/9-for_the_human.md
    (add --refresh_only, with --output_message -, to print the message with the current versions and copy nothing)
"""

import argparse
import collections
import datetime
import filecmp
import glob
import os
import re
import shutil
import sys

PREPARATION_RELATIVE = os.path.join( 'human', 'research_notebook', 'input_preparation', 'cabbage_inputs', 'phase_01' )
ADDED_RELATIVE = os.path.join( 'human', 'input', 'added', 'cabbage_inputs', 'phase_01' )
COLUMNS_NOW = [
    ( 'Include', 'already Yes; set it to No, or delete the row, if a contact sheet shows that you don\'t want the dataset after all.' ),
    ( 'Rotation_In_Degrees_Clockwise', '0, 90, 180 or 270: the turn that shows every dataset the same way up.' ),
    ( 'Mirror', 'optional: None or Horizontal (empty means None).' ),
]


def count_text( count, one, many ):
    return str( count ) + ' ' + ( one if count == 1 else many )


def series( folder, base ):
    """The versions of one working table in folder: [ ( number, name ) ], from base-updated_00.tsv up."""
    return sorted( ( int( match.group( 1 ) ), name ) for name in os.listdir( folder )
                   for match in [ re.match( re.escape( base ) + r'-updated_([0-9]{2,})\.tsv$', name ) ] if match )


def choose_working_copy( folder, template, template_base, identity, refresh_only ):
    """Which name the step's copy of the template has, copying it there unless refresh_only.

    Tries <base>, then <base>-<identity>, then <base>-<identity>-made_<time>: the first whose -updated_00 is missing (copied
    there) or identical to the template (already there). Returns ( base, note, names of earlier tables passed over ).
    """
    passed_over = []
    candidates = [ template_base, template_base + '-' + identity ]
    if refresh_only:
        candidates += sorted( ( name[ : -len( '-updated_00.tsv' ) ] for name in
                                ( os.path.basename( path ) for path in glob.glob( os.path.join( glob.escape( folder ), template_base + '-' + identity + '-made_*-updated_00.tsv' ) ) ) ) )
    else:
        candidates.append( template_base + '-' + identity + '-made_' + datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y%m%d_%H%M%S' ) )
    for base in candidates:
        first = os.path.join( folder, base + '-updated_00.tsv' )
        if not os.path.exists( first ):
            if refresh_only:
                return base, 'not found: moved or deleted since the run', passed_over
            shutil.copyfile( template, first )
            return base, 'copied there by this run', passed_over
        if filecmp.cmp( first, template, shallow = False ):
            return base, 'already there, identical to this run\'s template', passed_over
        passed_over += [ name for _, name in series( folder, base ) ]
    return candidates[ -1 ], 'not found', passed_over


def worth_a_look( report_path ):
    """Return [ ( title, count, first items ) ] from the report's "Worth a look" section."""
    with open( report_path, 'r' ) as input_file:
        text = input_file.read()
    section = text.split( '## Worth a look', 1 )[ -1 ].split( '\n## ', 1 )[ 0 ]
    found = []
    for block in re.split( r'\n(?=\*\*)', section.strip() ):
        match = re.match( r'\*\*(.+?)\*\* \(([0-9]+)\)', block )
        if match:
            items = [ line[ 2 : ] for line in block.splitlines() if line.startswith( '- ' ) and not line.startswith( '- and ' ) ]
            found.append( ( match.group( 1 ), int( match.group( 2 ) ), items[ : 3 ] ) )
    return found


def copy_contact_sheets( folder, base, sheets, overview, light_sheets, refresh_only ):
    """Put a copy of the sheets beside the working copy, unless there is one. Return ( folder name, note )."""
    target = os.path.join( folder, base + '-contact_sheets' )
    if os.path.isdir( target ):
        return os.path.basename( target ), 'already there'
    if refresh_only:
        return os.path.basename( target ), 'not found: moved or deleted since the run; the run\'s own copy is in its output'
    unfinished = target + '-being_copied'
    if os.path.isdir( unfinished ):
        shutil.rmtree( unfinished )   # left by an interrupted run of this script
    shutil.copytree( sheets, unfinished )
    shutil.copyfile( overview, os.path.join( unfinished, '0-overview.jpg' ) )
    shutil.copytree( light_sheets, os.path.join( unfinished, 'light' ) )   # script 008's sheets by brightness (Eric, 2026-11-26)
    os.rename( unfinished, target )
    return os.path.basename( target ), 'copied there by this run'


def main():
    parser = argparse.ArgumentParser( description = 'Write what the human does after phase 1 step 2' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_rows', required = True )
    parser.add_argument( '--input_template', required = True )
    parser.add_argument( '--input_report', required = True )
    parser.add_argument( '--input_contact_sheets', required = True )
    parser.add_argument( '--input_overview', required = True )
    parser.add_argument( '--input_light_sheets', required = True, help = "script 008's sheets by brightness" )
    parser.add_argument( '--input_light_summary', required = True, help = "script 008's summary of the light of each dataset" )
    parser.add_argument( '--input_run_identity', required = True, help = 'data_NN-code_NN-settings_NN of this run' )
    parser.add_argument( '--output_message', required = True, help = 'the message file, or - to print it' )
    parser.add_argument( '--refresh_only', action = 'store_true', help = 'copy nothing; write the message with the current versions' )
    arguments = parser.parse_args()
    project_root = os.path.abspath( arguments.input_project_root )

    with open( arguments.input_rows, 'r' ) as input_file:
        input_file.readline()
        kinds = collections.Counter( line.split( '\t', 1 )[ 0 ] for line in input_file if line.strip() )

    # The working copy for the human: never overwrite a file already there
    preparation_folder = os.path.join( project_root, PREPARATION_RELATIVE )
    os.makedirs( preparation_folder, exist_ok = True )
    # <template name without the script number>-updated_00.tsv; revisions -updated_01, -updated_02, ... (Eric, 2026-11-21)
    template_base = re.sub( r'^[0-9]+-', '', os.path.basename( arguments.input_template ) )[ : -len( '.tsv' ) ]
    base, copy_note, earlier_same_import = choose_working_copy( preparation_folder, arguments.input_template, template_base,
                                                                arguments.input_run_identity, arguments.refresh_only )
    working_copy = os.path.join( preparation_folder, base + '-updated_00.tsv' )
    sheets_name, sheets_note = copy_contact_sheets( preparation_folder, base, arguments.input_contact_sheets, arguments.input_overview, arguments.input_light_sheets, arguments.refresh_only )
    versions = series( preparation_folder, base ) or [ ( 0, base + '-updated_00.tsv' ) ]
    latest_number, latest_name = versions[ -1 ]
    next_name = base + '-updated_%02d.tsv' % ( latest_number + 1 )
    # Every other manifest in the folder: from other selections, or other runs on this selection. The selections (step 1) are not mentioned.
    this_series = { name for _, name in versions }
    other_tables = sorted( name for name in os.listdir( preparation_folder )
                           if re.match( r'.+-human_manifest_template-.+-updated_[0-9]{2,}\.tsv$', name ) and name not in this_series and name not in earlier_same_import )

    with open( arguments.input_light_summary, 'r' ) as input_file:
        input_file.readline()
        light = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]
    measured = [ row for row in light if not row[ 3 ].startswith( 'status_' ) ]
    light_text = ( 'Brightness from %s to %s over all datasets.' % ( min( measured, key = lambda row: float( row[ 3 ] ) )[ 3 ], max( measured, key = lambda row: float( row[ 5 ] ) )[ 5 ] ) ) if measured else ''
    lines = [
        '# Phase 1 step 2 is done: what you do next',
        '',
        '## What was found',
        '',
        '- Selected: ' + count_text( sum( kinds.values() ), 'dataset', 'datasets' ) + ': ' +
        ', '.join( count_text( kinds[ kind ], one, many ) for kind, one, many in
                   ( ( 'Image_Set', 'image set', 'image sets' ), ( 'Video', 'video', 'videos' ), ( 'Image', 'single image', 'single images' ),
                     ) if kinds[ kind ] ) + '.',
    ]
    for title, count, items in worth_a_look( arguments.input_report ):
        lines.append( '- ' + title + ': ' + str( count ) + ( ', for example ' + '; '.join( items ) if items else '' ) + ( ' (all in the report)' if count > len( items ) else '' ) )
    lines += [ '', '## What you do (protocol, section "Phase 1", step 2)', '' ]
    if earlier_same_import:
        lines += [
            '**Note: the folder already held a different table of the same selection (from an earlier run, or edited in place), so this run\'s table has a new name.**',
            'The earlier files are left as they are, and are not this table: ' + ', '.join( earlier_same_import ) + '.',
            'Carry over anything you want from them (the AI can do it), or ask the AI what differs.',
            '',
        ]
    if other_tables:
        lines += [
            'Also in the folder, from other selections or runs, and not this table: ' + ', '.join( other_tables ) + '.',
            'Edits made in them are not in this table; carry over anything you want (the AI can do it).',
            '',
        ]
    lines += [
        '1. Look at the contact sheets (0-overview.jpg first, then one sheet per dataset):',
        '   ' + os.path.join( PREPARATION_RELATIVE, sheets_name ) + '/  (' + sheets_note + ')',
        '   They show the datasets as a viewer does, before any turn you give them.',
        '   In its folder light/, the sheets by brightness (0-overview_by_light.jpg first, then one per dataset): images from the darkest',
        '   to the brightest in ten steps, each as it is and brightened for the eye. ' + light_text,
        '   Choose the darkest brightness at which you can still see the individuals, and write it in darkest_usable_brightness',
        '   (the same on every row; empty means every image is used). Darker images are left out from phase 2 on, recorded as too dark.',
        '2. Download the manifest. Its latest version is:',
        '   ' + os.path.join( PREPARATION_RELATIVE, latest_name ) + ( '  (step 2\'s copy)' if latest_number == 0 else '  (your latest revision)' ),
        '3. Upload your version to the same folder, with the number raised by one:',
        '   ' + os.path.join( PREPARATION_RELATIVE, next_name ),
        '   and raise it by one again with each later version. Earlier versions stay beside it.',
        '4. In your version, address these columns:',
    ]
    lines += [ '   - ' + name + ': ' + meaning for name, meaning in COLUMNS_NOW ]
    lines += [
        '',
        'These are what step 3 needs. First_Image_To_Use and Last_Image_To_Use are optional: empty means all of the recording is used.',
        'The other Human Input Required columns can wait, and the Human Input Optional ones may stay empty: each header says which phase first needs it.',
        'Columns marked "same for every row of this setup" take one value for all rows (one CABBAGE project per imaging setup).',
        'Work on the manifest however you prefer, or tell the AI what you want and let it fill it in. Keep it tab-separated (.tsv).',
        '',
        '## Then',
        '',
        'Tell the AI which version is ready. The AI adds it under its own name to ' + ADDED_RELATIVE + '/ and imports it, with your approval.',
        'Step 3 then checks it, lists every missing or invalid value at once, and makes new contact sheets, as your manifest describes the datasets,',
        'for you to verify, in rounds; step 4 prepares the datasets once you say everything is right.',
        '',
        'Full report: ' + os.path.relpath( os.path.abspath( arguments.input_report ), project_root ),
        'Step 2\'s copy of the template: ' + os.path.join( PREPARATION_RELATIVE, os.path.basename( working_copy ) ) + ' (' + copy_note + ')',
        '',
    ]
    if arguments.output_message == '-':
        sys.stdout.write( '\n'.join( lines ) )
        return
    os.makedirs( os.path.dirname( arguments.output_message ) or '.', exist_ok = True )
    with open( arguments.output_message, 'w' ) as output_file:
        output_file.write( '\n'.join( lines ) )
    print( 'Wrote ' + arguments.output_message + '; working copy: ' + os.path.join( PREPARATION_RELATIVE, os.path.basename( working_copy ) ) + ' (' + copy_note + '); latest version: ' + latest_name )


if __name__ == '__main__':
    main()
