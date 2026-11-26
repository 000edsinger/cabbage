#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 19 | Purpose: import everything the human adds in human/input/added/ into human/input/imported/ under CABBAGE identifiers (relative symlinks, no copies), keeping the identifier map and a record of each import; with --check, only test quickly that imported/ is up to date; with --verify, import after reading every file again to confirm its checksum
# Human: Eric Edsinger
# History:
#   2026-11-19  Initial version.
#   2026-11-20  (Eric) Names carry no checksum (it is kept in the map, column Checksum); images of a set are named
#               _image_N (was _sequence_N); sets are listed in image_sets_sequential.tsv (was sequence_sets.tsv) and
#               hold only images; a set may allow further image endings (the table's column Additional_Image_Endings);
#               copies of that table are named by import time; the columns of the map and of the table are checked;
#               the import stops when a set's numbers are not padded for its image count, or when its names would come
#               out in another order with numbers compared as numbers.
#               Identifiers follow their contents: path, size, modification time and change time are tracked, and when
#               any of them differs the checksum decides (kept, moved or new); each import writes a record; --verify
#               reads every file again.
#               INPUT_human/outside_data/ became human/input/ (uploaded/ became added/, with the folders outside_data/
#               and cababa_inputs/phase_01/ to phase_10/); two identifier series, cababa_outside_data_NNNNNNNNNN and
#               cababa_input_NNNNNNNNNN; the import also makes the empty sandbox human/preparation/.
#               Renamed from RUN-import_outside_data.sh, and the map from outside_data_identifiers.tsv, since both now
#               cover cababa_inputs/ as well (Eric).
#   2026-11-22  Names with a tab or a line break stop the import; the lock file is per project (reviews of 2026-11-22).
#               (Eric) The folders of added/ and imported/ are locked (read-only): a successful import locks them, the
#               import unlocks imported/ only while it writes there, and --check notes any folder left unlocked. The
#               human's sandbox moved to human/research_notebook/input_preparation/. The AI runs the import with the
#               human's approval (Eric).
#               After the first review (ai_records/reviews/2026-11-20_restructures-*): imported/ is unlocked only just
#               before the first write (the checksums of new files are read first); SIGTERM, SIGHUP and SIGINT stop the
#               import cleanly and lock again, and while it writes, a signal waits until the writing is done; a failed
#               import locks again the folders of added/ it unlocked or created; the import also creates
#               outside_data_details/; a symlinked folder in added/ stops it; each record names the tool's own SHA-256
#               and whether the file had uncommitted changes. Tests: code/cababa_RUN_tools/tests/.
#               (Eric) CABABA renamed CABBAGE: identifiers cabbage_outside_data_ and cabbage_input_, the folder
#               added/cabbage_inputs/, this tool's folder code/cabbage_RUN_tools/.
#
# Usage, from anywhere:
#     bash code/cabbage_RUN_tools/RUN-import_human_input.sh              import: bring imported/ and the map up to date with added/
#     bash code/cabbage_RUN_tools/RUN-import_human_input.sh --dry-run    show what an import would do and change nothing (it reads only the files it must, to decide)
#     bash code/cabbage_RUN_tools/RUN-import_human_input.sh --check      the quick test only (seconds; reads no file contents); exit 1 with a message if an import is
#                                                       needed. Every CABBAGE step runs this before anything else (convention 42).
#     bash code/cabbage_RUN_tools/RUN-import_human_input.sh --verify     import, after reading every file again: it stops, changing nothing, if a file whose path, size
#                                                       and times are as recorded no longer matches its checksum (corruption). Run it when it matters:
#                                                       before signing off a phase, or after moving the data to another disk.
# An import is never automatic: it is run deliberately, by an AI with the human's approval (it asks first) or by the human
# (Eric, 2026-11-19; 2026-11-20: in CABBAGE the AI runs everything, and the human approves).
#
# Rules (Eric, 2026-11-18 to 2026-11-20; CONVENTIONS.md convention 42, which is to be updated once phases 1 and 2 work):
# - Layout (Eric, 2026-11-20): human/input/added/ holds only two folders, and every file in them gets an identifier:
#     added/outside_data/                 data from elsewhere (left out of the Drive backup)    cabbage_outside_data_NNNNNNNNNN
#     added/cabbage_inputs/phase_NN/       files the human makes for CABBAGE, such as manifests    cabbage_input_NNNNNNNNNN
#   Anything else in added/ (a loose file, another folder, a symlink to a file or folder) stops the import. Notes on the
#   outside data go in human/input/outside_data_details/, which the import does not read. imported/ is flat and always
#   mirrors added/.
#   The import creates the structure when it is missing (added/ with its folders, imported/, outside_data_details/,
#   a header-only image_sets_sequential.tsv), including the human's sandbox
#   human/research_notebook/input_preparation/ (the same folders as added/, all empty). The import never reads it;
#   phase 1 step 1 puts its working copy of the manifest template in input_preparation/cabbage_inputs/phase_01/ and
#   lists that folder (Eric, 2026-11-21).
# - Locked folders (Eric, 2026-11-20): every folder in added/, and imported/, is read-only (no write permission for
#   anyone), so nothing in them can be deleted, renamed or added by accident; the files themselves stay writable, and a
#   changed file is caught by the quick test. A successful import (also one with nothing to import) locks them all. The
#   import unlocks imported/ only just before its first write there (after reading all the checksums it needs) and
#   locks it again however it ends, except when it is killed outright (SIGKILL). SIGTERM, SIGHUP (for example a closed
#   screen session) and SIGINT stop it cleanly; a signal that arrives while it writes waits until the writing is done.
#   A failed import leaves the locks of added/ as they were: folders it unlocked or created there (to make missing
#   folders of the structure) are locked again. To change something in added/, its folder is unlocked
#   (chmod u+w <folder>; no sudo needed; an AI does this only with the human's approval), and then the import is run
#   again. --check notes folders left unlocked but does not fail.
# - Names: '-' separates major elements and '_' joins the parts of one element, so an identifier is one element. Names
#   carry no checksum; the SHA-256 checksum of each file is kept in the map.
#     single file:                      cabbage_outside_data_0000000001.<original ending>
#     image of a sequential image set:  cabbage_outside_data_0000000003_image_1.<original ending>   (the whole set is cabbage_outside_data_0000000003)
#   Each series has its own 10-digit counter, which starts at 1 and only goes up; identifiers are never reused. New items
#   are numbered in sorted order of their paths in added/, and a set takes one counter at its folder's path. Positions in
#   a set count from 1 in ascending order of the file names, compared character by character (so numbers in names need
#   leading zeros, as in 0001 to 0100), with as many digits as the set's image count needs.
# - Sequential image sets are the folders listed in human/input/image_sets_sequential.tsv (column Folder_Path, relative
#   to added/, so starting with outside_data/ or cabbage_inputs/), one folder per set holding only that set's images:
#   .jpg, .jpeg, .png, .tif or .tiff, plus any endings listed for that set in the column Additional_Image_Endings
#   (separated by commas, for example .heic,.dng), all in any letter case. The import stops if a set folder holds
#   anything else, so that the human cleans it up in added/ or lists the ending.
#   Numbering (Eric, 2026-11-20: catch this at import; the human renames the images in added/). In a set of more than
#   one image, the import stops unless:
#     - all names follow one pattern: the same count of numbers in every name (its ending left aside);
#     - a number that changes from image to image has the same number of digits in every name (leading zeros);
#     - the numbers that change have, together, at least as many digits as the set's image count (12 images: 2 digits,
#       01 to 12; 2521 images: 4). Together, so that a date and time in the names, field by field, counts as a whole;
#     - and, as a last safeguard, the names come out in the same order with the numbers in them compared as numbers
#       (by name, frame 10 comes before frame 2).
#   The table: the import creates it, with its header only, when it is missing; its columns (first line, separated by
#   tabs) must be Folder_Path and Additional_Image_Endings. The table is not in git (convention 27), so each import keeps
#   a copy of every version it uses in imported/, named image_sets_sequential-YYYYMMDD_HHMMSS.tsv (the UTC time of the
#   import that first used that version), and records the version's checksum in the map.
# - Identity (Eric, 2026-11-20): an identifier belongs to a file's contents (its checksum). The map records each file's
#   path, size, modification time and change time (ctime: set by the system whenever the contents or attributes change;
#   ordinary programs cannot set it back). The quick test compares these four with added/ without reading any file.
#   When any of them differs, the checksum decides:
#     - same path, same checksum: the same file; the identifier stays and the map's size and times are updated;
#     - the contents at a new path (moved or renamed) within the same series: the identifier moves with them, but only
#       when the match is unique: exactly one identifier lost its file with that checksum, and exactly one new or
#       changed file of that series has it;
#     - otherwise a new identifier; identifiers whose contents are gone are retired, with the date and the reason, and
#       their links are removed from imported/.
#   Copies (the same checksum at more than one path) each have their own identifier; when copies make a match
#   ambiguous, no identifier is carried over. Single files and images of sets are matched separately, and a file that
#   moves to the other series gets a new identifier of that series.
# - An image set is the same set when its images, in order, have the same checksums: a set whose folder was copied
#   again (new times), or renamed with the table updated, keeps its identifiers. Any other change to its images or their
#   order makes a new set, and the earlier identifiers are retired. A folder taken out of the table has its images
#   imported as single files, under new identifiers.
# - Each import that changes anything, and every --verify, writes imported/import_record-YYYYMMDD_HHMMSS.tsv (UTC of the
#   import): one line per identifier added, updated, moved, retired or (with --verify) verified, so earlier paths and
#   reasons stay on record.
# - The map's columns must be the ones this version of the tool writes; otherwise the import and the check stop
#   (convention 23), instead of reading the map wrongly.
# - A file or folder name with a tab or a line break stops the import and the check: the map is a tab-separated table,
#   and such a name would break its rows (reviews of 2026-11-22).
# - The lock file is per project (its name holds a checksum of the project's path), so imports and checks of different
#   projects, such as the tests' scratch projects, never block each other (reviews of 2026-11-22).

set -euo pipefail

project_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../.." && pwd )"
lock_file="/tmp/cabbage-human_input_import-$( printf '%s' "${project_folder}" | sha256sum | cut -c1-16 ).lock"
mode="import"
case "${1:-}" in
    "") mode="import" ;;
    --dry-run) mode="dry_run" ;;
    --check) mode="check" ;;
    --verify) mode="verify" ;;
    *) echo "Usage: bash $0 [--dry-run | --check | --verify]"; exit 1 ;;
esac

exec 9> "${lock_file}"
if ! flock -n 9; then
    echo "STOPPED: another import or check holds ${lock_file}."
    exit 1
fi

tool_path="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )/$( basename "${BASH_SOURCE[0]}" )"
python3 -u - "${project_folder}" "${mode}" "${tool_path}" <<'PYTHON'
import datetime
import functools
import hashlib
import os
import atexit
import re
import signal
import stat
import subprocess
import sys
import time

project_folder, mode, tool_path = sys.argv[ 1 ], sys.argv[ 2 ], sys.argv[ 3 ]
human_input_folder = os.path.join( project_folder, 'human', 'input' )
added_folder = os.path.join( human_input_folder, 'added' )
imported_folder = os.path.join( human_input_folder, 'imported' )
image_sets_path = os.path.join( human_input_folder, 'image_sets_sequential.tsv' )
preparation_folder = os.path.join( project_folder, 'human', 'research_notebook', 'input_preparation' )
SERIES = { 'outside_data': 'cabbage_outside_data', 'cabbage_inputs': 'cabbage_input' }   # folder in added/ -> identifier prefix (Eric, 2026-11-20)
PHASE_FOLDERS = [ 'phase_%02d' % number for number in range( 1, 11 ) ]
map_path = os.path.join( imported_folder, 'human_input_identifiers.tsv' )
now = datetime.datetime.now( datetime.timezone.utc )
now_text = now.strftime( '%Y-%m-%d %H:%M:%S UTC' )
now_stamp = now.strftime( '%Y%m%d_%H%M%S' )
record_name = 'import_record-' + now_stamp + '.tsv'

IMAGE_ENDINGS = ( '.jpg', '.jpeg', '.png', '.tif', '.tiff' )
IMAGE_SETS_COLUMNS = [
    ( 'Folder_Path', 'a folder holding one sequential image set, relative to human/input/added/, so starting with outside_data/ or cabbage_inputs/; one folder per line; the folder holds only images, ordered by name compared character by character, so numbers in names need leading zeros, as in 0001 to 0100' ),
    ( 'Additional_Image_Endings', 'optional: image endings this set may hold beyond ' + ', '.join( IMAGE_ENDINGS[ :-1 ] ) + ' and ' + IMAGE_ENDINGS[ -1 ] + ', separated by commas, for example .heic,.dng; any letter case' ),
]
IMAGE_SETS_COLUMN_NAMES = [ name for name, description in IMAGE_SETS_COLUMNS ]
IMAGE_SETS_HEADER = '\t'.join( name + ' (' + description + ')' for name, description in IMAGE_SETS_COLUMNS )

MAP_COLUMNS = [
    ( 'Identifier', 'CABBAGE identifier: cabbage_outside_data_NNNNNNNNNN (a file in added/outside_data/) or cabbage_input_NNNNNNNNNN (a file in added/cabbage_inputs/), with _image_N for an image of a sequential image set' ),
    ( 'Added_Path', 'path of the file in added/, relative to human/input/; updated when the file moves (earlier paths are in the import records)' ),
    ( 'Added_File_Name', 'file name in added/' ),
    ( 'Checksum', 'SHA-256 checksum of the file contents; the identifier belongs to these contents' ),
    ( 'Imported_Path', 'path of the imported link, relative to human/input/' ),
    ( 'Imported_File_Name', 'name of the imported link: the identifier and the ending of the added file' ),
    ( 'Size_In_Bytes', 'file size as last recorded, used by the quick test' ),
    ( 'Modification_Time_In_Seconds', 'file modification time as last recorded, seconds since 1970-01-01 UTC, used by the quick test' ),
    ( 'Change_Time_In_Seconds', 'file change time (ctime, set by the system whenever the contents or attributes change) as last recorded, seconds since 1970-01-01 UTC, used by the quick test' ),
    ( 'Imported_At', 'date and time the identifier was given, UTC' ),
    ( 'Status', 'Imported (current) or Retired (no longer in use; never reused)' ),
    ( 'Status_Changed_At', 'date and time of the last status change, UTC' ),
    ( 'Retired_Reason', 'why the identifier was retired; empty while Imported' ),
    ( 'Image_Set_Sequential', 'identifier of the whole sequential image set (for example cabbage_outside_data_NNNNNNNNNN) and its folder, for images of a set; empty for single files' ),
    ( 'Image_Sets_Sequential_Table_Checksum', 'SHA-256 of image_sets_sequential.tsv when the row was written or last updated; a copy of that version is kept in imported/ as image_sets_sequential-YYYYMMDD_HHMMSS.tsv, named by the UTC time of the import that first used it (with the git commit of the import tool)' ),
]
COLUMN_NAMES = [ name for name, description in MAP_COLUMNS ]

RECORD_COLUMNS = [
    ( 'Action', 'Run (this import: mode, import tool version, table copy), Added, Updated (same checksum; size or times updated), Moved (same checksum, new path), Retired, or Verified (read again by --verify and matched)' ),
    ( 'Identifier', 'CABBAGE identifier' ),
    ( 'Added_Path', 'path of the file in added/ after this import (for Retired: its last path), relative to human/input/' ),
    ( 'Earlier_Added_Path', 'for Moved: the path before this import; empty otherwise' ),
    ( 'Checksum', 'SHA-256 checksum of the file contents (for Run: of image_sets_sequential.tsv)' ),
    ( 'Detail', 'the reason, or what changed' ),
]


def stop( message_lines, prefix = 'CRITICAL ERROR: ' ):
    for message_line in message_lines:
        print( prefix + message_line, file = sys.stderr )
    sys.exit( 1 )


def sha256_of_file( path ):
    digest = hashlib.sha256()
    with open( path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( 4 * 1048576 ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def relative_to_input( path ):
    return os.path.relpath( path, human_input_folder )


def digits_text( count ):
    return str( count ) + ( ' digit' if count == 1 else ' digits' )


def padded_example( digits ):
    return '1'.zfill( digits ) + ', ' + '2'.zfill( digits ) + ' and so on'


def numbers_as_numbers( name ):
    # the name split into text and digit runs, the digit runs as numbers: frame 2 before frame 10
    # (odd positions of the split are the digit runs); the name itself breaks ties, so the order is always the same
    parts = re.split( '([0-9]+)', name )
    return ( [ int( part ) if position % 2 else part for position, part in enumerate( parts ) ], name )


def seconds_text( nanoseconds ):
    # exact: seconds since 1970-01-01 UTC with all nine decimals the file system gives
    return str( nanoseconds // 1000000000 ) + '.' + str( nanoseconds % 1000000000 ).zfill( 9 )


def gigabytes_text( size_in_bytes ):
    return '%.1f GB' % ( size_in_bytes / 1e9 )


def write_table( path, columns, table_rows ):
    temporary_path = path + '.writing'
    with open( temporary_path, 'w' ) as output_file:
        output_file.write( '\t'.join( name + ' (' + description + ')' for name, description in columns ) + '\n' )
        for table_row in table_rows:
            output_file.write( '\t'.join( table_row ) + '\n' )
    os.replace( temporary_path, path )


# --- read the map; its columns must be the ones this version writes ---
rows = []
if os.path.exists( map_path ):
    with open( map_path, 'r' ) as input_file:
        header_names = [ field.split( ' (' )[ 0 ] for field in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        if header_names != COLUMN_NAMES:
            stop( [ 'The map ' + relative_to_input( map_path ) + ' does not have the columns this version of the import tool writes.',
                    'Expected: ' + ', '.join( COLUMN_NAMES ),
                    'Found:    ' + ', '.join( header_names ) ] )
        for line_number, line in enumerate( input_file, start = 2 ):
            parts = line.rstrip( '\n' ).split( '\t' )
            if len( parts ) != len( COLUMN_NAMES ):
                stop( [ 'The map ' + relative_to_input( map_path ) + ', line ' + str( line_number ) + ': ' + str( len( parts ) ) +
                        ' fields instead of ' + str( len( COLUMN_NAMES ) ) + '.' ] )
            rows.append( dict( zip( COLUMN_NAMES, parts ) ) )
active_rows = [ row for row in rows if row[ 'Status' ] == 'Imported' ]

# --- the folder structure: the import creates what is missing (added/ with its two folders, imported/, a header-only
#     image_sets_sequential.tsv, and the empty sandbox human/research_notebook/input_preparation/ laid out like added/) ---
WRITE_PERMISSIONS = stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH
import_succeeded = False


def is_unlocked( folder ):
    return bool( os.lstat( folder ).st_mode & WRITE_PERMISSIONS )


def lock_folder( folder ):
    permissions = stat.S_IMODE( os.lstat( folder ).st_mode )
    if permissions & WRITE_PERMISSIONS:
        os.chmod( folder, permissions & ~WRITE_PERMISSIONS )


def unlock_folder( folder ):
    permissions = stat.S_IMODE( os.lstat( folder ).st_mode )
    if not permissions & stat.S_IWUSR:
        os.chmod( folder, permissions | stat.S_IWUSR )


unlocked_or_created_in_added = []   # folders of added/ this import unlocked or created (to make missing folders)


def lock_at_end():
    # imported/ is locked again however the import ends (except a forced kill, SIGKILL); after a successful import all of
    # added/ is locked; after a failed one, only the folders of added/ that this import unlocked or created are locked again
    if os.path.isdir( imported_folder ):
        lock_folder( imported_folder )
    if not import_succeeded:
        for folder in unlocked_or_created_in_added:
            if os.path.isdir( folder ):
                lock_folder( folder )
    if import_succeeded:
        added_folders = [ root for root, subfolders, file_names in os.walk( added_folder ) ]
        for folder in added_folders:
            lock_folder( folder )
        print( 'Locked ' + str( len( added_folders ) + 1 ) + ' folders (added/ and its folders, and imported/). To change something in added/, unlock its folder (chmod u+w <folder>), then import again.' )


if mode in ( 'import', 'verify' ):
    structure = [ os.path.join( added_folder, 'outside_data' ), imported_folder, os.path.join( human_input_folder, 'outside_data_details' ),
                  os.path.join( preparation_folder, 'outside_data' ) ]
    for phase_folder in PHASE_FOLDERS:
        structure += [ os.path.join( added_folder, 'cabbage_inputs', phase_folder ), os.path.join( preparation_folder, 'cabbage_inputs', phase_folder ) ]
    created = [ folder for folder in structure if not os.path.isdir( folder ) ]
    atexit.register( lock_at_end )
    for folder in created:
        parent = os.path.dirname( folder )
        while not os.path.isdir( parent ):
            parent = os.path.dirname( parent )
        in_added = ( parent + os.sep ).startswith( added_folder + os.sep )
        if in_added and not is_unlocked( parent ):
            unlocked_or_created_in_added.append( parent )
        unlock_folder( parent )
        os.makedirs( folder )
        if in_added:
            new_folder = folder
            while new_folder != parent:
                unlocked_or_created_in_added.append( new_folder )
                new_folder = os.path.dirname( new_folder )
    if created:
        print( 'Created ' + str( len( created ) ) + ( ' missing folder: ' if len( created ) == 1 else ' missing folders: ' ) + ', '.join( os.path.relpath( folder, project_folder ) + '/' for folder in created[ :4 ] ) + ( ', ...' if len( created ) > 4 else '' ) )
    if not os.path.exists( image_sets_path ):
        with open( image_sets_path, 'w' ) as output_file:
            output_file.write( IMAGE_SETS_HEADER + '\n' )
        print( 'Created image_sets_sequential.tsv (header only): list sequential image set folders there before importing them.' )
    if imported_folder in created:
        lock_folder( imported_folder )   # unlocked again only just before the first write


# --- signals: an import ended by SIGTERM, SIGHUP or SIGINT (for example when its screen session is closed) stops cleanly,
#     so its folders are locked again; while it writes imported/ and the map, a signal waits until the writing is done ---
writing = False
signal_while_writing = []


def on_signal( number, frame ):
    if writing:
        signal_while_writing.append( number )
        return
    print( 'STOPPED by signal ' + signal.Signals( number ).name + '; nothing in imported/ was changed.', file = sys.stderr )
    sys.exit( 128 + number )


if mode in ( 'import', 'verify' ):
    for signal_number in ( signal.SIGTERM, signal.SIGHUP, signal.SIGINT ):
        signal.signal( signal_number, on_signal )
if not os.path.isdir( added_folder ):
    stop( [ 'No added folder: ' + added_folder, 'Run the import once to create the folder structure: bash code/cabbage_RUN_tools/RUN-import_human_input.sh' ] )

# --- read the image-set table and check its folders: each holds only the images of one set ---
image_set_folders = []
allowed_endings_by_folder = {}
if os.path.exists( image_sets_path ):
    with open( image_sets_path, 'r' ) as input_file:
        header_names = [ field.split( ' (' )[ 0 ].strip() for field in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        if header_names != IMAGE_SETS_COLUMN_NAMES:
            stop( [ 'image_sets_sequential.tsv does not have the columns this version of the import tool reads (its first line, separated by tabs).',
                    'Expected: ' + ', '.join( IMAGE_SETS_COLUMN_NAMES ),
                    'Found:    ' + ', '.join( header_names ) ] )
        for line_number, line in enumerate( input_file, start = 2 ):
            parts = line.rstrip( '\n' ).split( '\t' )
            folder = parts[ 0 ].strip().strip( '/' )
            where = 'image_sets_sequential.tsv, line ' + str( line_number ) + ' (' + ( folder or 'no folder' ) + '): '
            if folder.startswith( '#' ):
                continue
            if not folder:
                if any( part.strip() for part in parts[ 1: ] ):
                    stop( [ where + 'image endings are given without a folder.' ] )
                continue
            if len( parts ) > len( IMAGE_SETS_COLUMN_NAMES ):
                stop( [ where + str( len( parts ) ) + ' fields; the table has ' + str( len( IMAGE_SETS_COLUMN_NAMES ) ) + ' columns (' +
                        ', '.join( IMAGE_SETS_COLUMN_NAMES ) + '), separated by tabs.' ] )
            if folder in allowed_endings_by_folder:
                stop( [ where + 'the folder is listed twice.' ] )
            additional_endings = []
            for ending in ( parts[ 1 ].split( ',' ) if len( parts ) > 1 else [] ):
                ending = ending.strip().lower()
                if ending == '':
                    continue
                if not ending.startswith( '.' ) or len( ending ) < 2 or any( character in ending for character in ' /\\' ):
                    stop( [ where + '"' + ending + '" is not a file ending. Write endings with their dot, separated by commas, for example .heic,.dng' ] )
                additional_endings.append( ending )
            image_set_folders.append( folder )
            allowed_endings_by_folder[ folder ] = IMAGE_ENDINGS + tuple( additional_endings )
    image_sets_table_checksum = sha256_of_file( image_sets_path )
else:
    image_sets_table_checksum = 'no image_sets_sequential.tsv'
for folder in image_set_folders:
    if folder.split( '/' )[ 0 ] not in SERIES or '/' not in folder:
        stop( [ 'image_sets_sequential.tsv lists a folder outside added/outside_data/ and added/cabbage_inputs/: ' + folder,
                'Set folders are written relative to added/, for example outside_data/<your folder>.' ] )
    full_folder = os.path.join( added_folder, folder )
    if not os.path.isdir( full_folder ):
        stop( [ 'image_sets_sequential.tsv lists a folder that is not in added/: ' + folder ] )
    names = sorted( os.listdir( full_folder ) )
    if any( os.path.isdir( os.path.join( full_folder, name ) ) for name in names ):
        stop( [ 'Image set folder ' + folder + ' contains subfolders; a set folder holds only the images of that set.' ] )
    allowed_endings = allowed_endings_by_folder[ folder ]
    not_images = [ name for name in names if not name.lower().endswith( allowed_endings ) ]
    if not_images:
        stop( [ 'Image set folder ' + folder + ' holds files with endings not allowed for it (allowed: ' + ', '.join( allowed_endings ) + ', in any letter case), ' +
                str( len( not_images ) ) + ' in all: ' + ', '.join( not_images[ :5 ] ) + ( ', ...' if len( not_images ) > 5 else '' ),
                'A set folder holds only the images of that set. If these files are images of the set, add their ending to the column',
                'Additional_Image_Endings on the folder\'s line in image_sets_sequential.tsv (for example .heic). Otherwise clean up the',
                'folder in added/ (or take the folder out of the table). Then import again.' ] )
    # numbering, for a set of more than one image: one pattern; each changing number with one width; enough digits together
    if len( names ) > 1:
        numbers_by_name = { name: re.findall( '[0-9]+', os.path.splitext( name )[ 0 ] ) for name in names }
        counts = sorted( { len( numbers ) for numbers in numbers_by_name.values() } )
        if len( counts ) > 1:
            examples = [ next( name for name in names if len( numbers_by_name[ name ] ) == count ) for count in counts[ :2 ] ]
            stop( [ 'Image set folder ' + folder + ': the names do not follow one pattern. Some hold ' + str( counts[ 0 ] ) + ( ' number' if counts[ 0 ] == 1 else ' numbers' ) +
                    ' and others ' + str( counts[ 1 ] ) + ', for example "' + examples[ 0 ] + '" and "' + examples[ 1 ] + '".',
                    'Clean up the folder in added/ so that all names follow one pattern, then import again.' ] )
        digits_needed = len( str( len( names ) ) )
        changing_digits = 0
        changing_numbers = 0
        for position in range( counts[ 0 ] ):
            values = [ numbers_by_name[ name ][ position ] for name in names ]
            if len( set( values ) ) == 1:
                continue
            widths = sorted( { len( value ) for value in values } )
            if len( widths ) > 1:
                shortest = next( name for name, value in zip( names, values ) if len( value ) == widths[ 0 ] )
                longest = next( name for name, value in zip( names, values ) if len( value ) == widths[ -1 ] )
                target = max( widths[ -1 ], digits_needed )
                stop( [ 'Image set folder ' + folder + ': a number that changes from image to image has ' + digits_text( widths[ 0 ] ) + ' in some names and ' +
                        digits_text( widths[ -1 ] ) + ' in others, for example "' + shortest + '" and "' + longest + '".',
                        'The images of a set are ordered by name, so that number needs the same number of digits in every name, with leading zeros.',
                        'Rename the images in added/ so that it has ' + digits_text( target ) + ' in every name (' + padded_example( target ) + '), then import again.' ] )
            changing_digits += widths[ 0 ]
            changing_numbers += 1
        if changing_digits < digits_needed:
            if changing_numbers == 0:
                problem = 'no number in the names changes from image to image, so the names do not number the images (for example "' + names[ 0 ] + '").'
            elif changing_numbers == 1:
                problem = ( 'the number that changes from image to image has ' + digits_text( changing_digits ) + ', but ' + str( len( names ) ) +
                            ' images need at least ' + str( digits_needed ) + ' (for example "' + names[ 0 ] + '").' )
            else:
                problem = ( 'the numbers that change from image to image have ' + digits_text( changing_digits ) + ' together, but ' + str( len( names ) ) +
                            ' images need at least ' + str( digits_needed ) + ' (for example "' + names[ 0 ] + '").' )
            stop( [ 'Image set folder ' + folder + ': ' + problem,
                    'The images of a set are ordered by name, so their numbers need at least as many digits as the image count has, with leading zeros.',
                    'Rename the images in added/ with a number of ' + digits_text( digits_needed ) + ' or more (' + padded_example( digits_needed ) + '), then import again.' ] )
    order_by_numbers = sorted( names, key = numbers_as_numbers )
    if order_by_numbers != names:
        first = next( position for position, ( by_name, by_number ) in enumerate( zip( names, order_by_numbers ) ) if by_name != by_number )
        moved = sum( 1 for by_name, by_number in zip( names, order_by_numbers ) if by_name != by_number )
        stop( [ 'Image set folder ' + folder + ': the images would come out in a different order with the numbers in their names compared as numbers',
                '(' + str( moved ) + ' of ' + str( len( names ) ) + ' images would change place). For example, "' + names[ first ] + '" comes before "' + order_by_numbers[ first ] + '" by name,',
                'but after it by number. The images of a set are ordered by name, so rename them in added/ so that their order by name',
                'is their order, then import again.' ] )
    if any( other != folder and ( other.startswith( folder + '/' ) or folder.startswith( other + '/' ) ) for other in image_set_folders ):
        stop( [ 'Image set folders may not be inside one another: ' + folder ] )

# --- added/ holds only its two folders (Eric, 2026-11-20) ---
other_entries = sorted( name for name in os.listdir( added_folder ) if name not in SERIES or not os.path.isdir( os.path.join( added_folder, name ) ) )
if other_entries:
    stop( [ 'added/ holds something other than its two folders, outside_data/ and cabbage_inputs/: ' + ', '.join( other_entries[ :5 ] ) + ( ', ...' if len( other_entries ) > 5 else '' ),
            'Move data from elsewhere into added/outside_data/ and files made for CABBAGE into added/cabbage_inputs/phase_NN/;',
            'notes on the outside data go in human/input/outside_data_details/. Then import again.' ] )

# --- scan added/: path, size, modification time and change time of every file (no file is read) ---
current_files = {}
added_folders = []
symlinks_found = []
prefix_length = len( human_input_folder ) + 1
for root, subfolders, file_names in os.walk( added_folder ):
    subfolders.sort()
    added_folders.append( root )
    for subfolder in subfolders:
        if os.path.islink( os.path.join( root, subfolder ) ):   # os.walk lists a symlinked folder but does not enter it
            symlinks_found.append( os.path.join( root, subfolder )[ prefix_length: ] + '/' )
    for file_name in sorted( file_names ):
        path = os.path.join( root, file_name )
        if os.path.islink( path ):
            symlinks_found.append( path[ prefix_length: ] )
            continue
        status = os.stat( path )
        current_files[ path[ prefix_length: ] ] = ( str( status.st_size ), seconds_text( status.st_mtime_ns ), seconds_text( status.st_ctime_ns ) )
if symlinks_found:
    stop( [ 'added/ holds symlinks (to files or folders); it must hold the files and folders themselves, for example: ' + ', '.join( symlinks_found[ :3 ] ) ] )
broken_names = sorted( path for path in list( current_files ) + [ root[ prefix_length: ] + '/' for root in added_folders ]
                       if any( character in path for character in '\t\n\r' ) )
if broken_names:
    stop( [ 'added/ holds names with a tab or a line break, which would break the map (a tab-separated table): ' +
            ', '.join( repr( name ) for name in broken_names[ :3 ] ), 'Rename them in added/, then import again.' ] )


@functools.lru_cache( maxsize = None )   # called for every file; the answer never changes within one run
def image_set_folder_of( added_path ):
    folder = os.path.dirname( added_path[ len( 'added/' ): ] )
    return folder if folder in allowed_endings_by_folder else None


def count_text( count, singular, plural ):
    return str( count ) + ' ' + ( singular if count == 1 else plural )


def recorded( row ):
    return ( row[ 'Size_In_Bytes' ], row[ 'Modification_Time_In_Seconds' ], row[ 'Change_Time_In_Seconds' ] )


def link_target( added_path ):
    return '../' + added_path   # imported/ and added/ sit side by side in human/input/


def series_of_path( added_path ):
    # 'added/outside_data/...' -> 'cabbage_outside_data'
    return SERIES[ added_path.split( '/' )[ 1 ] ]


def series_of_identifier( identifier ):
    return next( prefix for prefix in SERIES.values() if identifier.startswith( prefix + '_' ) )


# --- added/ now: the single files, and the images of each listed set in name order ---
current_singles = []
paths_by_set_folder = { folder: [] for folder in image_set_folders }
for path in sorted( current_files ):
    folder = image_set_folder_of( path )
    if folder is None:
        current_singles.append( path )
    else:
        paths_by_set_folder[ folder ].append( path )
for folder in image_set_folders:
    if not paths_by_set_folder[ folder ]:
        stop( [ 'Image set folder ' + folder + ' is empty.' ] )

# --- the map now: single files by path, and image sets with their images in position order ---
active_singles_by_path = {}
active_sets = {}
for row in active_rows:
    if row[ 'Image_Set_Sequential' ] == '':
        active_singles_by_path[ row[ 'Added_Path' ] ] = row
    else:
        set_identifier, folder_text = row[ 'Image_Set_Sequential' ].split( ' ', 1 )
        active_sets.setdefault( set_identifier, { 'identifier': set_identifier, 'folder': folder_text[ 1:-1 ], 'rows': [] } )[ 'rows' ].append( row )
active_set_by_folder = {}
for image_set in active_sets.values():
    image_set[ 'rows' ].sort( key = lambda row: row[ 'Identifier' ] )
    if image_set[ 'folder' ] in active_set_by_folder:
        stop( [ 'The map holds two current image sets for the folder ' + image_set[ 'folder' ] + '; the map is inconsistent. Nothing was changed.' ] )
    active_set_by_folder[ image_set[ 'folder' ] ] = image_set

# --- the quick test: path, size and times against the map ---
unchanged_singles = []      # rows
changed_singles = []        # ( row, path ): same path, but size or times differ
new_single_paths = []       # single files at a path with no current identifier
for path in current_singles:
    row = active_singles_by_path.get( path )
    if row is None:
        new_single_paths.append( path )
    elif current_files[ path ] == recorded( row ):
        unchanged_singles.append( row )
    else:
        changed_singles.append( ( row, path ) )
lost_singles = [ row for path, row in sorted( active_singles_by_path.items() ) if path not in current_files or image_set_folder_of( path ) is not None ]

unchanged_sets = []         # sets
changed_sets = []           # ( set, folder ): same folder, but its images, or their sizes or times, differ
new_set_folders = []        # listed folders with no current set
for folder in image_set_folders:
    image_set = active_set_by_folder.get( folder )
    paths = paths_by_set_folder[ folder ]
    if image_set is None:
        new_set_folders.append( folder )
    elif [ row[ 'Added_Path' ] for row in image_set[ 'rows' ] ] == paths and all( current_files[ path ] == recorded( row ) for row, path in zip( image_set[ 'rows' ], paths ) ):
        unchanged_sets.append( image_set )
    else:
        changed_sets.append( ( image_set, folder ) )
lost_sets = [ image_set for image_set in active_sets.values() if image_set[ 'folder' ] not in paths_by_set_folder ]
unchanged_rows = unchanged_singles + [ row for image_set in unchanged_sets for row in image_set[ 'rows' ] ]
quick_matching_rows = [ row for row in active_rows if current_files.get( row[ 'Added_Path' ] ) == recorded( row ) ]


def differing_images( image_set, folder ):
    rows_by_path = { row[ 'Added_Path' ]: row for row in image_set[ 'rows' ] }
    return [ path for path in paths_by_set_folder[ folder ] if path not in rows_by_path or current_files[ path ] != recorded( rows_by_path[ path ] ) ]


# --- links in imported/ must match the current identifiers ---
present_links = {}
if os.path.isdir( imported_folder ):
    for name in os.listdir( imported_folder ):
        if os.path.islink( os.path.join( imported_folder, name ) ):
            present_links[ name ] = os.readlink( os.path.join( imported_folder, name ) )
expected_links = { row[ 'Imported_File_Name' ]: row for row in active_rows }
missing_links = sorted( name for name in expected_links if name not in present_links )
stray_links = sorted( name for name in present_links if name not in expected_links )
misdirected_links = sorted( name for name, row in expected_links.items() if name in present_links and present_links[ name ] != link_target( row[ 'Added_Path' ] ) )

if mode == 'check':
    to_read = ( len( new_single_paths ) + len( changed_singles ) + sum( len( paths_by_set_folder[ folder ] ) for folder in new_set_folders ) +
                sum( len( differing_images( image_set, folder ) ) for image_set, folder in changed_sets ) )
    to_evaluate = len( active_rows ) - len( unchanged_rows )
    lines = []
    if to_read:
        lines.append( 'Files in added/ that are new, or differ from the map in path, size or times: ' + str( to_read ) + '. The import compares their checksums.' )
    if to_evaluate:
        lines.append( 'Imported identifiers that no longer match added/ as recorded: ' + str( to_evaluate ) + '. The import keeps, moves or retires each one by checksum.' )
    if missing_links or stray_links or misdirected_links:
        lines.append( 'imported/ does not match the map. Missing links: ' + str( len( missing_links ) ) + '; links not in the map: ' + str( len( stray_links ) ) +
                      '; links pointing elsewhere: ' + str( len( misdirected_links ) ) + '.' )
    if lines:
        stop( lines + [ 'Added files must be imported before the workflow can run: bash code/cabbage_RUN_tools/RUN-import_human_input.sh (add --dry-run to preview).' ], prefix = 'IMPORT NEEDED: ' )
    print( 'Human input check passed: imported/ matches added/ (' + count_text( len( active_rows ), 'file', 'files' ) + ').' )
    unlocked = [ folder for folder in added_folders + [ imported_folder ] if os.path.isdir( folder ) and is_unlocked( folder ) ]
    if unlocked:
        print( 'Note: ' + count_text( len( unlocked ), 'folder', 'folders' ) + ' in added/ or imported/ unlocked (writable), for example ' +
               ', '.join( relative_to_input( folder ) + '/' for folder in unlocked[ :3 ] ) + '. Import again to lock them: bash code/cabbage_RUN_tools/RUN-import_human_input.sh' )
    sys.exit( 0 )

if stray_links:
    stop( [ 'imported/ holds links that are not in the map (not made by the import): ' + ', '.join( stray_links[ :5 ] ), 'Unlock imported/ (chmod u+w human/input/imported), remove them, then import again.' ] )
if mode in ( 'import', 'verify' ):
    # the record and any table copy are named by the second of the import: if an earlier import used this second, wait for the next
    while any( os.path.exists( os.path.join( imported_folder, prefix + now_stamp + '.tsv' ) ) for prefix in ( 'import_record-', 'image_sets_sequential-' ) ):
        time.sleep( 0.2 )
        now = datetime.datetime.now( datetime.timezone.utc )
        now_text = now.strftime( '%Y-%m-%d %H:%M:%S UTC' )
        now_stamp = now.strftime( '%Y%m%d_%H%M%S' )
        record_name = 'import_record-' + now_stamp + '.tsv'

# --- checksums: read only the files that must be read to decide, or, with --verify, every file ---
checksums = {}


def read_checksums( paths, purpose ):
    paths = [ path for path in paths if path not in checksums ]
    if paths:
        print( 'Reading ' + count_text( len( paths ), 'file', 'files' ) + ' (' + gigabytes_text( sum( int( current_files[ path ][ 0 ] ) for path in paths ) ) + ') ' + purpose + ' ...' )
        for path in paths:
            checksums[ path ] = sha256_of_file( os.path.join( human_input_folder, path ) )


if mode == 'verify':
    read_checksums( sorted( current_files ), 'to verify every checksum' )
    corrupted = [ row for row in quick_matching_rows if checksums[ row[ 'Added_Path' ] ] != row[ 'Checksum' ] ]
    if corrupted:
        stop( [ 'Files that no longer match their checksums, although their path, size and times are as recorded: ' + str( len( corrupted ) ) + ' (possible corruption).',
                'For example: ' + ', '.join( row[ 'Added_Path' ] + ' (' + row[ 'Identifier' ] + ')' for row in corrupted[ :5 ] ),
                'Nothing was changed. Restore these files in added/ from your own copy of the data, then run --verify again.' ] )


def match_unique( released_items, unclaimed_items, key_of_released, key_of_unclaimed ):
    # pairs ( released item, unclaimed item ) whose key (checksum, or checksums in order) is unique on both sides,
    # and the keys that copies make ambiguous; unclaimed items whose key is None (not read) cannot match
    released_by_key, unclaimed_by_key = {}, {}
    for item in released_items:
        released_by_key.setdefault( key_of_released( item ), [] ).append( item )
    for item in unclaimed_items:
        key = key_of_unclaimed( item )
        if key is not None:
            unclaimed_by_key.setdefault( key, [] ).append( item )
    pairs, ambiguous = [], set()
    for key, released_with_key in released_by_key.items():
        unclaimed_with_key = unclaimed_by_key.get( key, [] )
        if len( released_with_key ) == 1 and len( unclaimed_with_key ) == 1:
            pairs.append( ( released_with_key[ 0 ], unclaimed_with_key[ 0 ] ) )
        elif unclaimed_with_key:
            ambiguous.add( key )
    return pairs, ambiguous


AMBIGUOUS_NOTE = '; its contents are at new paths, but copies make the match ambiguous, so they have new identifiers'
SET_AMBIGUOUS_NOTE = '; the same images, in order, are in more than one listed folder or belonged to more than one set (copies), so they have new identifiers'
row_actions = []        # ( action, row, new path, detail, new image set text or None ): identifiers kept, with their rows updated
plan_new_singles = []   # ( path, detail )
plan_new_sets = []      # ( folder, detail )
plan_retired = []       # ( row, reason )

# --- single files: when the quick test differs, the checksum decides ---
read_checksums( [ path for row, path in changed_singles ], 'to compare checksums of files with a new size or new times' )
released = []           # ( row, reason ): identifiers whose contents are no longer at their path
unclaimed = []          # single files without an identifier yet
for row, path in changed_singles:
    if checksums[ path ] == row[ 'Checksum' ]:
        row_actions.append( ( 'Updated', row, path, 'same checksum; size or times updated', None ) )
    else:
        released.append( ( row, 'contents changed (new checksum)' ) )
        unclaimed.append( path )
for row in lost_singles:
    released.append( ( row, 'its folder is now listed as an image set' if row[ 'Added_Path' ] in current_files else 'removed from added' ) )
changed_paths = set( unclaimed )
unclaimed += new_single_paths
released_sizes = { row[ 'Size_In_Bytes' ] for row, reason in released }
read_checksums( [ path for path in unclaimed if current_files[ path ][ 0 ] in released_sizes ], 'to compare checksums of files that may have been moved or renamed' )
pairs, ambiguous = match_unique( released, unclaimed, lambda item: ( series_of_identifier( item[ 0 ][ 'Identifier' ] ), item[ 0 ][ 'Checksum' ] ),
                                 lambda path: ( series_of_path( path ), checksums[ path ] ) if path in checksums else None )
paired_rows = set()
paired_paths = set()
for ( row, reason ), path in pairs:
    row_actions.append( ( 'Moved', row, path, 'same checksum at a new path', None ) )
    paired_rows.add( row[ 'Identifier' ] )
    paired_paths.add( path )
for row, reason in released:
    if row[ 'Identifier' ] not in paired_rows:
        plan_retired.append( ( row, reason + ( AMBIGUOUS_NOTE if ( series_of_identifier( row[ 'Identifier' ] ), row[ 'Checksum' ] ) in ambiguous else '' ) ) )
for path in unclaimed:
    if path not in paired_paths:
        detail = 'new contents at this path' if path in changed_paths else 'new file'
        if path in checksums and ( series_of_path( path ), checksums[ path ] ) in ambiguous:
            detail += '; its contents match identifiers that lost their files, but copies make the match ambiguous'
        plan_new_singles.append( ( path, detail ) )

# --- image sets: the same set when its images, in order, have the same checksums ---


def recorded_sizes( image_set ):
    return tuple( row[ 'Size_In_Bytes' ] for row in image_set[ 'rows' ] )


def current_sizes( folder ):
    return tuple( current_files[ path ][ 0 ] for path in paths_by_set_folder[ folder ] )


released_sets = []      # ( set, reason )
unclaimed_folders = []
for image_set, folder in changed_sets:
    pairs_in_order = list( zip( image_set[ 'rows' ], paths_by_set_folder[ folder ] ) )
    if current_sizes( folder ) == recorded_sizes( image_set ):
        # same count and sizes in order: read the images that differ from their rows, then compare checksums in order
        read_checksums( [ path for row, path in pairs_in_order if path != row[ 'Added_Path' ] or current_files[ path ] != recorded( row ) ],
                        'to compare checksums of image sets with new names or times' )
        if all( checksums.get( path, row[ 'Checksum' ] ) == row[ 'Checksum' ] for row, path in pairs_in_order ):
            for row, path in pairs_in_order:
                if path != row[ 'Added_Path' ]:
                    row_actions.append( ( 'Moved', row, path, 'renamed within its image set; same position and checksum', None ) )
                elif current_files[ path ] != recorded( row ):
                    row_actions.append( ( 'Updated', row, path, 'same checksum; size or times updated', None ) )
            continue
    released_sets.append( ( image_set, 'image set changed (images added, removed, changed or reordered)' ) )
    unclaimed_folders.append( folder )
for image_set in lost_sets:
    released_sets.append( ( image_set, 'folder no longer listed in image_sets_sequential.tsv' ) )
changed_folders = set( unclaimed_folders )
unclaimed_folders += new_set_folders
released_set_sizes = { recorded_sizes( image_set ) for image_set, reason in released_sets }
read_checksums( [ path for folder in unclaimed_folders if current_sizes( folder ) in released_set_sizes for path in paths_by_set_folder[ folder ] ],
                'to compare checksums of image sets that may have been moved or renamed' )


def folder_key( folder ):
    paths = paths_by_set_folder[ folder ]
    return ( SERIES[ folder.split( '/' )[ 0 ] ], tuple( checksums[ path ] for path in paths ) ) if all( path in checksums for path in paths ) else None


set_pairs, set_ambiguous = match_unique( released_sets, unclaimed_folders, lambda item: ( series_of_identifier( item[ 0 ][ 'identifier' ] ), tuple( row[ 'Checksum' ] for row in item[ 0 ][ 'rows' ] ) ), folder_key )
paired_sets = set()
paired_folders = set()
for ( image_set, reason ), folder in set_pairs:
    for row, path in zip( image_set[ 'rows' ], paths_by_set_folder[ folder ] ):
        row_actions.append( ( 'Moved', row, path, 'image set moved to ' + folder + '; same position and checksum', image_set[ 'identifier' ] + ' (' + folder + ')' ) )
    paired_sets.add( image_set[ 'identifier' ] )
    paired_folders.add( folder )
for image_set, reason in released_sets:
    if image_set[ 'identifier' ] not in paired_sets:
        note = SET_AMBIGUOUS_NOTE if ( series_of_identifier( image_set[ 'identifier' ] ), tuple( row[ 'Checksum' ] for row in image_set[ 'rows' ] ) ) in set_ambiguous else ''
        for row in image_set[ 'rows' ]:
            plan_retired.append( ( row, reason + note ) )
for folder in unclaimed_folders:
    if folder not in paired_folders:
        plan_new_sets.append( ( folder, 'image of a changed image set in ' + folder if folder in changed_folders else 'image of a new image set in ' + folder ) )

# --- the plan ---
updated_count = sum( 1 for action in row_actions if action[ 0 ] == 'Updated' )
moved_count = sum( 1 for action in row_actions if action[ 0 ] == 'Moved' )
new_set_images = sum( len( paths_by_set_folder[ folder ] ) for folder, detail in plan_new_sets )
print( 'Import plan:' )
print( '  unchanged:                 ' + count_text( len( active_rows ) - len( row_actions ) - len( plan_retired ), 'identifier', 'identifiers' ) )
print( '  kept, same checksum:       ' + str( updated_count ) + ' (sizes or times updated)' )
print( '  moved, same checksum:      ' + str( moved_count ) + ' (to a new path)' )
print( '  new single files:          ' + str( len( plan_new_singles ) ) )
print( '  new image sets:            ' + str( len( plan_new_sets ) ) + ' (' + count_text( new_set_images, 'image', 'images' ) + ')' + ( ': ' + ', '.join( folder for folder, detail in plan_new_sets ) if plan_new_sets else '' ) )
print( '  retired:                   ' + str( len( plan_retired ) ) )
for action, row, path, detail, new_set_text in [ action for action in row_actions if action[ 0 ] == 'Moved' ][ :20 ]:
    print( '    move    ' + row[ 'Identifier' ] + ': ' + row[ 'Added_Path' ] + '  ->  ' + path )
for row, reason in plan_retired[ :20 ]:
    print( '    retire  ' + row[ 'Identifier' ] + ' (' + row[ 'Added_Path' ] + '): ' + reason )
if mode == 'dry_run':
    print( 'Dry run: nothing changed.' )
    sys.exit( 0 )

# --- read the checksums of the new files now, before anything in imported/ is written (the longest part of an import) ---
new_items = [ ( path, 'single', detail ) for path, detail in plan_new_singles ] + [ ( 'added/' + folder, 'set', detail ) for folder, detail in plan_new_sets ]
new_items.sort( key = lambda item: item[ 0 ] )
read_checksums( [ path for item_path, kind, detail in new_items for path in ( [ item_path ] if kind == 'single' else paths_by_set_folder[ item_path[ len( 'added/' ): ] ] ) ],
                'to record the checksums of new files' )

# --- from here on the import writes imported/: unlock it only now, and let a signal wait until the writing is done ---
writing = True
unlock_folder( imported_folder )

# --- keep a copy of each version of the image-set table used (the table is not in git), named by import time ---
table_copy_name = ''
for name in sorted( os.listdir( imported_folder ) ):
    if name.startswith( 'image_sets_sequential-' ) and name.endswith( '.tsv' ) and not os.path.islink( os.path.join( imported_folder, name ) ):
        if sha256_of_file( os.path.join( imported_folder, name ) ) == image_sets_table_checksum:
            table_copy_name = name
            break
if not table_copy_name:
    table_copy_name = 'image_sets_sequential-' + now_stamp + '.tsv'
    table_copy_path = os.path.join( imported_folder, table_copy_name )
    if os.path.exists( table_copy_path ):
        stop( [ 'A different version of image_sets_sequential.tsv was already copied this second as imported/' + table_copy_name + '; run the import again.' ] )
    with open( image_sets_path, 'rb' ) as input_file, open( table_copy_path, 'wb' ) as output_file:
        output_file.write( input_file.read() )
    print( '  kept a copy of image_sets_sequential.tsv as imported/' + table_copy_name )
if mode == 'import' and not ( row_actions or plan_new_singles or plan_new_sets or plan_retired or missing_links or misdirected_links ):
    print( 'Nothing to import: imported/ already matches added/ (' + count_text( len( active_rows ), 'file', 'files' ) + ').' )
    import_succeeded = True
    sys.exit( 0 )

# --- carry out: retire, update kept identifiers, add new ones, repair links; then write the map and the record ---
git_commit = subprocess.run( [ 'git', '-C', project_folder, 'rev-parse', 'HEAD' ], capture_output = True, text = True ).stdout.strip() or 'unknown'
tool_status = subprocess.run( [ 'git', '-C', project_folder, 'status', '--porcelain', '--', tool_path ], capture_output = True, text = True )
tool_state = ( 'not in a git repository' if tool_status.returncode != 0 or git_commit == 'unknown' else
               'with uncommitted changes' if tool_status.stdout.strip() else 'as committed' )
tool_text = 'import tool at git commit ' + git_commit + ' (tool file SHA-256 ' + sha256_of_file( tool_path ) + ', ' + tool_state + ')'
table_record = image_sets_table_checksum + ' (copy: imported/' + table_copy_name + '; import tool at git commit ' + git_commit + ')'
record_rows = []


def remove_link( name ):
    link_path = os.path.join( imported_folder, name )
    if os.path.islink( link_path ):
        os.remove( link_path )


def make_link( row ):
    remove_link( row[ 'Imported_File_Name' ] )
    os.symlink( link_target( row[ 'Added_Path' ] ), os.path.join( imported_folder, row[ 'Imported_File_Name' ] ) )


for row, reason in plan_retired:
    remove_link( row[ 'Imported_File_Name' ] )
    row[ 'Status' ], row[ 'Status_Changed_At' ], row[ 'Retired_Reason' ] = 'Retired', now_text, reason
    record_rows.append( [ 'Retired', row[ 'Identifier' ], row[ 'Added_Path' ], '', row[ 'Checksum' ], reason ] )

for action, row, path, detail, new_set_text in row_actions:
    earlier_path = row[ 'Added_Path' ]
    remove_link( row[ 'Imported_File_Name' ] )
    imported_name = row[ 'Identifier' ] + os.path.splitext( path )[ 1 ]
    row.update( { 'Added_Path': path, 'Added_File_Name': os.path.basename( path ), 'Imported_Path': 'imported/' + imported_name,
                  'Imported_File_Name': imported_name, 'Image_Sets_Sequential_Table_Checksum': table_record } )
    row[ 'Size_In_Bytes' ], row[ 'Modification_Time_In_Seconds' ], row[ 'Change_Time_In_Seconds' ] = current_files[ path ]
    if new_set_text:
        row[ 'Image_Set_Sequential' ] = new_set_text
    make_link( row )
    record_rows.append( [ action, row[ 'Identifier' ], path, earlier_path if action == 'Moved' else '', row[ 'Checksum' ], detail ] )

counters = { prefix: max( [ int( row[ 'Identifier' ][ len( prefix ) + 1:len( prefix ) + 11 ] ) for row in rows if row[ 'Identifier' ].startswith( prefix + '_' ) ] or [ 0 ] )
             for prefix in SERIES.values() }


def add_row( identifier, path, image_set_text, detail ):
    imported_name = identifier + os.path.splitext( path )[ 1 ]
    row = dict( zip( COLUMN_NAMES, [ identifier, path, os.path.basename( path ), checksums[ path ], 'imported/' + imported_name, imported_name ] +
                     list( current_files[ path ] ) + [ now_text, 'Imported', now_text, '', image_set_text, table_record ] ) )
    rows.append( row )
    make_link( row )
    record_rows.append( [ 'Added', identifier, path, '', checksums[ path ], detail ] )


for item_path, kind, detail in new_items:
    prefix = series_of_path( item_path )
    counters[ prefix ] += 1
    base = prefix + '_%010d' % counters[ prefix ]
    if kind == 'single':
        add_row( base, item_path, '', detail )
    else:
        folder = item_path[ len( 'added/' ): ]
        set_paths = paths_by_set_folder[ folder ]
        digits = len( str( len( set_paths ) ) )
        for position, path in enumerate( set_paths, start = 1 ):
            add_row( base + '_image_' + str( position ).zfill( digits ), path, base + ' (' + folder + ')', detail )
        print( '  image set ' + base + ': ' + count_text( len( set_paths ), 'image', 'images' ) + ' from ' + folder )

repaired = 0
for row in rows:
    if row[ 'Status' ] == 'Imported':
        link_path = os.path.join( imported_folder, row[ 'Imported_File_Name' ] )
        if not os.path.islink( link_path ) or os.readlink( link_path ) != link_target( row[ 'Added_Path' ] ):
            make_link( row )
            repaired += 1
if repaired:
    print( '  repaired ' + count_text( repaired, 'link', 'links' ) + ' in imported/ (missing, or pointing elsewhere)' )

if mode == 'verify':
    acted = { row[ 'Identifier' ] for action, row, path, detail, new_set_text in row_actions } | { row[ 'Identifier' ] for row, reason in plan_retired }
    for row in active_rows:
        if row[ 'Identifier' ] not in acted:
            record_rows.append( [ 'Verified', row[ 'Identifier' ], row[ 'Added_Path' ], '', row[ 'Checksum' ], 'read again; matches its checksum' ] )

run_detail = ( ( 'import with --verify (every file read again)' if mode == 'verify' else 'import' ) + '; started ' + now_text + '; ' + tool_text +
               '; image set table copy imported/' + table_copy_name + ( '; links repaired: ' + str( repaired ) if repaired else '' ) )
write_table( map_path, MAP_COLUMNS, [ [ row[ name ] for name in COLUMN_NAMES ] for row in rows ] )
write_table( os.path.join( imported_folder, record_name ), RECORD_COLUMNS, [ [ 'Run', '', '', '', image_sets_table_checksum, run_detail ] ] + record_rows )
active_count = sum( 1 for row in rows if row[ 'Status' ] == 'Imported' )
added_count = sum( 1 for record_row in record_rows if record_row[ 0 ] == 'Added' )
verified_count = sum( 1 for record_row in record_rows if record_row[ 0 ] == 'Verified' )
print( 'Imported. New identifiers: ' + str( added_count ) + ' (single files: ' + str( len( plan_new_singles ) ) + ', image sets: ' + str( len( plan_new_sets ) ) +
       '); kept by checksum: ' + str( updated_count ) + ' with sizes or times updated, ' + str( moved_count ) + ' moved; retired: ' + str( len( plan_retired ) ) +
       ( '; verified: ' + str( verified_count ) if mode == 'verify' else '' ) + '; files now imported: ' + str( active_count ) + '.' )
print( 'Map: ' + relative_to_input( map_path ) + '   Record: imported/' + record_name )
import_succeeded = True
writing = False
if signal_while_writing:
    print( 'Signal ' + signal.Signals( signal_while_writing[ 0 ] ).name + ' arrived while writing; the import was finished first, then stopped.', file = sys.stderr )
    sys.exit( 128 + signal_while_writing[ 0 ] )
PYTHON
