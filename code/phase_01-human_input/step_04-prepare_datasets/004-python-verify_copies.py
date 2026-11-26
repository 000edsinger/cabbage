#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: verify every prepared copy against its original (nothing lost, turned the right way), and write the table of the prepared datasets that phase 2 reads
# Human: Eric Edsinger

"""
CABBAGE phase 1, step 4, script 004: verify every copy, and write the table of the prepared datasets

For non-programmers: every copy is checked against its original, in other ways than it was made:

- Nothing lost. A copied file has the same checksum as its original. A turned JPEG is turned back, and must then be the same,
  byte for byte, as the original's compressed picture. A turned PNG or TIFF must hold exactly the original's values, turned. A turned video must be the same as its original, byte for byte, except
  for the few bytes of its header that hold the turn (36 at most, side by side), and that turn must be the one wanted. A JPEG whose
  turn is stored in its orientation tag must have the original's compressed picture, unturned.
- Turned the right way. The original is read as a viewer shows it, turned here as the contact sheets of step 3 were, and
  compared with the copy as a viewer shows it: every image, and three frames of every video (first, middle and near the end).
  The two may differ only by rounding (on average 3 of 255 levels at most). An image that is nearly one color, such as a
  black one, can't show which way round it is; every image of a set is turned by the same code, so the others show it.
- Kept. The time an image was taken, the number of a video's frames, the number of files.

It stops, listing every problem, if anything is not as it should be. Then it writes the table of the prepared datasets: one
row per dataset, with all the columns of the verified manifest and, first, what phase 2 needs. Nothing is cut: the usable
part (First_Image_To_Use, Last_Image_To_Use) is given with each dataset, in full numbers.

Usage (normally called by the Snakefile):
    python3 004-python-verify_copies.py --input_project_root ../../../.. --input_manifest output/1-output/1-manifest_checked.tsv \
        --input_files output/2-output/2-files_to_prepare.tsv --input_prepared_files output/3-output/3-<manifest identifier>-prepared_files.tsv \
        --input_prepared_folder output/3-output/3-<manifest identifier>-prepared_datasets --input_cores 8 \
        --output_table output/4-output/4-<manifest identifier>-prepared_datasets.tsv --output_verification output/4-output/4-verification.tsv
"""

import argparse
import concurrent.futures
import hashlib
import io
import json
import os
import re
import struct
import subprocess
import sys
import warnings

from PIL import Image, ImageChops, ImageOps, ImageStat
import pillow_heif

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = None   # large microscope images are the human's own data
PREFIXES = ( 'Human Input Required: ', 'Human Input Optional: ' )
TURNS = { '90': Image.Transpose.ROTATE_270, '180': Image.Transpose.ROTATE_180, '270': Image.Transpose.ROTATE_90 }   # Pillow turns counterclockwise; these are clockwise
TURNED_BACK = { 'rotate_90': [ '-rotate', '270' ], 'rotate_180': [ '-rotate', '180' ], 'rotate_270': [ '-rotate', '90' ], 'flip_horizontal': [ '-flip', 'horizontal' ],
                'flip_vertical': [ '-flip', 'vertical' ], 'transpose': [ '-transpose' ], 'transverse': [ '-transverse' ] }
LARGEST_DIFFERENCE = 3.0         # average, of 255 levels
SIZE_IN_PIXELS = 640             # longest side of the pictures compared
TIME_TAGS = ( 36867, 37521, 36881 )   # DateTimeOriginal, SubSecTimeOriginal, OffsetTimeOriginal
BLOCK = 4 * 1048576
STORED_INSTEAD = 'turn stored in the orientation tag'   # script 003's method for a JPEG that could not be rearranged exactly
SNAKEMAKE_TIMESTAMP = '.snakemake_timestamp'   # Snakemake's own file in a folder it made


class CopyProblem( Exception ):
    """Something wrong with one copy, in the human's terms."""


def column_name( header ):
    for prefix in PREFIXES:
        if header.startswith( prefix ):
            header = header[ len( prefix ) : ]
    return header.split( ' (' )[ 0 ]


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        headers = input_file.readline().rstrip( '\n' ).split( '\t' )
        names = [ column_name( header ) for header in headers ]
        return headers, [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


def checksum_of_file( path ):
    digest = hashlib.sha256()
    with open( path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( BLOCK ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def turn( image, row ):
    """As the contact sheets of step 3 turn an image."""
    if row[ 'Rotation_In_Degrees_Clockwise' ] in TURNS:
        image = image.transpose( TURNS[ row[ 'Rotation_In_Degrees_Clockwise' ] ] )
    if row[ 'Mirror' ] == 'Horizontal':
        image = image.transpose( Image.Transpose.FLIP_LEFT_RIGHT )
    return image


def difference( first, second ):
    """The average difference of two pictures, in levels of 255; their sizes must agree."""
    if first.size != second.size:
        raise CopyProblem( 'the copy is %d x %d pixels as shown, and %d x %d were expected' % ( second.size + first.size ) )
    return max( ImageStat.Stat( ImageChops.difference( first, second ) ).mean )


def jpegtran( arguments, path ):
    result = subprocess.run( [ 'jpegtran', '-copy', 'none' ] + arguments + [ path ], capture_output = True )
    if result.returncode != 0:
        raise CopyProblem( 'jpegtran cannot read it: ' + ( result.stderr.decode( errors = 'replace' ).strip().splitlines() or [ '' ] )[ -1 ] )
    return result.stdout


def shown( path ):
    """( small picture as a viewer shows it, full size as shown, orientation tag, times it was taken )."""
    with Image.open( path ) as image:
        tag = image.getexif().get( 0x0112, 1 )
        inner = image.getexif().get_ifd( 0x8769 )
        times = [ str( inner.get( time_tag, '' ) ) for time_tag in TIME_TAGS ]
        size = image.size if tag < 5 else image.size[ : : -1 ]
        image.draft( 'RGB', ( SIZE_IN_PIXELS, SIZE_IN_PIXELS ) )
        small = ImageOps.exif_transpose( image ).convert( 'RGB' )
    return small, size, tag, times


def stored_values( path ):
    """The compressed picture of a PNG or TIFF as it is in the file, with what is needed to read it."""
    with open( path, 'rb' ) as input_file:
        content = input_file.read()
    if content[ : 4 ] == b'\x89PNG':
        parts, position = [], 8
        while position + 12 <= len( content ):
            length, kind = struct.unpack( '>I4s', content[ position : position + 8 ] )
            if kind in ( b'IHDR', b'PLTE', b'tRNS', b'IDAT' ):
                parts.append( content[ position + 8 : position + 8 + length ] )
            position += 12 + length
        return parts
    with warnings.catch_warnings(), Image.open( path ) as image:
        warnings.simplefilter( 'ignore' )
        tags = image.tag_v2
        starts, sizes = ( 273, 279 ) if 273 in tags else ( 324, 325 )
        return [ str( [ tags.get( number ) for number in ( 256, 257, 258, 259, 262, 277, 339 ) ] ) ] + [ content[ start : start + size ] for start, size in zip( tags[ starts ], tags[ sizes ] ) ]


def verify_values( source, copy, row ):
    """A PNG or TIFF: exactly the original's values, as shown."""
    if row[ 'Method' ].startswith( STORED_INSTEAD ) or row[ 'Turn' ] == 'none':
        if row[ 'Checksum' ] != row[ 'Prepared_Checksum' ] and stored_values( source ) != stored_values( copy ):
            raise CopyProblem( 'its compressed picture differs from the original\'s' )
    with warnings.catch_warnings(), Image.open( source ) as first, Image.open( copy ) as second:
        warnings.simplefilter( 'ignore' )
        original, prepared = turn( ImageOps.exif_transpose( first ), row ), ImageOps.exif_transpose( second )
        if original.mode != prepared.mode or original.size != prepared.size or original.tobytes() != prepared.tobytes():
            raise CopyProblem( 'its values are not exactly the original\'s, turned as the manifest says' )
        times = [ [ str( image.getexif().get_ifd( 0x8769 ).get( time_tag, '' ) ) for time_tag in TIME_TAGS ] for image in ( first, second ) ]
        if times[ 0 ] != times[ 1 ]:
            raise CopyProblem( 'the time it was taken was not kept' )
        return prepared.size, 0.0, 1


def verify_image( source, copy, row ):
    with open( source, 'rb' ) as input_file:
        start = input_file.read( 8 )
    if start == b'\x89PNG\r\n\x1a\n' or start[ : 4 ] in ( b'II*\0', b'MM\0*', b'II+\0', b'MM\0+' ):
        return verify_values( source, copy, row )
    stored_instead = row[ 'Method' ].startswith( STORED_INSTEAD )
    if row[ 'Turn' ] != 'none' and not stored_instead and jpegtran( TURNED_BACK[ row[ 'Turn' ] ], copy ) != jpegtran( [], source ):
        raise CopyProblem( 'turned back, its compressed picture differs from the original\'s' )
    if ( row[ 'Turn' ] == 'none' or stored_instead ) and row[ 'Checksum' ] != row[ 'Prepared_Checksum' ] and jpegtran( [], copy ) != jpegtran( [], source ):
        raise CopyProblem( 'its compressed picture differs from the original\'s' )
    original, _, _, times = shown( source )
    prepared, size, tag, prepared_times = shown( copy )
    if tag != 1 and row[ 'Checksum' ] != row[ 'Prepared_Checksum' ] and not stored_instead:
        raise CopyProblem( 'its orientation tag is ' + str( tag ) )
    largest = difference( turn( original, row ), prepared )
    if largest > LARGEST_DIFFERENCE:
        raise CopyProblem( 'it is not turned the right way (it differs from the original turned as the manifest says by %.1f of 255 levels)' % largest )
    if times != prepared_times:
        raise CopyProblem( 'the time it was taken was not kept' )
    return size, largest, 1


def probe( path, entries ):
    result = subprocess.run( [ 'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', entries, '-of', 'default=noprint_wrappers=1', path ], capture_output = True, text = True )
    if result.returncode != 0:
        raise CopyProblem( 'ffprobe cannot read it: ' + ( result.stderr.strip().splitlines() or [ '' ] )[ -1 ] )
    return dict( line.split( '=', 1 ) for line in result.stdout.splitlines() if '=' in line )


def stored_directions( path ):
    """Where a picture's right and its down go when it is shown, as ( right, down ) steps, read by ffprobe."""
    result = subprocess.run( [ 'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream_side_data=displaymatrix', '-of', 'json', path ], capture_output = True, text = True )
    streams = json.loads( result.stdout or '{}' ).get( 'streams' ) or [ {} ]
    for side_data in streams[ 0 ].get( 'side_data_list', [] ):
        if 'displaymatrix' in side_data:
            lines = [ [ int( value ) for value in line.split( ':' )[ 1 ].split() ] for line in side_data[ 'displaymatrix' ].strip().splitlines() ]
            return [ ( round( lines[ 0 ][ 0 ] / 65536 ), round( lines[ 0 ][ 1 ] / 65536 ) ), ( round( lines[ 1 ][ 0 ] / 65536 ), round( lines[ 1 ][ 1 ] / 65536 ) ) ]
    return [ ( 1, 0 ), ( 0, 1 ) ]


def turned_point( point, row ):
    right, down = point
    for _ in range( int( row[ 'Rotation_In_Degrees_Clockwise' ] ) // 90 ):
        right, down = -down, right
    return ( -right, down ) if row[ 'Mirror' ] == 'Horizontal' else ( right, down )


def frame( path, seconds ):
    """One frame as a player shows it (ffmpeg applies the turn stored in the file), small."""
    result = subprocess.run( [ 'ffmpeg', '-v', 'error', '-ss', '%.3f' % seconds, '-i', path, '-map', '0:v:0', '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-' ], capture_output = True )
    if result.returncode != 0 or not result.stdout:
        raise CopyProblem( 'its frame at %.1f seconds cannot be read' % seconds )
    with Image.open( io.BytesIO( result.stdout ) ) as image:
        return image.convert( 'RGB' )


def verify_video( source, copy, row ):
    first_difference = last_difference = None
    if os.path.getsize( source ) != os.path.getsize( copy ):
        raise CopyProblem( 'it has another size than the original' )
    with open( source, 'rb' ) as source_file, open( copy, 'rb' ) as copy_file:
        position = 0
        while True:
            source_block, copy_block = source_file.read( BLOCK ), copy_file.read( BLOCK )
            if not source_block:
                break
            if source_block != copy_block:
                for at, ( source_byte, copy_byte ) in enumerate( zip( source_block, copy_block ) ):
                    if source_byte != copy_byte:
                        first_difference = position + at if first_difference is None else first_difference
                        last_difference = position + at
            position += len( source_block )
    changed = 0 if first_difference is None else last_difference - first_difference + 1
    if changed > 36:
        raise CopyProblem( 'it differs from the original beyond the turn stored in its header (bytes %d to %d)' % ( first_difference, last_difference ) )
    before = probe( source, 'stream=width,height,nb_read_packets,duration' )
    after = probe( copy, 'stream=width,height,nb_read_packets,duration' )
    wanted = [ turned_point( point, row ) for point in stored_directions( source ) ]
    if stored_directions( copy ) != wanted:
        raise CopyProblem( 'the turn stored in it is another than the one wanted' )
    if before[ 'nb_read_packets' ] != after[ 'nb_read_packets' ]:
        raise CopyProblem( 'it has another number of frames than the original' )
    duration = float( after[ 'duration' ] )
    largest = 0.0
    for seconds in ( 0.0, duration / 2, duration * 0.95 ):
        original, prepared = turn( frame( source, seconds ), row ), frame( copy, seconds )
        size = prepared.size
        found = difference( original, prepared )
        largest = max( largest, found )
        if found > LARGEST_DIFFERENCE:
            raise CopyProblem( 'its frame at %.1f seconds is not turned the right way (it differs by %.1f of 255 levels)' % ( seconds, found ) )
    return size, largest, int( after[ 'nb_read_packets' ] )


def verify_file( project_root, prepared_folder, row ):
    source, copy = os.path.join( project_root, row[ 'Imported_Path' ] ), os.path.join( prepared_folder, row[ 'Prepared_Path' ] )
    try:
        if not os.path.isfile( copy ):
            raise CopyProblem( 'it is missing' )
        if checksum_of_file( copy ) != row[ 'Prepared_Checksum' ]:
            raise CopyProblem( 'its contents changed since it was made' )
        if row[ 'Method' ] == 'copied unchanged' and row[ 'Checksum' ] != row[ 'Prepared_Checksum' ]:
            raise CopyProblem( 'it should be the same as its original, and is not' )
        return row, ( verify_video if row[ 'Kind' ] == 'Video' else verify_image )( source, copy, row ), ''
    except ( CopyProblem, OSError, ValueError, SyntaxError, KeyError ) as problem:
        return row, None, str( problem ) or type( problem ).__name__


def stop_with( lines ):
    for line in lines:
        print( 'CRITICAL ERROR: ' + line, file = sys.stderr )
    sys.exit( 1 )


def main():
    parser = argparse.ArgumentParser( description = 'Verify every prepared copy, and write the table of the prepared datasets' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_manifest', required = True )
    parser.add_argument( '--input_files', required = True )
    parser.add_argument( '--input_prepared_files', required = True )
    parser.add_argument( '--input_prepared_folder', required = True )
    parser.add_argument( '--input_cores', type = int, required = True )
    parser.add_argument( '--output_table', required = True )
    parser.add_argument( '--output_verification', required = True )
    arguments = parser.parse_args()

    manifest_headers, manifest_rows = read_table( arguments.input_manifest )
    _, wanted = read_table( arguments.input_files )
    _, prepared = read_table( arguments.input_prepared_files )
    if [ row[ 'Identifier' ] for row in wanted ] != [ row[ 'Identifier' ] for row in prepared ]:
        stop_with( [ 'The files that were prepared are not the files to prepare.' ] )
    in_folder = sorted( os.path.relpath( os.path.join( folder, name ), arguments.input_prepared_folder )
                        for folder, _, names in os.walk( arguments.input_prepared_folder ) for name in names if name != SNAKEMAKE_TIMESTAMP )
    if in_folder != sorted( row[ 'Prepared_Path' ] for row in prepared ):
        stop_with( [ 'The prepared folder holds %d files, and %d were expected, or other names.' % ( len( in_folder ), len( prepared ) ) ] )

    results, problems = {}, []
    with concurrent.futures.ThreadPoolExecutor( max_workers = max( 1, arguments.input_cores ) ) as pool:
        for row, result, problem in pool.map( lambda row: verify_file( arguments.input_project_root, arguments.input_prepared_folder, row ), prepared ):
            if problem:
                problems.append( row[ 'Identifier' ] + ': ' + problem )
            else:
                results.setdefault( row[ 'Dataset_Identifier' ], [] ).append( ( row, result ) )
    if problems:
        stop_with( [ str( len( problems ) ) + ' of ' + str( len( prepared ) ) + ' copies are not as they should be:' ] + problems[ : 30 ] +
                   ( [ '... and ' + str( len( problems ) - 30 ) + ' more' ] if len( problems ) > 30 else [] ) )

    os.makedirs( os.path.dirname( arguments.output_table ) or '.', exist_ok = True )
    identifier_column = [ column_name( header ) for header in manifest_headers ].index( 'Identifier' )
    with open( arguments.input_manifest, 'r' ) as input_file:
        manifest_lines = { line.rstrip( '\n' ).split( '\t' )[ identifier_column ]: line.rstrip( '\n' ) for line in input_file.read().splitlines()[ 1 : ] if line.strip() }
    with open( arguments.output_table, 'w' ) as output_file, open( arguments.output_verification, 'w' ) as verification_file:
        output_file.write( '\t'.join( [
            'Dataset_Identifier (the image set, or the single file)', 'Dataset_Kind (Image_Set, Video or Image)',
            'Prepared_Path (a folder for an image set, relative to this table\'s prepared_datasets folder)', 'Number_Of_Images (in the prepared dataset: files, or frames of a video)',
            'First_Image (of the usable part, from the manifest; 1 if it was empty)', 'Last_Image (of the usable part, from the manifest; the last if it was empty)',
            'Number_Of_Usable_Images (first to last)', 'Width_In_Pixels_As_Shown (of the usable images, turned)', 'Height_In_Pixels_As_Shown (of the usable images, turned)' ] +
            [ 'Manifest_' + header.replace( PREFIXES[ 0 ], '' ).replace( PREFIXES[ 1 ], '' ) for header in manifest_headers ] ) + '\n' )
        verification_file.write( '\t'.join( [
            'Dataset_Identifier (the image set, or the single file)', 'Added_File_Name (the name the human knows)', 'Files (verified)', 'Copied_Unchanged (files the same as their originals)',
            'Turned (files whose picture or stored turn was changed, without loss)', 'Tag_Only (files whose orientation tag alone was set to 1)',
            'Stored_Instead (files whose turn or mirror is stored, not done: images that cannot be turned exactly, such as JPEGs of a size that is not a whole number of blocks, and mirrored videos; nothing is lost)',
            'Largest_Difference_In_Levels (average of the worst picture, of 255; rounding only)', 'Not_Like_The_Others (usable images of another size as shown)' ] ) + '\n' )
        for row in manifest_rows:
            identifier = row[ 'Identifier' ]
            entries = results[ identifier ]
            number = len( entries ) if row[ 'Kind' ] == 'Image_Set' else entries[ 0 ][ 1 ][ 2 ]
            first, last = int( row[ 'First_Image_To_Use' ] or 1 ), int( row[ 'Last_Image_To_Use' ] or number )
            if not 1 <= first <= last <= number:
                stop_with( [ row[ 'Added_File_Name' ] + ': the usable part (' + str( first ) + ' to ' + str( last ) + ') does not fit its ' + str( number ) + ' images.' ] )
            usable = [ result[ 0 ] for _, result in ( entries[ first - 1 : last ] if row[ 'Kind' ] == 'Image_Set' else entries ) ]
            common = max( set( usable ), key = usable.count )
            others = sum( 1 for size in usable if size != common )
            path = identifier + '-prepared' if row[ 'Kind' ] == 'Image_Set' else entries[ 0 ][ 0 ][ 'Prepared_Path' ]
            output_file.write( '\t'.join( [ identifier, row[ 'Kind' ], path, str( number ), str( first ), str( last ), str( last - first + 1 ), str( common[ 0 ] ), str( common[ 1 ] ) ] ) + '\t' + manifest_lines[ identifier ] + '\n' )
            methods = [ entry[ 'Method' ] for entry, _ in entries ]
            unchanged = methods.count( 'copied unchanged' )
            tag_only = sum( 1 for method in methods if re.match( r'copied; orientation tag', method ) )
            stored_instead = sum( 1 for entry, _ in entries if entry[ 'Method' ].startswith( STORED_INSTEAD ) or entry[ 'Turn' ].endswith( '_then_mirror' ) )
            verification_file.write( '\t'.join( [ identifier, row[ 'Added_File_Name' ], str( len( entries ) ), str( unchanged ), str( len( entries ) - unchanged - tag_only - stored_instead ), str( tag_only ), str( stored_instead ),
                                                  '%.2f' % max( result[ 1 ] for _, result in entries ), str( others ) ] ) + '\n' )
            if stored_instead:
                print( 'For the human to know: ' + row[ 'Added_File_Name' ] + ': ' + str( stored_instead ) + ( ' of its files have' if row[ 'Kind' ] == 'Image_Set' else ' file has' ) + ' the ' + ( 'mirror stored in the header' if row[ 'Kind' ] == 'Video' else 'turn stored in the orientation tag (they cannot be turned exactly: ' + '; '.join( sorted( { entry[ 'Method' ].split( '): ', 1 )[ 1 ] for entry, _ in entries if '): ' in entry[ 'Method' ] } ) )[ : 200 ] + ')' ) +
                       '. Nothing is lost, and CABBAGE reads it right; another program must apply the stored turn.' )
            if others:
                print( 'Worth a look: ' + row[ 'Added_File_Name' ] + ': ' + str( others ) + ' of its usable images have another size as shown than the rest.' )
    print( 'Verified ' + str( len( prepared ) ) + ' copies of ' + str( len( manifest_rows ) ) + ' datasets: nothing lost, all turned the right way' )


if __name__ == '__main__':
    main()
