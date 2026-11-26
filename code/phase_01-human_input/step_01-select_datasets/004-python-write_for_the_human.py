#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: tell the human exactly what to do after phase 1 step 1: where the list is, where to provide it, and which column to address; put a working copy of the list in the human's input_preparation folder
# Human: Eric Edsinger
# 2026-11-24: for step 1, select datasets (was step 1, make the manifest template; Eric).
# 2026-11-22: identity-named copies and further names, other tables listed, --refresh_only, the marked line for step 1's copy (reviews of 2026-11-21 and 2026-11-22, decided by Eric).

"""
CABBAGE phase 1, step 1, script 004: write what the human does next

For non-programmers: an AI cannot be trusted to tell the human everything they need at the end
of a step (Eric, 2026-11-21), so this script writes it, the same for every user and every AI.
RUN-workflow.sh prints it as the last thing of the run, and the AI relays it. It says:

1. what was found (counts);
2. the list to work on: a working copy of it, which this script puts in
   human/research_notebook/input_preparation/cabbage_inputs/phase_01/ as
   <list name>-updated_00.tsv (exactly what step 1 produced; never overwriting a file there);
3. that each revision is saved with the number raised by one (-updated_01, -updated_02, ...),
   so earlier versions stay beside it (Eric, 2026-11-21), and which version is the latest;
4. which column to address;
5. any earlier tables in the folder that this one does not include (from another import, or
   another run on the same import), so no earlier work is mistaken for this table or lost.

Another run on the same import makes a list of the same name. If its -updated_00 is already
there and differs (for example, the scripts were corrected, or -updated_00 itself was edited), the
earlier files are left as they are, and this run's copy is named with the run's identity:
<list name>-<data_NN-code_NN-settings_NN>-updated_00.tsv, with its own revisions. If that name
too is taken by a different table, the copy is named <list name>-<identity>-made_<YYYYMMDD_HHMMSS>
-updated_00.tsv. The message says so plainly and names the earlier files (Eric, 2026-11-22;
reviews of 2026-11-21 and 2026-11-22). Its line "Step 1's copy of the list:" always names the
copy this step made, for the run log.

With --refresh_only, nothing is copied: the message is written again with the table's current
latest version and next name. RUN-workflow.sh uses it when a finished run is run again, so a
human who has saved revisions since is never told to save over one (Eric, 2026-11-22).

If there are no rows (nothing imported but retired files), the message says so instead.
The version the human is happy with is the selection: the AI adds that file, under its own name,
and imports it.

It follows the protocol (protocols/, section "Phase 1", step 1).

Usage (normally called by the Snakefile):
    python3 004-python-write_for_the_human.py --input_project_root ../../../.. --input_rows output/2-output/2-rows_filtered_from_map_and_expanded.tsv \
        --input_list output/3-output/3-<list>.tsv --input_run_identity data_01-code_01-settings_01 \
        --output_message output/4-output/4-for_the_human.md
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
    ( 'Include', 'Yes on each dataset to analyze for behavior. The other rows may stay No or be deleted.' ),
]


def count_text( count, one, many ):
    return str( count ) + ' ' + ( one if count == 1 else many )


def series( folder, base ):
    """The versions of one working table in folder: [ ( number, name ) ], from base-updated_00.tsv up."""
    return sorted( ( int( match.group( 1 ) ), name ) for name in os.listdir( folder )
                   for match in [ re.match( re.escape( base ) + r'-updated_([0-9]{2,})\.tsv$', name ) ] if match )


def choose_working_copy( folder, selection_list, list_base, identity, refresh_only ):
    """Which name the step's copy of the list has, copying it there unless refresh_only.

    Tries <base>, then <base>-<identity>, then <base>-<identity>-made_<time>: the first whose -updated_00 is missing (copied
    there) or identical to the list (already there). Returns ( base, note, names of earlier tables passed over ).
    """
    passed_over = []
    candidates = [ list_base, list_base + '-' + identity ]
    if refresh_only:
        candidates += sorted( ( name[ : -len( '-updated_00.tsv' ) ] for name in
                                ( os.path.basename( path ) for path in glob.glob( os.path.join( glob.escape( folder ), list_base + '-' + identity + '-made_*-updated_00.tsv' ) ) ) ) )
    else:
        candidates.append( list_base + '-' + identity + '-made_' + datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y%m%d_%H%M%S' ) )
    for base in candidates:
        first = os.path.join( folder, base + '-updated_00.tsv' )
        if not os.path.exists( first ):
            if refresh_only:
                return base, 'not found: moved or deleted since the run', passed_over
            shutil.copyfile( selection_list, first )
            return base, 'copied there by this run', passed_over
        if filecmp.cmp( first, selection_list, shallow = False ):
            return base, 'already there, identical to this run\'s list', passed_over
        passed_over += [ name for _, name in series( folder, base ) ]
    return candidates[ -1 ], 'not found', passed_over


def main():
    parser = argparse.ArgumentParser( description = 'Write what the human does after phase 1 step 1' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_rows', required = True )
    parser.add_argument( '--input_list', required = True )
    parser.add_argument( '--input_run_identity', required = True, help = 'data_NN-code_NN-settings_NN of this run' )
    parser.add_argument( '--output_message', required = True, help = 'the message file, or - to print it' )
    parser.add_argument( '--refresh_only', action = 'store_true', help = 'copy nothing; write the message with the current versions' )
    arguments = parser.parse_args()
    project_root = os.path.abspath( arguments.input_project_root )

    with open( arguments.input_rows, 'r' ) as input_file:
        input_file.readline()
        kinds = collections.Counter( line.split( '\t' )[ 0 ] for line in input_file if line.split( '\t' )[ 1 ].startswith( 'cabbage_outside_data_' ) )

    # The working copy for the human: never overwrite a file already there
    preparation_folder = os.path.join( project_root, PREPARATION_RELATIVE )
    os.makedirs( preparation_folder, exist_ok = True )
    # <list name without the script number>-updated_00.tsv; revisions -updated_01, -updated_02, ... (Eric, 2026-11-21)
    list_base = re.sub( r'^[0-9]+-', '', os.path.basename( arguments.input_list ) )[ : -len( '.tsv' ) ]
    base, copy_note, earlier_same_import = choose_working_copy( preparation_folder, arguments.input_list, list_base,
                                                                arguments.input_run_identity, arguments.refresh_only )
    working_copy = os.path.join( preparation_folder, base + '-updated_00.tsv' )
    versions = series( preparation_folder, base ) or [ ( 0, base + '-updated_00.tsv' ) ]
    latest_number, latest_name = versions[ -1 ]
    next_name = base + '-updated_%02d.tsv' % ( latest_number + 1 )
    # Every other working table in the folder: from other imports, or other runs on this import
    this_series = { name for _, name in versions }
    other_tables = sorted( name for name in os.listdir( preparation_folder )
                           if re.match( r'.+-updated_[0-9]{2,}\.tsv$', name ) and name not in this_series and name not in earlier_same_import )

    lines = [
        '# Phase 1 step 1 is done: what you do next',
        '',
        '## What was found',
        '',
        '- Imported: ' + count_text( sum( kinds.values() ), 'row', 'rows' ) + ', one per file or image set: ' +
        ', '.join( count_text( kinds[ kind ], one, many ) for kind, one, many in
                   ( ( 'Image_Set', 'image set', 'image sets' ), ( 'Video', 'video', 'videos' ), ( 'Image', 'single image', 'single images' ),
                     ( 'Table', 'table', 'tables' ), ( 'Document', 'document', 'documents' ), ( 'Other', 'other file', 'other files' ) ) ) + '.',
    ]
    lines += [ '', '## What you do (protocol, section "Phase 1", step 1)', '' ]
    if not kinds:
        lines += [ 'Nothing to update: the import holds no files in use (only retired ones). Add the data to human/input/added/, and the AI imports it and runs step 1 again.', '' ]
    if earlier_same_import:
        lines += [
            '**Note: the folder already held a different table of the same import (from an earlier run, or edited in place), so this run\'s table has a new name.**',
            'The earlier files are left as they are, and are not this table: ' + ', '.join( earlier_same_import ) + '.',
            'Carry over anything you want from them (the AI can do it), or ask the AI what differs.',
            '',
        ]
    if other_tables:
        lines += [
            'Also in the folder, from other imports or runs, and not this table: ' + ', '.join( other_tables ) + '.',
            'Edits made in them are not in this table; carry over anything you want (the AI can do it).',
            '',
        ]
    lines += [
        '1. Download the list. Its latest version is:',
        '   ' + os.path.join( PREPARATION_RELATIVE, latest_name ) + ( '  (step 1\'s copy)' if latest_number == 0 else '  (your latest revision)' ),
        '2. Upload your version to the same folder, with the number raised by one:',
        '   ' + os.path.join( PREPARATION_RELATIVE, next_name ),
        '   and raise it by one again with each later version. Earlier versions stay beside it.',
        '3. In your version, address this column:',
    ]
    lines += [ '   - ' + name + ': ' + meaning for name, meaning in COLUMNS_NOW ]
    lines += [
        '',
        'Select the datasets of one imaging setup: one CABBAGE project per imaging setup. Image sets and videos are usually what you want. They come first:',
        'the list is grouped into image sets, videos, single images, tables, documents and other files. An image set is given by its folder.',
        'You describe the selected datasets in step 2, in a manifest of their own. Please leave the paths as they are.',
        'Work on the list however you prefer, or tell the AI what you want and let it fill it in. Keep it tab-separated (.tsv).',
        '',
        '## Then',
        '',
        'Tell the AI which version is ready. The AI adds it under its own name to ' + ADDED_RELATIVE + '/ and imports it, with your approval.',
        'Step 2 then makes a contact sheet of each selected dataset, and the manifest template for you to describe them in.',
        '',
        'Step 1\'s copy of the list: ' + os.path.join( PREPARATION_RELATIVE, os.path.basename( working_copy ) ) + ' (' + copy_note + ')',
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
