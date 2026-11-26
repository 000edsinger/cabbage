#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: check a version of the phase 1 manifest (a draft, or the imported one) and list every problem at once, in the human's terms
# Human: Eric Edsinger
# 2026-11-25: data_split and individuals_set (Eric).
# 2026-11-26: darkest_usable_brightness (Eric).
# 2026-11-24: the status_ terms, for a cell that holds no value but says why (Eric).
# 2026-11-24: says when a manifest is of an older series (Eric).
# 2026-11-24: Data_Quality, the human's own assessment of each dataset (Eric).
# 2026-11-24: in step 3, verify datasets; compared with the selection too (Eric).

"""
CABBAGE phase 1, step 3, script 001: check the manifest

For non-programmers: this reads one version of the manifest (the table from step 2, with your values) and checks every row
with Include Yes. It lists every problem at once: the row by its name (Added_File_Name), the column, the value, and what is
allowed. It changes nothing. It is run in two ways:

- on its own, on a draft, before the AI adds and imports it (AI_BEHAVIOR.md, "Rounds of human input");
- as the first script of a step 3 run, on the imported manifest.

Three kinds of finding:

- Problems: must be corrected. The check fails.
- Worth a look: not wrong in itself, for example images turned differently within a set.
- Still empty: columns that only a later phase needs. They can wait; the check does not fail for them.

What it checks:

- The table: tab-separated UTF-8 text, all the columns of step 2's template (in any order), the same number of cells in
  every row. The line endings and quotes a spreadsheet program may write are accepted.
- Against the map of the imported human input: each row's identifier is there and current, its contents checksum is
  unchanged, and its files are still in place. Names and paths that differ from the map are worth a look (a spreadsheet can
  change a name such as 05/23 into a date).
- Against the selection the manifest was made from (its identifier is in the manifest's name, which must be kept): every row
  is one of the selected datasets. A selected dataset that is left out is worth a look.
- Whether it is the newest series: if a newer selection has been imported since, or step 2 has written a newer template of the
  same selection, that is worth a look (and said when columns are missing): you may be working on an older manifest.
- The status_ terms (Eric, 2026-11-24): in any column for you that phase 1 doesn't need, a cell may say why it has no value, with
  status_not_applicable, status_to_be_determined, status_not_determinable, status_missing or status_unknown.
- No dataset twice: no identifier twice, and no two datasets with the same contents.
- Values: each column's allowed values, as its header gives them; the usable range within the recording; an interval with
  its status and evidence; the three size columns together; columns that are the same for every row of the setup really are the same.

It does not look at the images or videos themselves; the contact sheets (later scripts) are for that.

Usage, on a draft:
    python3 001-python-check_manifest.py --input_project_root <project> --input_manifest <...-updated_NN.tsv>
In a run (called by the Snakefile), with --output_manifest (the rows with Include Yes, cleaned) and --output_findings.
Ends with exit code 0 if there is no problem, 1 otherwise. With problems, --output_manifest is not written.
"""

import argparse
import collections
import hashlib
import os
import re
import sys

MAP_RELATIVE_PATH = os.path.join( 'human', 'input', 'imported', 'human_input_identifiers.tsv' )
EXPECTED_MAP_COLUMNS = [
    'Identifier', 'Added_Path', 'Added_File_Name', 'Checksum', 'Imported_Path', 'Imported_File_Name', 'Size_In_Bytes',
    'Modification_Time_In_Seconds', 'Change_Time_In_Seconds', 'Imported_At', 'Status', 'Status_Changed_At', 'Retired_Reason',
    'Image_Set_Sequential', 'Image_Sets_Sequential_Table_Checksum',
]
PREPARATION_RELATIVE_PATH = os.path.join( 'human', 'research_notebook', 'input_preparation', 'cabbage_inputs', 'phase_01' )
PREFIXES = ( 'Human Input Required: ', 'Human Input Optional: ' )
DATASET_KINDS = ( 'Image_Set', 'Video', 'Image' )

# The columns for the human. The same names and rules as step 2's template (its script 006): the two change together, and
# the tests compare them. Each: needed by (empty for optional), same for every row of the setup or not, allowed values.
HOW_KNOWN = [ 'By_Design', 'Checked', 'Assumed' ]
HUMAN_COLUMNS = {
    'Include': ( 'phase 1 step 3', False, [ 'Yes', 'No' ] ),
    'Rotation_In_Degrees_Clockwise': ( 'phase 1 step 3', False, [ '0', '90', '180', '270' ] ),
    'Mirror': ( '', False, [ 'None', 'Horizontal' ] ),
    'First_Image_To_Use': ( '', False, 'whole number from 1' ),
    'Last_Image_To_Use': ( '', False, 'whole number from 1' ),
    'Interval_Between_Images_In_Seconds': ( 'phase 4', False, 'number above 0' ),
    'Interval_Status': ( 'phase 4', False, [ 'Confirmed', 'Nominal', 'status_unknown' ] ),
    'Interval_Evidence': ( 'phase 4', False, None ),
    'Conditions': ( '', False, None ),
    'Data_Quality': ( '', False, [ 'High', 'Medium_High', 'Medium', 'Medium_Low', 'Low' ] ),
    'data_split': ( '', False, [ 'train', 'validation', 'test', 'none' ] ),
    'individuals_set': ( '', False, 'name of a set of individuals' ),
    'Number_Of_Individuals': ( '', False, 'whole number from 0' ),
    'Camera_Number': ( 'phase 2', False, 'whole number from 1' ),
    'Scene_Name': ( '', False, None ),
    'Recorded_By': ( '', False, None ),
    'Note': ( '', False, None ),
    'What_Counts_As_An_Individual': ( 'phase 2', True, None ),
    'Individual_Taxon': ( '', True, None ),
    'Individual_Smallest_Size': ( '', True, 'number above 0' ),
    'Individual_Largest_Size': ( '', True, 'number above 0' ),
    'Individual_Size_Unit': ( '', True, [ 'millimeters', 'centimeters', 'meters' ] ),
    'Individual_Identification_Method': ( 'phase 4', True, None ),
    'Individual_Identification': ( 'phase 4', True, [ 'Always_Identifiable', 'May_Be_Unidentified' ] ),
    'Individual_Identification_How_Known': ( '', True, HOW_KNOWN ),
    'Scene_Presence_Absence': ( 'phase 5', True, [ 'Always_Present', 'Come_And_Go' ] ),
    'Scene_Presence_Absence_How_Known': ( '', True, HOW_KNOWN ),
    'Visibility': ( 'phase 8', True, [ 'Always_Visible', 'May_Be_Hidden' ] ),
    'Visibility_How_Known': ( '', True, HOW_KNOWN ),
    'Camera_Perspective': ( 'phase 8', True, [ 'From_Top', 'From_Bottom', 'From_Side', 'From_Oblique' ] ),
    'Camera_Axis_Angle_From_Vertical': ( '', True, 'angle from 0 to 180' ),
    'Reference_Viewpoint': ( '', True, None ),
    'darkest_usable_brightness': ( '', True, 'brightness from 0 to 255' ),
}
# A cell that holds no value but says why (Eric, 2026-11-24). Not for the columns phase 1 itself needs or uses.
STATUS_TERMS = [ 'status_not_applicable', 'status_to_be_determined', 'status_not_determinable', 'status_missing', 'status_unknown' ]
NO_STATUS = ( 'Include', 'Rotation_In_Degrees_Clockwise', 'Mirror', 'First_Image_To_Use', 'Last_Image_To_Use' )
# The other columns this script reads; the rest of the template's columns are passed on as they are
OTHER_COLUMNS = [ 'Added_File_Name', 'Added_Path', 'Kind', 'Identifier', 'Checksum', 'Imported_Path', 'Number_Of_Images_In_Set',
                  'Number_Of_Video_Frames', 'Image_Set_Consistency', 'Read_Problem' ]
ALLOWED_TEXT = {
    'whole number from 0': 'a whole number, 0 or more',
    'whole number from 1': 'a whole number, 1 or more',
    'number above 0': 'a number above 0, without a unit',
    'angle from 0 to 180': 'degrees, 0 to 180',
    'brightness from 0 to 255': 'an average gray value, a number from 0 (black) to 255 (white)',
    'name of a set of individuals': 'individuals_set_ and a name of your choice, in lowercase letters, numbers and underscores, for example individuals_set_smith_1',
}
NUMBER = r'[0-9]+(?:\.[0-9]+)?'
MAXIMUM_NAMES = 30   # names shown per finding on screen; --output_findings holds every one


def stop( message_lines ):
    for message_line in message_lines:
        print( 'CRITICAL ERROR: ' + message_line, file = sys.stderr )
    sys.exit( 1 )


def column_name( header ):
    for prefix in PREFIXES:
        if header.startswith( prefix ):
            header = header[ len( prefix ) : ]
    return header.split( ' (' )[ 0 ].strip()


def clean_cell( cell ):
    """A cell without the quotes a spreadsheet program may add, and without spaces around it."""
    cell = cell.strip()
    if len( cell ) >= 2 and cell[ 0 ] == '"' and cell[ -1 ] == '"':
        cell = cell[ 1 : -1 ].replace( '""', '"' ).strip()
    return cell


def read_manifest( path ):
    """Return ( headers, [ ( line number, cells ) ] ). Windows, Unix and old Mac line endings are accepted; blank rows are left out."""
    with open( path, 'rb' ) as input_file:
        content = input_file.read()
    try:
        text = content.decode( 'utf-8-sig' )
    except UnicodeDecodeError:
        stop( [ 'The manifest is not UTF-8 text: ' + path, 'Save it as tab-separated text (.tsv), not as a spreadsheet file.' ] )
    rows = [ ( number, line.split( '\t' ) ) for number, line in enumerate( re.split( '\r\n|\n|\r', text ), start = 1 ) ]
    rows = [ ( number, [ clean_cell( cell ) for cell in cells ] ) for number, cells in rows if any( cell.strip() for cell in cells ) ]
    if not rows:
        stop( [ 'The manifest is empty: ' + path ] )
    if len( rows[ 0 ][ 1 ] ) < 2:
        stop( [ 'The manifest is not tab-separated: its first line holds no tabs: ' + path ] )
    return [ header for header in rows[ 0 ][ 1 ] ], rows[ 1 : ]


def read_map( project_root ):
    """Return ( single files: { identifier: row }, image sets: { identifier: ( image rows in order ) } ), imported and retired."""
    path = os.path.join( project_root, MAP_RELATIVE_PATH )
    if not os.path.exists( path ):
        stop( [ 'The map of the imported human input is missing: ' + path, 'Import the human input first.' ] )
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        if names != EXPECTED_MAP_COLUMNS:
            stop( [ 'The map has different columns from the ones this step was written for: ' + path ] )
        rows = [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]
    files, sets = {}, collections.defaultdict( list )
    for row in rows:
        if row[ 'Image_Set_Sequential' ]:
            sets[ row[ 'Image_Set_Sequential' ].split( ' ' )[ 0 ] ].append( row )
        else:
            files[ row[ 'Identifier' ] ] = row
    for image_rows in sets.values():
        image_rows.sort( key = lambda row: int( row[ 'Identifier' ].rsplit( '_image_', 1 )[ 1 ] ) )
    return files, sets


def selected_datasets( label, files, sets, project_root, findings ):
    """The identifiers of the selection the manifest was made from ( { identifier: the name the human knows } ), or None if it cannot be found."""
    match = re.search( r'-human_manifest_template-selection_(cabbage_input_[0-9]+)-', label )
    if not match:
        findings.add( 'Problem', 'File name', label, 'does not say which selection it was made from; keep the name step 2 gave it (...-human_manifest_template-selection_<identifier>-updated_NN.tsv)', 'the whole manifest', 0 )
        return None
    row = files.get( match.group( 1 ) )
    if row is None or row[ 'Status' ] != 'Imported' or '-human_dataset_selection-' not in row[ 'Added_File_Name' ]:
        findings.add( 'Problem', 'File name', label, 'the selection it names, ' + match.group( 1 ) + ', is not an imported selection in use', 'the whole manifest', 0 )
        return None
    path = os.path.join( project_root, 'human', 'input', row[ 'Imported_Path' ] )
    headers, raw_rows = read_manifest( path )
    names = [ column_name( header ) for header in headers ]
    positions = { name: names.index( name ) for name in ( 'Added_Path', 'Include' ) if name in names }
    if len( positions ) < 2:
        stop( [ 'The selection ' + match.group( 1 ) + ' lacks the columns of step 1\'s list: ' + path ] )
    paths = [ cells[ positions[ 'Added_Path' ] ] for _, cells in raw_rows if len( cells ) > max( positions.values() ) and cells[ positions[ 'Include' ] ] == 'Yes' ]
    paths___identifiers = { row[ 'Added_Path' ]: identifier for identifier, row in files.items() if row[ 'Status' ] == 'Imported' }
    paths___identifiers.update( { os.path.dirname( image_rows[ 0 ][ 'Added_Path' ] ): identifier for identifier, image_rows in sets.items() if image_rows[ 0 ][ 'Status' ] == 'Imported' } )
    # A path no longer in the map (a file moved since) is left out here: its row is then reported as not in the selection
    identifiers___names = { paths___identifiers[ path ]: os.path.basename( path ) for path in paths if path in paths___identifiers }
    for identifier in identifiers___names:
        if identifier in sets:   # a set is known by its folder and the folder above it
            folder = os.path.dirname( sets[ identifier ][ 0 ][ 'Added_Path' ] )
            identifiers___names[ identifier ] = os.path.join( os.path.basename( os.path.dirname( folder ) ), os.path.basename( folder ) )
    return identifiers___names


def newer_series( label, files, project_root ):
    """Why this manifest may not be the one the human means: [ text ]."""
    match = re.match( r'(.+-human_manifest_template-selection_(cabbage_input_([0-9]+))-?.*)-updated_[0-9]{2,}\.tsv$', label )
    if not match:
        return []
    folder, texts = os.path.join( project_root, PREPARATION_RELATIVE_PATH ), []
    names = sorted( os.listdir( folder ) ) if os.path.isdir( folder ) else []
    latest = {}   # the latest version of every other series in the folder
    for name in names:
        other = re.match( r'(.+-human_manifest_template-selection_(cabbage_input_[0-9]+)-?.*)-updated_[0-9]{2,}\.tsv$', name )
        if other and other.group( 1 ) != match.group( 1 ):
            latest[ other.group( 1 ) ] = ( other.group( 2 ), name )
    for identifier, row in sorted( files.items() ):
        number = re.fullmatch( 'cabbage_input_([0-9]+)', identifier )
        if number and int( number.group( 1 ) ) > int( match.group( 3 ) ) and row[ 'Status' ] == 'Imported' and '-human_dataset_selection-' in row[ 'Added_File_Name' ]:
            manifests = [ name for selection, name in latest.values() if selection == identifier ]
            texts.append( 'made from the selection ' + match.group( 2 ) + ', and a newer one, ' + identifier + ', has been imported since' +
                          ( ' (its manifest: ' + ', '.join( manifests ) + ')' if manifests else '' ) )
    own_first = os.path.join( folder, match.group( 1 ) + '-updated_00.tsv' )
    for base, ( selection, name ) in sorted( latest.items() ):
        other_first = os.path.join( folder, base + '-updated_00.tsv' )
        if selection == match.group( 2 ) and os.path.exists( own_first ) and os.path.exists( other_first ) and os.path.getmtime( other_first ) > os.path.getmtime( own_first ):
            texts.append( 'step 2 has written a newer template of the same selection since (' + name + ')' )
    return [ text + '. If you meant the newer manifest, your values can be carried over (RUN-fill_in_manifest.sh)' for text in texts ]


def allowed_text( allowed ):
    return ', '.join( allowed[ : -1 ] ) + ' or ' + allowed[ -1 ] if isinstance( allowed, list ) else ALLOWED_TEXT[ allowed ]


def value_is_allowed( value, allowed ):
    if allowed is None:
        return True
    if isinstance( allowed, list ):
        return value in allowed
    if allowed == 'name of a set of individuals':
        return re.fullmatch( 'individuals_set_[a-z0-9]+(_[a-z0-9]+)*', value ) is not None
    if allowed.startswith( 'whole number' ):
        return re.fullmatch( '[0-9]+', value ) is not None and int( value ) >= int( allowed[ -1 ] )
    if allowed == 'number above 0':
        return re.fullmatch( NUMBER, value ) is not None and float( value ) > 0
    if allowed == 'brightness from 0 to 255':
        return re.fullmatch( NUMBER, value ) is not None and float( value ) <= 255
    return re.fullmatch( NUMBER, value ) is not None and float( value ) <= 180   # angle from 0 to 180


def closest( value, allowed ):
    """The allowed value that differs only in capitals, spaces or underscores, if there is one."""
    plain = lambda text: re.sub( '[ _-]', '', text ).lower()
    if isinstance( allowed, list ) and any( plain( candidate ) == plain( value ) for candidate in allowed ):
        return next( candidate for candidate in allowed if plain( candidate ) == plain( value ) )
    return next( ( term for term in STATUS_TERMS if plain( value ) in ( plain( term ), plain( term[ len( 'status_' ) : ] ) ) ), '' )


class Findings:
    """Findings in the order found: ( kind, column, value, what is wrong, row name, line number )."""

    def __init__( self ):
        self.rows = []

    def add( self, kind, column, value, message, name, line_number ):
        self.rows.append( ( kind, column, value, message, name, line_number ) )

    def count( self, kind ):
        return sum( 1 for row in self.rows if row[ 0 ] == kind )

    def grouped( self, kind ):
        groups = collections.OrderedDict()
        for row in self.rows:
            if row[ 0 ] == kind:
                groups.setdefault( row[ 1 : 4 ], [] ).append( ( row[ 4 ], row[ 5 ] ) )
        return groups


def check_against_map( row, files, sets, project_root, findings, name, line_number ):
    """Check one row against the map. Return the number of its images or frames, or None if not known."""
    identifier = row[ 'Identifier' ]
    problem = lambda column, message: findings.add( 'Problem', column, row[ column ], message, name, line_number )
    look = lambda column, message: findings.add( 'Worth a look', column, row[ column ], message, name, line_number )
    if identifier in sets:
        image_rows = sets[ identifier ]
        current = [ image for image in image_rows if image[ 'Status' ] == 'Imported' ]
        if len( current ) != len( image_rows ):
            problem( 'Identifier', str( len( image_rows ) - len( current ) ) + ' of its ' + str( len( image_rows ) ) + ' images are retired (no longer in use)' )
            return None
        checksum = hashlib.sha256( '\n'.join( image[ 'Checksum' ] for image in image_rows ).encode() ).hexdigest()
        folder = os.path.dirname( image_rows[ 0 ][ 'Added_Path' ] )
        expected = { 'Added_Path': folder, 'Added_File_Name': os.path.join( os.path.basename( os.path.dirname( folder ) ), os.path.basename( folder ) ) }
        links = [ image[ 'Imported_Path' ] for image in image_rows ]
        number, kind_ok = len( image_rows ), row[ 'Kind' ] == 'Image_Set'
        if row[ 'Number_Of_Images_In_Set' ] != str( number ):
            problem( 'Number_Of_Images_In_Set', 'the map has ' + str( number ) + ' images; this column is not for editing' )
    elif identifier in files:
        map_row = files[ identifier ]
        if map_row[ 'Status' ] != 'Imported':
            problem( 'Identifier', 'retired (no longer in use): ' + map_row[ 'Retired_Reason' ] )
            return None
        checksum = map_row[ 'Checksum' ]
        expected = { 'Added_Path': map_row[ 'Added_Path' ], 'Added_File_Name': map_row[ 'Added_File_Name' ] }
        links = [ map_row[ 'Imported_Path' ] ]
        kind_ok = row[ 'Kind' ] != 'Image_Set'
        number = 1 if row[ 'Kind' ] == 'Image' else None
        if row[ 'Kind' ] == 'Video':
            if re.fullmatch( '[0-9]+', row[ 'Number_Of_Video_Frames' ] ):
                number = int( row[ 'Number_Of_Video_Frames' ] )
            else:
                look( 'Number_Of_Video_Frames', 'the number of frames is not known, so the usable range cannot be checked against it' )
    else:
        problem( 'Identifier', 'not in the map of the imported human input; this column is not for editing' )
        return None
    if row[ 'Checksum' ] != checksum:
        problem( 'Checksum', 'differs from the map; this column is not for editing' )
    if not kind_ok:
        problem( 'Kind', 'does not fit the identifier in the map; this column is not for editing' )
    for column, value in expected.items():
        if row[ column ] != value:
            look( column, 'the map has: ' + value )
    missing = sum( 1 for link in links if not os.path.exists( os.path.join( project_root, 'human', 'input', link ) ) )
    if missing:
        problem( 'Imported_Path', str( missing ) + ' of its ' + str( len( links ) ) + ' imported files cannot be found' )
    return number


def check_values( row, number, findings, name, line_number ):
    """Check the human's values in one row with Include Yes."""
    def problem( column, message ):
        findings.add( 'Problem', column, row[ column ], message, name, line_number )

    valid = {}
    for column, ( needed_by, _, allowed ) in HUMAN_COLUMNS.items():
        value = row[ column ]
        valid[ column ] = value != ''
        if value == '':
            if needed_by == 'phase 1 step 3':
                problem( column, 'empty; allowed: ' + allowed_text( allowed ) )
            elif needed_by:
                findings.add( 'Still empty', column, '', 'needed by ' + needed_by, name, line_number )
        elif value in STATUS_TERMS and column not in NO_STATUS:
            valid[ column ] = False   # no value to check any further
            if value == 'status_to_be_determined' and needed_by:
                findings.add( 'Still empty', column, value, 'needed by ' + needed_by, name, line_number )
        elif not value_is_allowed( value, allowed ) or ( value.lower().startswith( 'status_' ) and column not in NO_STATUS ):
            valid[ column ] = False
            suggestion = closest( value, allowed )
            problem( column, 'allowed: ' + ( 'any text, or one of ' + ', '.join( STATUS_TERMS ) if allowed is None else allowed_text( allowed ) ) + ( ' (did you mean ' + suggestion + '?)' if suggestion else '' ) )

    first = int( row[ 'First_Image_To_Use' ] ) if valid[ 'First_Image_To_Use' ] else 1
    last = int( row[ 'Last_Image_To_Use' ] ) if valid[ 'Last_Image_To_Use' ] else number
    for column, value in ( ( 'First_Image_To_Use', first ), ( 'Last_Image_To_Use', last ) ):
        if valid[ column ] and number is not None and value > number:
            problem( column, 'beyond the end: the recording has ' + str( number ) + ' images (or frames)' )
    if ( valid[ 'First_Image_To_Use' ] or valid[ 'Last_Image_To_Use' ] ) and last is not None and first > last and ( number is None or first <= number ):
        problem( 'First_Image_To_Use', 'after Last_Image_To_Use (' + str( last ) + ')' )

    sizes = ( 'Individual_Smallest_Size', 'Individual_Largest_Size', 'Individual_Size_Unit' )
    if any( row[ column ] for column in sizes ):
        for column in sizes:
            if row[ column ] == '':
                problem( column, 'empty, though the size range is partly filled in: fill in all three size columns, or none' )
    if valid[ sizes[ 0 ] ] and valid[ sizes[ 1 ] ] and float( row[ sizes[ 0 ] ] ) > float( row[ sizes[ 1 ] ] ):
        problem( sizes[ 0 ], 'larger than Individual_Largest_Size (' + row[ sizes[ 1 ] ] + ')' )

    status = row[ 'Interval_Status' ] if valid[ 'Interval_Status' ] else ''
    if status in ( 'Confirmed', 'Nominal' ):
        if row[ 'Interval_Between_Images_In_Seconds' ] in [ '' ] + STATUS_TERMS:
            problem( 'Interval_Between_Images_In_Seconds', ( 'empty' if row[ 'Interval_Between_Images_In_Seconds' ] == '' else 'no value' ) + ', though Interval_Status is ' + status )
        if row[ 'Interval_Evidence' ] in [ '' ] + STATUS_TERMS:
            problem( 'Interval_Evidence', ( 'empty' if row[ 'Interval_Evidence' ] == '' else 'no value' ) + ', though Interval_Status is ' + status + ': say how the interval is known' )
    if row[ 'Camera_Perspective' ] == 'From_Oblique' and row[ 'Camera_Axis_Angle_From_Vertical' ] == '':
        findings.add( 'Still empty', 'Camera_Axis_Angle_From_Vertical', '', 'needed by phase 8 for From_Oblique', name, line_number )


def check_rows( rows, files, sets, selected, project_root, findings ):
    """Check every row. Return the rows with Include Yes."""
    included = []
    for line_number, row in rows:
        name = row[ 'Added_File_Name' ] or row[ 'Identifier' ] or 'line ' + str( line_number )
        if row[ 'Include' ] not in HUMAN_COLUMNS[ 'Include' ][ 2 ]:
            suggestion = closest( row[ 'Include' ], HUMAN_COLUMNS[ 'Include' ][ 2 ] )
            findings.add( 'Problem', 'Include', row[ 'Include' ], ( 'empty; ' if row[ 'Include' ] == '' else '' ) + 'allowed: Yes or No' +
                          ( ' (did you mean ' + suggestion + '?)' if suggestion else '' ), name, line_number )
        if row[ 'Include' ] != 'Yes':
            continue
        included.append( ( line_number, name, row ) )
        if row[ 'Kind' ] not in DATASET_KINDS:
            findings.add( 'Problem', 'Kind', row[ 'Kind' ], 'not images or a video: set Include to No or delete the row', name, line_number )
        if selected is not None and row[ 'Identifier' ] not in selected and ( row[ 'Identifier' ] in files or row[ 'Identifier' ] in sets ):
            findings.add( 'Problem', 'Identifier', row[ 'Identifier' ], 'not in the selection this manifest was made from; select it in step 1 first', name, line_number )
        number = check_against_map( row, files, sets, project_root, findings, name, line_number )
        check_values( row, number, findings, name, line_number )
        if row[ 'Image_Set_Consistency' ].startswith( 'Varies' ):
            findings.add( 'Worth a look', 'Image_Set_Consistency', row[ 'Image_Set_Consistency' ], 'the images of this set differ', name, line_number )
        if row[ 'Read_Problem' ]:
            findings.add( 'Worth a look', 'Read_Problem', row[ 'Read_Problem' ], 'step 2 could not read everything', name, line_number )

    without_split = [ ( line_number, name ) for line_number, name, row in included if row[ 'data_split' ] == '' ]
    if 0 < len( without_split ) < len( included ):
        for line_number, name in without_split:
            findings.add( 'Worth a look', 'data_split', '', 'empty, though other rows have one: phase 2 asks for all or none', name, line_number )
    for identifier in ( selected or {} ):
        if identifier not in { row[ 'Identifier' ] for _, _, row in included }:
            findings.add( 'Worth a look', 'Include', '', 'selected in step 1, and left out here', selected[ identifier ], 0 )

    for column, what in ( ( 'Identifier', 'the same dataset is on more than one row; keep one' ), ( 'Checksum', 'exact copies (the same contents); keep one' ) ):
        values = collections.defaultdict( list )
        for line_number, name, row in included:
            if row[ column ]:
                values[ row[ column ] ].append( ( line_number, name, row[ 'Identifier' ] ) )
        for value, same in values.items():
            if column == 'Checksum' and len( { identifier for _, _, identifier in same } ) < 2:
                continue   # one dataset on several rows is already reported by its identifier
            if len( same ) > 1:
                together = ', '.join( name + ' (line ' + str( line_number ) + ')' for line_number, name, _ in same )
                for line_number, name, _ in same:
                    findings.add( 'Problem', column, '', what + ': ' + together, name, line_number )

    for column, ( _, same_for_setup, _ ) in HUMAN_COLUMNS.items():
        if same_for_setup:
            counts = collections.Counter( row[ column ] for _, _, row in included )
            if len( counts ) > 1:
                for line_number, name, row in included:
                    findings.add( 'Problem', column, row[ column ], 'must be the same on every row of this setup (one CABBAGE project per imaging setup)', name, line_number )
    return included


def print_findings( findings, label, number_of_rows, number_included ):
    problems = findings.count( 'Problem' )
    print( '# Manifest check: ' + label )
    print( '' )
    print( str( number_of_rows ) + ' rows, ' + str( number_included ) + ' with Include Yes.' )
    print( 'Result: ' + ( 'no problems.' if problems == 0 else 'problems to correct before this version can be used.' ) )
    for kind, title in ( ( 'Problem', 'Problems' ), ( 'Worth a look', 'Worth a look (not problems)' ), ( 'Still empty', 'Still empty (a later phase needs these; they can wait)' ) ):
        groups = findings.grouped( kind )
        if not groups:
            continue
        print( '' )
        print( '## ' + title )
        print( '' )
        for ( column, value, message ), rows in groups.items():
            everywhere = len( rows ) == number_included and number_included > 1
            print( '- ' + column + ( ': "' + value + '"' if value else '' ) + ': ' + message + '. ' + ( 'On all ' + str( len( rows ) ) + ' rows.' if everywhere else 'On:' ) )
            if not everywhere:
                for name, line_number in rows[ : MAXIMUM_NAMES ]:
                    print( '    - ' + name + ( ' (line ' + str( line_number ) + ')' if line_number else '' ) )
                if len( rows ) > MAXIMUM_NAMES:
                    print( '    - and ' + str( len( rows ) - MAXIMUM_NAMES ) + ' more' )


def main():
    parser = argparse.ArgumentParser( description = 'Check a version of the phase 1 manifest' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_manifest', required = True )
    parser.add_argument( '--input_manifest_name', default = '', help = 'the name the human gave it, if the file has another (an imported file)' )
    parser.add_argument( '--output_manifest', default = '', help = 'the rows with Include Yes, cleaned, if there are no problems' )
    parser.add_argument( '--output_findings', default = '', help = 'every finding, one row each' )
    arguments = parser.parse_args()

    if not os.path.isfile( arguments.input_manifest ):
        stop( [ 'The manifest is not there: ' + arguments.input_manifest ] )
    label = arguments.input_manifest_name or os.path.basename( arguments.input_manifest )
    headers, raw_rows = read_manifest( arguments.input_manifest )
    names = [ column_name( header ) for header in headers ]
    while names and names[ -1 ] == '':   # empty columns at the end, left by a spreadsheet program
        names.pop()
    files, sets = read_map( arguments.input_project_root )
    older = newer_series( label, files, arguments.input_project_root )
    missing = [ name for name in list( HUMAN_COLUMNS ) + OTHER_COLUMNS if name not in names ]
    repeated = sorted( name for name, count in collections.Counter( names ).items() if count > 1 and name )
    if missing or repeated or '' in names:
        stop( [ 'The columns of ' + label + ' are not those of step 2\'s template:' ] +
              ( [ 'missing: ' + ', '.join( missing ) ] if missing else [] ) +
              ( [ 'more than once: ' + ', '.join( repeated ) ] if repeated else [] ) +
              ( [ str( names.count( '' ) ) + ' columns without a header' ] if '' in names else [] ) + [ 'It may be an older manifest: ' + text for text in older ] )

    findings = Findings()
    rows = []
    for line_number, cells in raw_rows:
        while len( cells ) > len( names ) and cells[ -1 ] == '':
            cells.pop()
        if len( cells ) != len( names ):
            findings.add( 'Problem', 'Whole row', '', 'has ' + str( len( cells ) ) + ' cells, not ' + str( len( names ) ) + ' (a tab or line break inside a cell, or cells lost)', cells[ 0 ] or 'line ' + str( line_number ), line_number )
            continue
        rows.append( ( line_number, dict( zip( names, cells ) ) ) )

    for text in older:
        findings.add( 'Worth a look', 'File name', '', 'an older manifest? It was ' + text if text.startswith( 'made' ) else 'an older manifest? ' + text[ 0 ].upper() + text[ 1 : ], label, 0 )
    selected = selected_datasets( label, files, sets, arguments.input_project_root, findings )
    included = check_rows( rows, files, sets, selected, arguments.input_project_root, findings )
    if not included:
        findings.add( 'Problem', 'Include', '', 'no row has Include Yes', 'the whole manifest', 0 )

    print_findings( findings, label, len( raw_rows ), len( included ) )
    if arguments.output_findings:
        os.makedirs( os.path.dirname( arguments.output_findings ) or '.', exist_ok = True )
        with open( arguments.output_findings, 'w', encoding = 'utf-8' ) as output_file:
            output_file.write( 'Finding (Problem, Worth a look or Still empty)\tColumn (the manifest column)\tValue (the value in the manifest)\tMessage (what is wrong, or what is allowed)\tAdded_File_Name (the row, by the name the human knows)\tLine (line number in the manifest; 0 for the whole manifest)\n' )
            for finding in findings.rows:
                output_file.write( '\t'.join( str( part ) for part in finding ) + '\n' )
    if findings.count( 'Problem' ):
        sys.exit( 1 )
    if arguments.output_manifest:
        os.makedirs( os.path.dirname( arguments.output_manifest ) or '.', exist_ok = True )
        with open( arguments.output_manifest, 'w', encoding = 'utf-8' ) as output_file:
            output_file.write( '\t'.join( headers[ : len( names ) ] ) + '\n' )
            for _, _, row in included:
                output_file.write( '\t'.join( row[ name ] for name in names ) + '\n' )


if __name__ == '__main__':
    main()
