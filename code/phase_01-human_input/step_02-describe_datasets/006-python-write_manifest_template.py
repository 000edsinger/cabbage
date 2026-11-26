#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: join the rows from the map with the facts found by scripts 003 to 005 into the phase 1 manifest template (with an Include column and the details for the human to fill in), and write a short report of what was found
# Human: Eric Edsinger
# 2026-11-25: data_split and individuals_set, lowercase as everything new (convention 43; Eric).
# 2026-11-26: darkest_usable_brightness (Eric).
# 2026-11-24: status_unknown in place of Unknown (Eric).
# 2026-11-24: Holds_Location, whether a file holds the place it was recorded (Eric).
# 2026-11-24: Data_Quality, the human's own assessment of each dataset (Eric).
# 2026-11-24: in step 2, describe datasets: the selected datasets only (Eric).
# 2026-11-24: Reference_Viewpoint in place of Scene_Orientation; a Nominal interval is used, and labeled nominal; the size range in three columns; the usable range is the human's own finding, not read off step 2 (Eric).
# 2026-11-22: First_Image_To_Use and Last_Image_To_Use (trimming recorded, never cut); column order (name, path, the human's columns, the map, the facts) and "Human Input Required:" headers (Eric); interval rules (nominal setting, one image, order), gaps rule, Image_Time_Precision and Image_Times_In_Order, report items, no double quotes in headers (reviews of 2026-11-21 and 2026-11-22, decided by Eric).

"""
CABBAGE phase 1, step 2, script 006: write the manifest template

For non-programmers: this writes the table the human works on (Eric, 2026-11-21). It has one row
per dataset of the human's selection (Eric, 2026-11-24). The columns come in this order (Eric, 2026-11-22):

1. The name the human knows (Added_File_Name: the file name, or for an image set the parent folder
   of its images), then where it was added (Added_Path). CABBAGE itself works with the identifier.
2. Every column the human fills in: Include (Yes by default), then the details only the human can
   give. Each header starts "Human Input Required:" or, for a column that may stay empty, "Human
   Input Optional:" (Eric, 2026-11-22). Each says whether it is per dataset or the same for every
   row of the setup (one CABBAGE project per imaging setup, Eric 2026-11-21), which step or phase
   first needs it, and gives examples. Where a script found a
   likely value, it is already filled in, with its evidence.
3. "from the map": the columns of the import's map (human_input_identifiers.tsv) that are of use here,
   plus the kind of each row and the number of images in each set. The map's bookkeeping columns, such
   as modification times, are left out (Eric, 2026-11-24): they were for choosing, which is step 1's.
4. "found by script 00N": facts the scripts read from the files. Not for editing.

The interval between images is filled in from, in this order: the capture times in companion
files; the images' EXIF times, only if every image gives a fraction of a second (whole seconds
are only good to about a second) and the times are in image order; the recording app's interval
setting, a nominal value, which Interval_Evidence names as such. An interval of 0 is never filled
in, nor one for a set of a single image (there is nothing between images), nor a video's (its
frame rate is its playback rate). Possible gaps come from the capture times where there are any,
otherwise from the EXIF times, whole seconds included: a pause shows either way (Eric, 2026-11-22).
The report lists intervals found but not filled in, sets for which no interval could be worked
out, image sets with an orientation tag, and sets whose times are not in image order.

Headers hold no double quotes, so a spreadsheet saving the table as tab-separated text does not
add quotes to them (reviews of 2026-11-22).

What the human does with it:

- Fill in the details. Each "Human Input Required:" or "Human Input Optional:" header says which step or phase first needs it, and the
  allowed values. Details a later phase needs can wait.
- Save each revision with the number raised by one (<template name>-updated_01.tsv, -updated_02.tsv;
  Eric, 2026-11-21; script 009 puts the -updated_00 copy in input_preparation/), and the AI adds the
  version that is ready, under its own name, to
  human/input/added/cabbage_inputs/phase_01/ and imports it, with the human's approval.
- Step 3 then checks it, reports every missing or invalid value at once, and shows the datasets as
  the manifest describes them, in rounds. Include is Yes on every row; a dataset that turns out not to
  be wanted is set to No, or its row deleted.

Usage (normally called by the Snakefile):
    python3 006-python-write_manifest_template.py --input_check_table output/1-output/1-input_check.tsv \
        --input_rows output/2-output/2-rows_of_the_selection.tsv --input_video_facts output/3-output/3-video_facts.tsv \
        --input_image_facts output/4-output/4-image_facts.tsv --input_companion_facts output/5-output/5-companion_facts.tsv \
        --input_live_photo_pairs output/4-output/4-live_photo_pairs.tsv \
        --output_template output/6-output/6-cabbage-phase_01-human_manifest_template-selection_<identifier>.tsv \
        --output_report output/6-output/6-template_report.md
"""

import argparse
import collections
import os

# Facts in the template: ( template column header, source table, source column name ). Not for editing by the human.
FOUND_COLUMNS = [
    ( 'Width_In_Pixels (found by script 003 or 004: as stored, before any rotation or orientation tag is applied; for a set, if all its images agree)', 'any', 'Width_In_Pixels' ),
    ( 'Height_In_Pixels (found by script 003 or 004: as stored, before any rotation or orientation tag is applied; for a set, if all its images agree)', 'any', 'Height_In_Pixels' ),
    ( 'Format_Or_Codec (found by script 003 or 004: image format, or video codec)', 'any', 'Format_Or_Codec' ),
    ( 'Video_Rotation_Tag_In_Degrees_Clockwise (found by script 003: the turn stored in a video, which players and ffmpeg apply when showing it, clockwise: 0, 90, 180 or 270; empty if none)', 'video', 'Rotation_Tag_In_Degrees_Clockwise' ),
    ( 'Image_Orientation_Tag (found by script 004: the EXIF orientation tag as stored, the turn a viewer applies when showing the image: 1 = none, 3 = 180 degrees, 6 = 90 degrees clockwise, 8 = 90 degrees counterclockwise, 2, 4, 5 and 7 mirrored)', 'image', 'Orientation_Tag' ),
    ( 'Number_Of_Video_Frames (found by script 003: from the video header; frame N of the video is its image N)', 'video', 'Number_Of_Video_Frames' ),
    ( 'Video_Duration_In_Seconds (found by script 003: from the video header)', 'video', 'Video_Duration_In_Seconds' ),
    ( 'Video_Frame_Rate_Reported_By_File (found by script 003: frames per second the file reports; the playback rate, which for a time-lapse is not the capture rate)', 'video', 'Video_Frame_Rate_Reported_By_File' ),
    ( 'Recording_Start_As_Recorded (found by script 003 or 004: when the recording, or a set\'s first image, was taken, as the recording device wrote it)', 'any', 'Recording_Start_As_Recorded' ),
    ( 'Recording_Start_UTC (found by script 003, 004 or 005: the same in UTC, where the time zone is known)', 'any', 'Recording_Start_UTC' ),
    ( 'File_Created_UTC (found by script 003: the creation time stored in a video file; for an exported video, usually the export time, not the recording time)', 'video', 'File_Created_UTC' ),
    ( 'Recording_End_UTC (found by script 004 or 005: for a set, when its last image was taken)', 'any', 'Recording_End_UTC' ),
    ( 'Camera (found by script 003 or 004: make and model the files name)', 'any', 'Camera' ),
    ( 'Number_Of_Images_With_Time (found by script 004: for a set, how many images give the EXIF time they were taken)', 'image', 'Number_Of_Images_With_Time' ),
    ( 'Interval_From_Image_Times_Median_In_Seconds (found by script 004: for a set, median time between consecutive images from their EXIF times)', 'image', 'Interval_From_Image_Times_Median_In_Seconds' ),
    ( 'Interval_From_Image_Times_Range_In_Seconds (found by script 004: smallest and largest)', 'image', 'Interval_From_Image_Times_Range_In_Seconds' ),
    ( 'Image_Time_Precision (found by script 004: for a set, how many images with a time give a fraction of a second, and how many a time zone; an interval is filled in from EXIF times only if every image gives a fraction)', 'image', 'Image_Time_Precision' ),
    ( 'Image_Times_In_Order (found by script 004: for a set, Yes if every image was taken after the one before it, in image order; an interval is filled in from EXIF times only if Yes)', 'image', 'Image_Times_In_Order' ),
    ( 'Capture_Interval_Setting_In_Seconds (found by script 005: the interval the recording app was set to, from its companion files; a nominal value)', 'companion', 'Capture_Interval_Setting_In_Seconds' ),
    ( 'Interval_From_Capture_Times_Median_In_Seconds (found by script 005: median time between consecutive images from the companion file\'s capture times)', 'companion', 'Interval_From_Capture_Times_Median_In_Seconds' ),
    ( 'Interval_From_Capture_Times_Range_In_Seconds (found by script 005: smallest and largest)', 'companion', 'Interval_From_Capture_Times_Range_In_Seconds' ),
    ( 'Number_Of_Possible_Gaps (found by script 004 or 005: intervals more than 1.5 times the median, from the capture times where there are any, otherwise from the EXIF times; missing images or a pause)', 'gaps', '' ),
    ( 'Recording_Segments (found by script 005: segments in the companion file and the image each starts at; a new segment is likely a pause and resume)', 'companion', 'Recording_Segments' ),
    ( 'Image_Set_Consistency (found by script 004: whether all images of a set have the same size, format and orientation tag)', 'image', 'Image_Set_Consistency' ),
    ( 'Companion_Source (found by script 005: the companion files read)', 'companion', 'Companion_Source' ),
    ( 'Holds_Location (found by script 003 or 004: Yes if the file holds the location where it was recorded, for a set with how many of its images do; No if not; the location itself is never written here; look at this before you share or publish a file)', 'any', 'Holds_Location' ),
    ( 'Live_Photo_Pair (found by script 004: the other half of an iPhone Live Photo, a still and its short movie, matched by Apple\'s ContentIdentifier tag; for a still, its movie; for a movie, its still)', 'live', '' ),
    ( 'Read_Problem (found by script 003, 004 or 005: anything that could not be read)', 'problem', '' ),
]

# Details for the human: ( header, first needed by ). The header says whether a column is per dataset or the same for every
# row of the setup (one CABBAGE project per imaging setup, Eric 2026-11-21), and its allowed values.
FILL_IN_COLUMNS = [
    ( 'Rotation_In_Degrees_Clockwise (per dataset, needed by phase 1 step 3: 0, 90, 180 or 270; the turn that shows every dataset of this setup the same way up, after any rotation or orientation tag, as on step 2\'s contact sheets; phase 1 step 4 turns a copy for good, lossless when possible, and never changes the original)', 'phase 1 step 3' ),
    ( 'Mirror (per dataset, optional, used by phase 1 step 3: None or Horizontal; empty means None)', '' ),
    ( 'First_Image_To_Use (per dataset, used by phase 1 steps 3 and 4: the first image of the usable part, by number, image 1 being the first (for a video, its frame number); empty means from the first)', '' ),   # Eric, 2026-11-22: trimming is recorded, never cut
    ( 'Last_Image_To_Use (per dataset, used by phase 1 steps 3 and 4: the last image of the usable part, by number; empty means to the last)', '' ),
    ( 'Interval_Between_Images_In_Seconds (per dataset, needed by phase 4: real time between consecutive images; filled in where a script found it: from capture times, from EXIF times with fractions of a second, or else from the recording app\'s interval setting, a nominal value; Interval_Evidence says which; for a video, the real time between frames, which for a time-lapse is the capture interval, not the playback rate)', 'phase 4' ),
    ( 'Interval_Status (per dataset, needed by phase 4: Confirmed (measured), Nominal (set or planned) or status_unknown; CONVENTIONS.md convention 25: rates, durations and speeds use a Confirmed or Nominal interval, and those from a Nominal one are labeled so; none are reported with status_unknown)', 'phase 4' ),
    ( 'Interval_Evidence (per dataset, needed with the status: how the interval is known; filled in where a script found it)', 'phase 4' ),
    ( 'Conditions (per dataset, optional: what differs in this recording within the setup, for example \'sand\' or \'no sand\')', '' ),
    ( 'Data_Quality (per dataset, optional: your own assessment of the usable part, by eye: High, Medium_High, Medium, Medium_Low or Low; empty means not assessed)', '' ),   # recorded only; no step acts on it (Eric, 2026-11-24)
    ( 'data_split (per dataset, optional: train, validation, test or none; what the recording is for when a model is trained or a setting is chosen, as from phase 2 on; a test recording is not used, or looked at by a tool, until the final test; keep recordings of one day together where you can; empty if nothing is to be trained or chosen)', '' ),   # Eric, 2026-11-25
    ( 'individuals_set (per dataset, optional: a name of your choice, starting individuals_set_, for example individuals_set_smith_1; recordings with the same name show the same individuals, so a tag number means one individual only within its set; empty if not known)', '' ),
    ( 'Number_Of_Individuals (per dataset, optional: how many, if known and constant)', '' ),
    ( 'Camera_Number (per dataset, needed by phase 2: 1, 2, 3, ...; rows with the same scene and moment but different cameras share a Scene_Name)', 'phase 2' ),
    ( 'Scene_Name (per dataset, optional: a short name shared by the rows that show the same scene, for example several cameras; empty if the row stands alone)', '' ),
    ( 'Recorded_By (per dataset, optional: who recorded it)', '' ),
    ( 'Note (per dataset, optional: anything else, such as why a row is left out)', '' ),
    ( 'What_Counts_As_An_Individual (same for every row of this setup, needed by phase 2: what the segmentation is to find, for example \'adult sand dollar\')', 'phase 2' ),
    ( 'Individual_Taxon (same for every row of this setup, optional: the taxon of the individuals)', '' ),
    ( 'Individual_Smallest_Size (same for every row of this setup, may be used by phase 3: the smallest size of an individual, a number without its unit, from physical measurements collected or calculated, for example 20)', '' ),   # three columns in place of Individual_Size_Range (Eric, 2026-11-24)
    ( 'Individual_Largest_Size (same for every row of this setup, may be used by phase 3: the largest size of an individual, a number without its unit, for example 60)', '' ),
    ( 'Individual_Size_Unit (same for every row of this setup, may be used by phase 3: the unit of the smallest and largest size: millimeters, centimeters or meters)', '' ),   # metric only (Eric, 2026-11-22): pixels differ between datasets of one setup
    ( 'Individual_Identification_Method (same for every row of this setup, needed by phase 4: how individuals are told apart, for example \'numbered tags, each distinct\' or \'none\')', 'phase 4' ),
    ( 'Individual_Identification (same for every row of this setup, needed by phase 4: Always_Identifiable or May_Be_Unidentified)', 'phase 4' ),
    ( 'Individual_Identification_How_Known (same for every row of this setup, optional: By_Design, Checked or Assumed)', '' ),
    ( 'Scene_Presence_Absence (same for every row of this setup, needed by phase 5: Always_Present or Come_And_Go)', 'phase 5' ),
    ( 'Scene_Presence_Absence_How_Known (same for every row of this setup, optional: By_Design, Checked or Assumed)', '' ),
    ( 'Visibility (same for every row of this setup, needed by phase 8: Always_Visible or May_Be_Hidden)', 'phase 8' ),
    ( 'Visibility_How_Known (same for every row of this setup, optional: By_Design, Checked or Assumed)', '' ),
    ( 'Camera_Perspective (same for every row of this setup, needed by phase 8: From_Top, From_Bottom, From_Side or From_Oblique)', 'phase 8' ),
    ( 'Camera_Axis_Angle_From_Vertical (same for every row of this setup, optional, needed by phase 8 for From_Oblique: degrees, 0 = from the top, 90 = from the side, 180 = from the bottom)', '' ),
    ( 'Reference_Viewpoint (same for every row of this setup, optional: the view that the rotations turn every dataset to, which fixes scene x and y, for example \'a researcher standing at the tank\')', '' ),   # in place of Scene_Orientation (Eric, 2026-11-24; framework D42, D43)
    ( 'darkest_usable_brightness (same for every row of this setup, optional, used from phase 2 on: the average gray value, 0 black to 255 white, of the darkest images in which you can still see the individuals, chosen from step 2\'s sheets by brightness; darker images are left out and recorded as too dark; empty means every image is used)', '' ),   # Eric, 2026-11-26
]
BOOKKEEPING_COLUMNS = ( 'Imported_File_Name', 'Modification_Time_In_Seconds', 'Change_Time_In_Seconds', 'Imported_At', 'Status', 'Status_Changed_At', 'Retired_Reason',
                        'Image_Set_Sequential', 'Image_Sets_Sequential_Table_Checksum' )   # of the map, left out of the template (Eric, 2026-11-24)
NAME_POSITION = 3   # Added_File_Name in 002's rows (Kind, Identifier, Added_Path, Added_File_Name, ...): the template's first column
PATH_POSITION = 2   # Added_Path: the template's second column (Eric, 2026-11-22)
HUMAN_INPUT = 'Human Input Required: '   # starts the header of every column the human must fill in (Eric, 2026-11-22)
HUMAN_INPUT_OPTIONAL = 'Human Input Optional: '   # and of every column the human may leave empty (Eric, 2026-11-22)


def human_header( header, needed_by ):
    """A column for the human: Required if a step or phase needs it, Optional otherwise (the word optional then leaves the text)."""
    if needed_by:
        return HUMAN_INPUT + header
    return HUMAN_INPUT_OPTIONAL + header.replace( ', optional:', ':' ).replace( ', optional,', ',' )
INCLUDE_HEADER = 'Include (needed by phase 1 step 3: Yes or No, Yes by default, as selected in step 1; only rows with Yes go on; rows may also simply be deleted)'


def clean( value ):
    """A value safe for one table cell: no tabs or line breaks."""
    return ' '.join( value.replace( '\t', ' ' ).splitlines() )


def positive( text ):
    """True if text is a number above 0."""
    try:
        return float( text ) > 0
    except ValueError:
        return False


def every_image_has_a_fraction( precision ):
    """From 004's Image_Time_Precision, 'Fraction of a second: N of M; ...': True if N equals M."""
    try:
        counts = precision.split( ';' )[ 0 ].split( ':' )[ 1 ].split( ' of ' )
        return int( counts[ 0 ] ) == int( counts[ 1 ] ) > 0
    except ( IndexError, ValueError ):
        return False


def read_table( path ):
    """Return { identifier: { column name: value } }, column names without their descriptions."""
    with open( path, 'r' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        table = {}
        for line in input_file:
            parts = line.rstrip( '\n' ).split( '\t' )
            table[ parts[ 0 ] ] = dict( zip( names, parts ) )
    return table


def main():
    parser = argparse.ArgumentParser( description = 'Write the phase 1 manifest template and its report' )
    parser.add_argument( '--input_check_table', required = True )
    parser.add_argument( '--input_rows', required = True )
    parser.add_argument( '--input_video_facts', required = True )
    parser.add_argument( '--input_image_facts', required = True )
    parser.add_argument( '--input_companion_facts', required = True )
    parser.add_argument( '--input_live_photo_pairs', required = True )
    parser.add_argument( '--output_template', required = True )
    parser.add_argument( '--output_report', required = True )
    arguments = parser.parse_args()

    with open( arguments.input_check_table, 'r' ) as input_file:
        input_file.readline()
        check = dict( line.rstrip( '\n' ).split( '\t', 1 ) for line in input_file )
    with open( arguments.input_rows, 'r' ) as input_file:
        row_headers = input_file.readline().rstrip( '\n' ).split( '\t' )
        rows = [ line.rstrip( '\n' ).split( '\t' ) for line in input_file ]
    rest_positions = [ position for position, header in enumerate( row_headers )
                       if position not in ( NAME_POSITION, PATH_POSITION ) and header.split( ' (' )[ 0 ] not in BOOKKEEPING_COLUMNS ]
    tables = { 'video': read_table( arguments.input_video_facts ), 'image': read_table( arguments.input_image_facts ),
               'companion': read_table( arguments.input_companion_facts ) }

    live_partners = {}
    with open( arguments.input_live_photo_pairs, 'r' ) as input_file:
        input_file.readline()
        for line in input_file:
            parts = line.rstrip( '\n' ).split( '\t' )
            if len( parts ) >= 2:
                live_partners[ parts[ 0 ] ] = parts[ 1 ]
                live_partners[ parts[ 1 ] ] = parts[ 0 ]
    output_rows = []
    findings = collections.defaultdict( list )
    for row in rows:
        kind, identifier = row[ 0 ], row[ 1 ]
        label = identifier + ' (' + clean( row[ NAME_POSITION ] ) + ')'   # in the report: the identifier and the name the human knows
        facts = {}
        for source in ( 'video', 'image', 'companion' ):
            for name, value in tables[ source ].get( identifier, {} ).items():
                if value and not facts.get( ( 'any', name ) ):
                    facts[ ( 'any', name ) ] = value
                facts[ ( source, name ) ] = value
        # The interval: companion capture times, then EXIF times with fractions of a second and in order, then the app's
        # setting (nominal); never 0, never for a set of one image (Eric, 2026-11-22)
        interval = evidence = ''
        companion = tables[ 'companion' ].get( identifier, {} )
        image = tables[ 'image' ].get( identifier, {} )
        capture_median = companion.get( 'Interval_From_Capture_Times_Median_In_Seconds', '' )
        image_median = image.get( 'Interval_From_Image_Times_Median_In_Seconds', '' )
        setting = companion.get( 'Capture_Interval_Setting_In_Seconds', '' )
        one_image = kind == 'Image_Set' and row[ 16 ] == '1'
        in_order = image.get( 'Image_Times_In_Order', '' )
        if one_image:
            pass
        elif positive( capture_median ):
            interval = capture_median
            evidence = ( 'median of the capture times in the companion files (range ' + companion[ 'Interval_From_Capture_Times_Range_In_Seconds' ] +
                         ' seconds; app setting ' + setting + ' seconds; ' + companion[ 'Agreement_With_Image_Times' ] + ')' )
        elif positive( image_median ) and every_image_has_a_fraction( image.get( 'Image_Time_Precision', '' ) ) and in_order == 'Yes':
            interval = image_median
            evidence = 'median of the EXIF times of the images (range ' + image[ 'Interval_From_Image_Times_Range_In_Seconds' ] + ' seconds)'
        elif positive( setting ):
            interval = setting
            evidence = ( 'the recording app\'s interval setting (a nominal value, from its companion files); no interval could be worked out '
                         'from capture or image times' )
        # Gaps: from the capture times where there are any, otherwise from the EXIF times (Eric, 2026-11-22)
        gaps = companion.get( 'Number_Of_Possible_Gaps', '' ) if capture_median else image.get( 'Number_Of_Possible_Gaps', '' )
        if image_median and image_median != interval and not capture_median and not one_image:
            reasons = [ reason for reason, applies in (
                ( image.get( 'Image_Time_Precision', '' ), not every_image_has_a_fraction( image.get( 'Image_Time_Precision', '' ) ) ),
                ( 'times not in image order', in_order != 'Yes' ), ( 'a median of 0', not positive( image_median ) ) ) if applies and reason ]
            findings[ 'Intervals found but not filled in' ].append(
                label + ': median ' + image_median + ' seconds from EXIF times, not filled in (' + ( '; '.join( reasons ) or 'see Image_Time_Precision' ) +
                ( '; the app\'s nominal setting was used instead' if interval else '' ) + ')' )
        elif capture_median and not positive( capture_median ):
            findings[ 'Intervals found but not filled in' ].append( label + ': median ' + capture_median + ' seconds from capture times, not filled in (0)' )
        elif kind == 'Image_Set' and not interval and not image_median and not capture_median:
            findings[ 'Image sets with no interval worked out' ].append(
                label + ': ' + ( 'a single image' if one_image else ( image.get( 'Image_Time_Precision', '' ) or 'its images give no times' ) ) )
        if kind == 'Image_Set' and image.get( 'Orientation_Tag', '' ) not in ( '', '1', 'varies' ):
            findings[ 'Image sets with an orientation tag (a viewer turns every image)' ].append( label + ': tag ' + image[ 'Orientation_Tag' ] )
        if kind == 'Image_Set' and in_order == 'No':
            findings[ 'Image sets whose times are not in image order' ].append( label + ': ' + image.get( 'Interval_From_Image_Times_Range_In_Seconds', '' ) + ' seconds between images' )

        found = []
        for _, source, name in FOUND_COLUMNS:
            if source == 'live':
                found.append( live_partners.get( identifier, '' ) )
            elif source == 'gaps':
                found.append( gaps )
            elif source == 'problem':
                problems = [ tables[ table ].get( identifier, {} ).get( column, '' ) for table, column in
                             ( ( 'video', 'Read_Problem' ), ( 'image', 'Read_Problem' ), ( 'companion', 'Companion_Problem' ) ) ]
                found.append( '; '.join( problem for problem in problems if problem ) )
            else:
                found.append( facts.get( ( source, name ), '' ) )
        fill_in = [ '' ] * len( FILL_IN_COLUMNS )
        names = [ header.split( ' (' )[ 0 ] for header, _ in FILL_IN_COLUMNS ]
        fill_in[ names.index( 'Interval_Between_Images_In_Seconds' ) ] = interval
        fill_in[ names.index( 'Interval_Evidence' ) ] = evidence
        # First the name the human knows (the file name, or the parent folder of a set's images), then Include;
        # CABBAGE itself works with the identifier (Eric, 2026-11-21)
        # The name the human knows and where it was added, then the columns the human fills in, then the rest of the map's
        # columns, then the facts found (Eric, 2026-11-22); CABBAGE itself works with the identifier
        rest_of_map = [ value for position, value in enumerate( row ) if position in rest_positions ]
        output_rows.append( [ row[ NAME_POSITION ], row[ PATH_POSITION ], 'Yes' ] + fill_in + rest_of_map + found )

        if found[ -1 ]:
            findings[ 'Read problems' ].append( label + ', ' + kind + ': ' + found[ -1 ] )
        if image.get( 'Image_Set_Consistency', '' ).startswith( 'Varies' ):
            findings[ 'Image sets whose images differ' ].append( label + ': ' + image[ 'Image_Set_Consistency' ] )
        if gaps and gaps != '0':
            findings[ 'Image sets with possible gaps' ].append( label + ': possible gaps ' + gaps +
                ( '; recording segments ' + companion[ 'Recording_Segments' ] if companion.get( 'Recording_Segments', '1' ) != '1' else '' ) )
        if facts.get( ( 'any', 'Holds_Location' ), '' ).startswith( 'Yes' ):
            findings[ 'Files that hold the location where they were recorded (look before you share or publish them)' ].append( label + ': ' + facts[ ( 'any', 'Holds_Location' ) ] )
        if kind == 'Video' and facts.get( ( 'video', 'Rotation_Tag_In_Degrees_Clockwise' ) ):
            findings[ 'Videos with a rotation tag' ].append( label + ': ' + facts[ ( 'video', 'Rotation_Tag_In_Degrees_Clockwise' ) ] + ' degrees clockwise' )
        if kind == 'Video' and facts.get( ( 'video', 'Number_Of_Video_Streams' ), '1' ) not in ( '', '0', '1' ):
            findings[ 'Videos with more than one video stream (the facts are of the first)' ].append( label + ': ' + facts[ ( 'video', 'Number_Of_Video_Streams' ) ] + ' video streams' )

    headers = ( [ row_headers[ NAME_POSITION ], row_headers[ PATH_POSITION ], HUMAN_INPUT + INCLUDE_HEADER ] +
                [ human_header( header, needed_by ) for header, needed_by in FILL_IN_COLUMNS ] +
                [ header for position, header in enumerate( row_headers ) if position in rest_positions ] +
                [ header for header, _, _ in FOUND_COLUMNS ] )
    os.makedirs( os.path.dirname( arguments.output_template ) or '.', exist_ok = True )
    with open( arguments.output_template, 'w' ) as output_file:
        output_file.write( '\t'.join( headers ) + '\n' )
        for output_row in output_rows:
            output_file.write( '\t'.join( clean( value ) for value in output_row ) + '\n' )

    kinds = collections.Counter( row[ 0 ] for row in rows )
    interval_position = [ header.split( ' (' )[ 0 ] for header in headers ].index( HUMAN_INPUT + 'Interval_Between_Images_In_Seconds' )
    interval_count = sum( 1 for output_row in output_rows if output_row[ interval_position ] )
    report = [
        '# Phase 1 manifest template: report',
        '',
        '- Template: `' + os.path.basename( arguments.output_template ) + '`',
        '- Made from: the selection ' + check[ 'Selection' ] + ' (' + check[ 'Selection_Identifier' ] + '), and the map `' + check[ 'Map' ] + '` (SHA-256 ' + check[ 'Map_Checksum' ] + ')',
        '- Rows: ' + str( len( rows ) ) + ', one per selected dataset: ' + ', '.join( kind + ' ' + str( kinds[ kind ] ) for kind in
                                                                                                  ( 'Image_Set', 'Video', 'Image', 'Table', 'Document', 'Other' ) ),
        '- Interval between images filled in for ' + str( interval_count ) + ' rows (from capture times, EXIF times with fractions of a second, or else the app\'s nominal setting; never 0). Videos are left for the human: a file\'s frame rate is its playback rate.',
        '',
        '## Worth a look',
        '',
    ]
    if not findings:
        report.append( 'Nothing unusual was found.' )
    for title, items in findings.items():
        report += [ '**' + title + '** (' + str( len( items ) ) + ')', '' ] + [ '- ' + item for item in items[ : 50 ] ]
        if len( items ) > 50:
            report.append( '- and ' + str( len( items ) - 50 ) + ' more (see the template)' )
        report.append( '' )
    report += [
        '## What the human does next',
        '',
        '1. Look at the contact sheets.',
        '2. Fill in the Human Input Required columns. Each header says which step or phase first needs it:',
        '',
        '| Column | First needed by |',
        '|---|---|',
        '| Include | phase 1 step 3 |',
    ]
    report += [ '| ' + header.split( ' (' )[ 0 ] + ' | ' + ( needed or 'optional' ) + ' |' for header, needed in FILL_IN_COLUMNS ]
    report += [
        '',
        '3. Work on the copy in `human/research_notebook/input_preparation/cabbage_inputs/phase_01/` (ending `-updated_00.tsv`) and save each revision with the number raised by one (`-updated_01.tsv`, `-updated_02.tsv`). The AI adds the version that is ready, under its own name, to `human/input/added/cabbage_inputs/phase_01/` and imports it, with the human\'s approval.',
        '4. Step 3 checks it, lists every missing or invalid value at once, and shows each dataset as the manifest describes it, in rounds; step 4 prepares them. Details a later phase needs can be filled in later, in a later revision (`-updated_NN.tsv`), added and imported the same way.',
        '',
    ]
    with open( arguments.output_report, 'w' ) as output_file:
        output_file.write( '\n'.join( report ) )
    print( 'Wrote ' + arguments.output_template + ' (' + str( len( output_rows ) ) + ' rows, ' + str( len( headers ) ) + ' columns)' )
    print( 'Wrote ' + arguments.output_report )


if __name__ == '__main__':
    main()
