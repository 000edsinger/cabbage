#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: make one copy of every file of every dataset, turned for good as the manifest says, without any loss
# Human: Eric Edsinger
# 2026-11-24: odd-size JPEGs and mirrored videos, without loss; PNG and TIFF images (Eric).

"""
CABBAGE phase 1, step 4, script 003: make the prepared copies

For non-programmers: every dataset of the verified manifest is copied, turned the way the manifest says, so that every later
phase sees it the same way up with no turning of its own. Nothing is lost: no picture is ever compressed again. The
originals are only read, and nothing is cut: every image of a set is copied, whatever the usable part is.

- A JPEG image: its blocks of compressed picture are rearranged exactly (jpegtran, -perfect). The turn stored in the file
  (its EXIF orientation tag) is taken into account, then set to 1, "as it is". Where the two turns cancel out, only the tag changes.
- A JPEG whose size is not a whole number of blocks can't be rearranged exactly. Its picture stays as it is, and the turn is
  stored in its orientation tag instead (Eric, 2026-11-24: fixed automatically, with nothing lost, and the human is told).
- A PNG or TIFF image: its values are read, turned and written again without loss (Eric, 2026-11-24), in the same kind of
  values. Every other part of a PNG is kept as it was, and the tags of a TIFF. The result is read again and must hold exactly
  the same values. Where that can't be done here (for example a TIFF compressed with loss, or colors of more than 8 bits), the
  file stays as it is and the turn is stored in its orientation tag instead.
- A video (MOV, MP4, M4V): the file is copied byte for byte, and only the turn stored in its header is changed (36 bytes of
  the video track's header). The frames are untouched; players and ffmpeg turn them when they show them. A mirror is stored
  there too (Eric, 2026-11-24: the human is told). CABBAGE reads it right; some players may not.
- Anything that needs no turn is copied byte for byte.

The contents of every original are compared with the checksum of the map first. If a file cannot be prepared without loss, the
script lists every such file and stops, and leaves nothing behind.

Names: the identifier of the original, then -prepared, for example cabbage_outside_data_0000000391-prepared.MOV. The images
of a set are in a folder of their own.

Usage (normally called by the Snakefile):
    python3 003-python-prepare_copies.py --input_project_root ../../../.. --input_files output/2-output/2-files_to_prepare.tsv --input_cores 8 \
        --output_folder output/3-output/3-<manifest identifier>-prepared_datasets --output_table output/3-output/3-<manifest identifier>-prepared_files.tsv
"""

import argparse
import concurrent.futures
import hashlib
import io
import os
import shutil
import struct
import subprocess
import sys
import warnings
import zlib

from PIL import Image, TiffImagePlugin

Image.MAX_IMAGE_PIXELS = None   # large microscope images are the human's own data
BLOCK = 4 * 1048576
STORED_INSTEAD = 'turn stored in the orientation tag'   # in the method of an image that could not be turned exactly; script 004 looks for it


class FileProblem( Exception ):
    """Something wrong with one file, in the human's terms."""


# --- Turns: the eight ways a picture can be turned and mirrored, worked out on a picture of six numbers -----------------------

def mirrored( picture ):
    return [ row[ : : -1 ] for row in picture ]


def upside_down( picture ):
    return picture[ : : -1 ]


def transposed( picture ):
    return [ list( column ) for column in zip( *picture ) ]


def turned_clockwise( picture, degrees ):
    for _ in range( degrees // 90 ):
        picture = mirrored( transposed( picture ) )
    return picture


ORIENTATION_TAGS = {   # what a viewer does with each EXIF orientation tag
    1: lambda picture: picture,
    2: mirrored,
    3: lambda picture: turned_clockwise( picture, 180 ),
    4: upside_down,
    5: transposed,
    6: lambda picture: turned_clockwise( picture, 90 ),
    7: lambda picture: turned_clockwise( transposed( picture ), 180 ),
    8: lambda picture: turned_clockwise( picture, 270 ),
}
JPEGTRAN_TURNS = {   # name: ( jpegtran's arguments, what it does )
    'none': ( [], lambda picture: picture ),
    'rotate_90': ( [ '-rotate', '90' ], lambda picture: turned_clockwise( picture, 90 ) ),
    'rotate_180': ( [ '-rotate', '180' ], lambda picture: turned_clockwise( picture, 180 ) ),
    'rotate_270': ( [ '-rotate', '270' ], lambda picture: turned_clockwise( picture, 270 ) ),
    'flip_horizontal': ( [ '-flip', 'horizontal' ], mirrored ),
    'flip_vertical': ( [ '-flip', 'vertical' ], upside_down ),
    'transpose': ( [ '-transpose' ], transposed ),
    'transverse': ( [ '-transverse' ], lambda picture: turned_clockwise( transposed( picture ), 180 ) ),
}


TAG_OF_TURN = { 'none': 1, 'flip_horizontal': 2, 'rotate_180': 3, 'flip_vertical': 4, 'transpose': 5, 'rotate_90': 6, 'transverse': 7, 'rotate_270': 8 }   # the orientation tag with which a viewer does this turn


def turn_needed( orientation_tag, rotation, mirror ):
    """The one turn that does the stored turn, then the manifest's rotation, then its mirror."""
    picture = [ [ 1, 2, 3 ], [ 4, 5, 6 ] ]
    wanted = turned_clockwise( ORIENTATION_TAGS[ orientation_tag ]( picture ), rotation )
    if mirror == 'Horizontal':
        wanted = mirrored( wanted )
    return next( name for name, ( _, function ) in JPEGTRAN_TURNS.items() if function( picture ) == wanted )


# --- JPEG images ------------------------------------------------------------------------------------------------------------

def orientation_tag_of( content ):
    """( position of the two bytes of the EXIF orientation tag, byte order, value ) of a JPEG's contents, or None."""
    position = 2
    while position + 4 <= len( content ) and content[ position ] == 0xFF:
        marker, length = content[ position + 1 ], struct.unpack( '>H', content[ position + 2 : position + 4 ] )[ 0 ]
        if marker == 0xDA:
            return None
        if marker == 0xE1 and content[ position + 4 : position + 10 ] == b'Exif\0\0':
            start = position + 10
            order = { b'II': '<', b'MM': '>' }.get( content[ start : start + 2 ] )
            if order is None:
                return None
            folder = start + struct.unpack( order + 'I', content[ start + 4 : start + 8 ] )[ 0 ]
            for entry in range( struct.unpack( order + 'H', content[ folder : folder + 2 ] )[ 0 ] ):
                at = folder + 2 + 12 * entry
                tag, value_type, count = struct.unpack( order + 'HHI', content[ at : at + 8 ] )
                if tag == 0x0112 and value_type == 3 and count == 1:
                    return at + 8, order, struct.unpack( order + 'H', content[ at + 8 : at + 10 ] )[ 0 ]
            return None
        position += 2 + length
    return None


def store_turn_in_tag( source, content, tag, value, target ):
    """The same picture with another orientation tag: two bytes of a JPEG changed, or exiftool changes or adds the tag."""
    if tag:
        at, order, _ = tag
        with open( target, 'wb' ) as output_file:
            output_file.write( content[ : at ] + struct.pack( order + 'H', value ) + content[ at + 2 : ] )
        return
    if os.path.exists( target ):   # exiftool does not write over a file
        os.remove( target )
    result = subprocess.run( [ 'exiftool', '-q', '-n', '-Orientation=' + str( value ), '-o', target, source ], capture_output = True, text = True )
    if result.returncode != 0 or not os.path.isfile( target ):
        raise FileProblem( 'the turn cannot be stored in its orientation tag (' + ( result.stderr.strip().splitlines() or [ 'exiftool failed' ] )[ -1 ] + ')' )


def prepare_jpeg( source, content, target, rotation, mirror ):
    tag = orientation_tag_of( content )
    if tag and tag[ 2 ] not in ORIENTATION_TAGS:
        raise FileProblem( 'its orientation tag is ' + str( tag[ 2 ] ) + ', not 1 to 8' )
    turn = turn_needed( tag[ 2 ] if tag else 1, rotation, mirror )
    if turn != 'none':
        result = subprocess.run( [ 'jpegtran', '-copy', 'all', '-perfect' ] + JPEGTRAN_TURNS[ turn ][ 0 ] + [ source ], capture_output = True )
        if result.returncode != 0 and b'not perfect' in result.stderr:
            store_turn_in_tag( source, content, tag, TAG_OF_TURN[ turn ], target )
            return turn, STORED_INSTEAD + ' (' + ( str( tag[ 2 ] ) if tag else 'none' ) + ' to ' + str( TAG_OF_TURN[ turn ] ) + '): its size is not a whole number of blocks'
        if result.returncode != 0:
            raise FileProblem( 'it cannot be turned without loss (' + ( result.stderr.decode( errors = 'replace' ).strip().splitlines() or [ 'jpegtran failed' ] )[ -1 ] + ')' )
        content = result.stdout
    new_tag = orientation_tag_of( content )
    tag_changed = bool( new_tag and new_tag[ 2 ] != 1 )
    if tag_changed:
        at, order, _ = new_tag
        content = content[ : at ] + struct.pack( order + 'H', 1 ) + content[ at + 2 : ]
    with open( target, 'wb' ) as output_file:
        output_file.write( content )
    method = 'copied unchanged' if turn == 'none' and not tag_changed else 'jpegtran -perfect' if turn != 'none' else 'copied'
    return turn, method + ( '; orientation tag ' + str( tag[ 2 ] ) + ' set to 1' if tag_changed else '' )


# --- PNG and TIFF images ------------------------------------------------------------------------------------------------------

PILLOW_TURNS = { 'flip_horizontal': Image.Transpose.FLIP_LEFT_RIGHT, 'rotate_180': Image.Transpose.ROTATE_180, 'flip_vertical': Image.Transpose.FLIP_TOP_BOTTOM, 'transpose': Image.Transpose.TRANSPOSE,
                 'rotate_90': Image.Transpose.ROTATE_270, 'transverse': Image.Transpose.TRANSVERSE, 'rotate_270': Image.Transpose.ROTATE_90 }   # Pillow turns counterclockwise
SIDEWAYS = ( 'rotate_90', 'rotate_270', 'transpose', 'transverse' )
TIFF_LOSSLESS = ( 'raw', 'tiff_lzw', 'tiff_deflate', 'tiff_adobe_deflate', 'packbits', 'lzma', 'zstd', 'group3', 'group4' )
TIFF_OWN_TAGS = ( 254, 255, 256, 257, 258, 259, 262, 266, 273, 274, 277, 278, 279, 282, 283, 284, 317, 322, 323, 324, 325, 338, 339, 320 )   # of the way the values are stored, written anew; and the resolutions, which change places


class NotExactly( Exception ):
    """An image that cannot be turned exactly here: its turn is stored instead."""


def png_chunks( content ):
    """The parts of a PNG: [ ( type, data ) ]."""
    chunks, position = [], 8
    while position + 12 <= len( content ):
        length, kind = struct.unpack( '>I4s', content[ position : position + 8 ] )
        chunks.append( ( kind, content[ position + 8 : position + 8 + length ] ) )
        position += 12 + length
    return chunks


def png_of( chunks ):
    return b'\x89PNG\r\n\x1a\n' + b''.join( struct.pack( '>I', len( data ) ) + kind + data + struct.pack( '>I', zlib.crc32( kind + data ) ) for kind, data in chunks )


def turned_png( content, turn ):
    """The PNG with its values turned, and every other part as it was."""
    chunks = png_chunks( content )
    kinds = [ kind for kind, _ in chunks ]
    if b'acTL' in kinds:
        raise NotExactly( 'it is animated' )
    with Image.open( io.BytesIO( content ) ) as image:
        image.load()
        turned = image.transpose( PILLOW_TURNS[ turn ] )
        values, mode, transparency = turned.tobytes(), turned.mode, image.info.get( 'transparency' )
    written = io.BytesIO()
    turned.info.clear()
    turned.save( written, 'PNG' )
    new = png_chunks( written.getvalue() )
    old_header, new_header = chunks[ 0 ][ 1 ], new[ 0 ][ 1 ]
    if old_header[ 8 : 10 ] != new_header[ 8 : 10 ]:   # bits per value, and the kind of values
        raise NotExactly( 'its kind of values (%d bits, kind %d) cannot be written the same here' % ( old_header[ 8 ], old_header[ 9 ] ) )
    result, placed = [], False
    for kind, data in chunks:
        if kind == b'IHDR':
            result.append( ( kind, new_header ) )
        elif kind == b'IDAT':
            if not placed:
                result += [ chunk for chunk in new if chunk[ 0 ] == b'IDAT' ]
            placed = True
        elif kind == b'pHYs' and turn in SIDEWAYS:
            result.append( ( kind, data[ 4 : 8 ] + data[ : 4 ] + data[ 8 : ] ) )
        elif kind == b'eXIf':
            result.append( ( kind, with_orientation_1( data ) ) )
        else:
            result.append( ( kind, data ) )
    output = png_of( result )
    with Image.open( io.BytesIO( output ) ) as image:
        image.load()
        if image.mode != mode or image.tobytes() != values or image.info.get( 'transparency' ) != transparency:
            raise NotExactly( 'its values are not the same when read again' )
    return output


def with_orientation_1( exif ):
    """EXIF data whose orientation tag, if there is one, is 1."""
    order = { b'II': '<', b'MM': '>' }.get( exif[ : 2 ] )
    if order is None:
        return exif
    folder = struct.unpack( order + 'I', exif[ 4 : 8 ] )[ 0 ]
    for entry in range( struct.unpack( order + 'H', exif[ folder : folder + 2 ] )[ 0 ] ):
        at = folder + 2 + 12 * entry
        if struct.unpack( order + 'HHI', exif[ at : at + 8 ] ) == ( 0x0112, 3, 1 ):
            return exif[ : at + 8 ] + struct.pack( order + 'H', 1 ) + exif[ at + 10 : ]
    return exif


def turned_tiff( content, turn ):
    """The TIFF with its values turned, in the same kind of values and compression, with its tags."""
    with warnings.catch_warnings(), Image.open( io.BytesIO( content ) ) as image:
        warnings.simplefilter( 'ignore' )
        if getattr( image, 'n_frames', 1 ) != 1:
            raise FileProblem( 'it has ' + str( image.n_frames ) + ' pages; only a TIFF with one can be turned here' )
        tags = image.tag_v2
        compression, stored_as = image.info.get( 'compression', 'raw' ), ( tags.get( 258 ), tags.get( 339 ), tags.get( 277 ) )
        if compression not in TIFF_LOSSLESS:
            raise NotExactly( 'its compression (' + str( compression ) + ') loses something each time' )
        stored_tag = tags.get( 274, 1 )
        kept = TiffImagePlugin.ImageFileDirectory_v2()
        for number, value in tags.items():
            if number not in TIFF_OWN_TAGS and number not in ( 34665, 34853, 40965 ):   # folders inside (EXIF, GPS): below
                kept.tagtype[ number ] = tags.tagtype[ number ]
                kept[ number ] = value
        inside = any( number in tags for number in ( 34665, 34853, 40965 ) )
        resolution = ( tags.get( 282 ), tags.get( 283 ) )
        image.load()   # Pillow turns a TIFF as its tag says: turned back first, so that this is the picture as stored
        back = { 2: 'flip_horizontal', 3: 'rotate_180', 4: 'flip_vertical', 5: 'transpose', 6: 'rotate_270', 7: 'transverse', 8: 'rotate_90' }.get( stored_tag )
        stored = image.transpose( PILLOW_TURNS[ back ] ) if back else image
        turned = stored.transpose( PILLOW_TURNS[ turn ] )
        turned.info = {}
        if inside:
            raise NotExactly( 'it holds EXIF or location data, which would not be kept' )
        if None not in resolution:
            kept[ 282 ], kept[ 283 ] = resolution[ : : -1 ] if turn in SIDEWAYS else resolution
        written = io.BytesIO()
        try:
            turned.save( written, 'TIFF', compression = None if compression == 'raw' else compression, tiffinfo = kept, big_tiff = content[ 2 : 4 ] in ( b'\x2b\x00', b'\x00\x2b' ) )
        except ( OSError, ValueError, KeyError, TypeError, RuntimeError, struct.error ) as problem:
            raise NotExactly( 'it cannot be written here: ' + str( problem ) )
    output = written.getvalue()
    with warnings.catch_warnings(), Image.open( io.BytesIO( output ) ) as image:
        warnings.simplefilter( 'ignore' )
        new = image.tag_v2
        if ( new.get( 258 ), new.get( 339, stored_as[ 1 ] ), new.get( 277 ) ) != stored_as or image.info.get( 'compression', 'raw' ) != compression:
            raise NotExactly( 'its kind of values cannot be written the same here' )
        lost = [ number for number in kept if number not in new ]
        image.load()
        if lost or image.mode != turned.mode or image.tobytes() != turned.tobytes():
            raise NotExactly( 'its values or tags are not the same when read again' )
    return output


def prepare_png_or_tiff( source, content, target, rotation, mirror, is_png ):
    with warnings.catch_warnings(), Image.open( io.BytesIO( content ) ) as image:
        warnings.simplefilter( 'ignore' )
        stored_tag = image.getexif().get( 0x0112, 1 ) if is_png else image.tag_v2.get( 274, 1 )
        if not is_png and getattr( image, 'n_frames', 1 ) != 1 and ( rotation or mirror == 'Horizontal' ):
            raise FileProblem( 'it has ' + str( image.n_frames ) + ' pages; only a TIFF with one can be turned here' )
    if stored_tag not in ORIENTATION_TAGS:
        raise FileProblem( 'its orientation tag is ' + str( stored_tag ) + ', not 1 to 8' )
    turn = turn_needed( stored_tag, rotation, mirror )
    if turn == 'none' and stored_tag == 1:
        with open( target, 'wb' ) as output_file:
            output_file.write( content )
        return 'none', 'copied unchanged'
    if turn == 'none':
        store_turn_in_tag( source, content, None, 1, target )
        return 'none', 'copied; orientation tag ' + str( stored_tag ) + ' set to 1'
    try:
        output = turned_png( content, turn ) if is_png else turned_tiff( content, turn )
    except NotExactly as reason:
        store_turn_in_tag( source, content, None, TAG_OF_TURN[ turn ], target )
        return turn, STORED_INSTEAD + ' (' + str( stored_tag ) + ' to ' + str( TAG_OF_TURN[ turn ] ) + '): ' + str( reason )
    with open( target, 'wb' ) as output_file:
        output_file.write( output )
    return turn, ( 'PNG' if is_png else 'TIFF' ) + ' written again without loss' + ( '; orientation tag ' + str( stored_tag ) + ' set to 1' if stored_tag != 1 else '' )


def prepare_image( source, target, rotation, mirror ):
    """Return what was done: ( turn, method )."""
    with open( source, 'rb' ) as input_file:
        content = input_file.read()
    if content[ : 2 ] == b'\xff\xd8':
        return prepare_jpeg( source, content, target, rotation, mirror )
    is_png = content[ : 8 ] == b'\x89PNG\r\n\x1a\n'
    if is_png or content[ : 4 ] in ( b'II*\0', b'MM\0*', b'II+\0', b'MM\0+' ):
        return prepare_png_or_tiff( source, content, target, rotation, mirror, is_png )
    if rotation or mirror == 'Horizontal':
        raise FileProblem( 'it is not a JPEG, PNG or TIFF, so it cannot be turned without loss' )
    with open( target, 'wb' ) as output_file:
        output_file.write( content )
    return 'none', 'copied unchanged'


# --- Videos -----------------------------------------------------------------------------------------------------------------

def boxes( input_file, start, end ):
    """The boxes (parts) of a MOV or MP4 file between two positions: ( type, start, start of its contents, end )."""
    position = start
    while position + 8 <= end:
        input_file.seek( position )
        size, box_type = struct.unpack( '>I4s', input_file.read( 8 ) )
        header = 8
        if size == 1:
            size, header = struct.unpack( '>Q', input_file.read( 8 ) )[ 0 ], 16
        elif size == 0:
            size = end - position
        if size < header or position + size > end:
            raise FileProblem( 'its parts cannot be read (' + box_type.decode( 'latin-1' ) + ')' )
        yield box_type, position, position + header, position + size
        position += size


def find_box( input_file, start, end, box_type ):
    return next( ( box for box in boxes( input_file, start, end ) if box[ 0 ] == box_type ), None )


def stored_turn( input_file, size ):
    """( position of the 36 bytes of the video track's matrix, its turn and mirror ( a, b, c, d ), width, height before the turn )."""
    movie = find_box( input_file, 0, size, b'moov' )
    if movie is None:
        raise FileProblem( 'it has no movie header (moov)' )
    found = []
    for track in [ box for box in boxes( input_file, movie[ 2 ], movie[ 3 ] ) if box[ 0 ] == b'trak' ]:
        header = find_box( input_file, track[ 2 ], track[ 3 ], b'tkhd' )
        media = find_box( input_file, track[ 2 ], track[ 3 ], b'mdia' )
        handler = find_box( input_file, media[ 2 ], media[ 3 ], b'hdlr' ) if media else None
        if header and handler:
            input_file.seek( handler[ 2 ] + 8 )
            if input_file.read( 4 ) == b'vide':
                found.append( header )
    if len( found ) != 1:
        raise FileProblem( 'it has ' + str( len( found ) ) + ' video tracks; only a video with one can be turned here' )
    contents = found[ 0 ][ 2 ]
    input_file.seek( contents )
    version = input_file.read( 1 )[ 0 ]
    matrix_at = contents + ( 52 if version == 1 else 40 )
    input_file.seek( matrix_at )
    a, b, _, c, d, _, _, _, _ = struct.unpack( '>9i', input_file.read( 36 ) )
    width, height = struct.unpack( '>II', input_file.read( 8 ) )
    stored = tuple( value / ( 1 << 16 ) for value in ( a, b, c, d ) )
    if stored not in VIDEO_TURNS.values() and stored not in [ after( turn, VIDEO_MIRROR ) for turn in VIDEO_TURNS.values() ]:
        raise FileProblem( 'the turn stored in it is not 0, 90, 180 or 270 degrees, mirrored or not' )
    return matrix_at, tuple( int( value ) for value in stored ), width, height


# A video's turn is two directions, ( a, b, c, d ): where its right goes ( a, b ), and where its down goes ( c, d )
VIDEO_TURNS = { 0: ( 1, 0, 0, 1 ), 90: ( 0, 1, -1, 0 ), 180: ( -1, 0, 0, -1 ), 270: ( 0, -1, 1, 0 ) }   # degrees clockwise
VIDEO_MIRROR = ( -1, 0, 0, 1 )


def after( first, second ):
    """The turn that does the first, then the second."""
    a, b, c, d = first
    e, f, g, h = second
    return ( a * e + b * g, a * f + b * h, c * e + d * g, c * f + d * h )


def matrix_of( turn, width, height ):
    """The 36 bytes: the turn, and the shift that puts the turned picture's corner back at 0, 0."""
    a, b, c, d = turn
    x = -min( 0, a * width, c * height, a * width + c * height )
    y = -min( 0, b * width, d * height, b * width + d * height )
    one, last = 1 << 16, 1 << 30
    return struct.pack( '>9i', a * one, b * one, 0, c * one, d * one, 0, x, y, last )


def in_words( turn ):
    for degrees, plain in VIDEO_TURNS.items():
        if turn == plain:
            return str( degrees ) + ' degrees clockwise'
        if turn == after( plain, VIDEO_MIRROR ):
            return str( degrees ) + ' degrees clockwise, mirrored'


def prepare_video( source, target, rotation, mirror = 'None' ):
    if rotation == 0 and mirror != 'Horizontal':
        shutil.copyfile( source, target )
        return 'none', 'copied unchanged'
    with open( source, 'rb' ) as input_file:
        matrix_at, stored, width, height = stored_turn( input_file, os.path.getsize( source ) )
    total = after( stored, VIDEO_TURNS[ rotation ] )
    if mirror == 'Horizontal':
        total = after( total, VIDEO_MIRROR )
    shutil.copyfile( source, target )
    with open( target, 'r+b' ) as output_file:
        output_file.seek( matrix_at )
        output_file.write( matrix_of( total, width, height ) )
    return ( 'rotate_' + str( rotation ) if rotation else 'none' ) + ( '_then_mirror' if mirror == 'Horizontal' else '' ), 'turn stored in the header: ' + in_words( stored ) + ' to ' + in_words( total )


# --- One file ---------------------------------------------------------------------------------------------------------------

def checksum_of_file( path ):
    digest = hashlib.sha256()
    with open( path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( BLOCK ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def prepare_file( project_root, output_folder, row ):
    source = os.path.join( project_root, row[ 'Imported_Path' ] )
    name = row[ 'Identifier' ] + '-prepared' + os.path.splitext( source )[ 1 ]
    relative_path = os.path.join( row[ 'Dataset_Identifier' ] + '-prepared', name ) if row[ 'Kind' ] == 'Image_Set' else name
    target = os.path.join( output_folder, relative_path )
    try:
        if checksum_of_file( source ) != row[ 'Checksum' ]:
            raise FileProblem( 'its contents differ from the checksum of the map: the original has changed or is damaged' )
        if row[ 'Kind' ] == 'Video':
            turn, method = prepare_video( source, target, int( row[ 'Rotation_In_Degrees_Clockwise' ] ), row[ 'Mirror' ] )
        else:
            turn, method = prepare_image( source, target, int( row[ 'Rotation_In_Degrees_Clockwise' ] ), row[ 'Mirror' ] )
    except ( FileProblem, OSError, struct.error, IndexError ) as problem:
        return row, None, str( problem ) or type( problem ).__name__
    return row, [ row[ 'Dataset_Identifier' ], row[ 'Kind' ], row[ 'Identifier' ], row[ 'Imported_Path' ], row[ 'Checksum' ], row[ 'Rotation_In_Degrees_Clockwise' ], row[ 'Mirror' ],
                  relative_path, turn, method, str( os.path.getsize( target ) ), checksum_of_file( target ) ], ''


def main():
    parser = argparse.ArgumentParser( description = 'Make the prepared copies, turned for good, without loss' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_files', required = True )
    parser.add_argument( '--input_cores', type = int, required = True )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_table', required = True )
    arguments = parser.parse_args()

    with open( arguments.input_files, 'r' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        rows = [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]
    if os.path.exists( arguments.output_folder ):
        shutil.rmtree( arguments.output_folder )
    os.makedirs( arguments.output_folder )
    for row in rows:
        if row[ 'Kind' ] == 'Image_Set':
            os.makedirs( os.path.join( arguments.output_folder, row[ 'Dataset_Identifier' ] + '-prepared' ), exist_ok = True )

    done, problems = [], []
    with concurrent.futures.ThreadPoolExecutor( max_workers = max( 1, arguments.input_cores ) ) as pool:
        for row, output_row, problem in pool.map( lambda row: prepare_file( arguments.input_project_root, arguments.output_folder, row ), rows ):
            if problem:
                problems.append( row[ 'Identifier' ] + ': ' + problem )
            else:
                done.append( output_row )
    if problems:
        shutil.rmtree( arguments.output_folder )
        for line in [ str( len( problems ) ) + ' of ' + str( len( rows ) ) + ' files could not be prepared; nothing was kept. For the human to decide:' ] + problems[ : 30 ] + (
                [ '... and ' + str( len( problems ) - 30 ) + ' more' ] if len( problems ) > 30 else [] ):
            print( 'CRITICAL ERROR: ' + line, file = sys.stderr )
        sys.exit( 1 )

    with open( arguments.output_table, 'w' ) as output_file:
        output_file.write( '\t'.join( [
            'Dataset_Identifier (the image set, or the single file)', 'Kind (Image_Set, Video or Image)', 'Identifier (of the original file)',
            'Imported_Path (of the original, relative to the project root)', 'Checksum (SHA-256 of the original)', 'Rotation_In_Degrees_Clockwise (from the manifest)', 'Mirror (from the manifest)',
            'Prepared_Path (of the copy, relative to the prepared_datasets folder)', 'Turn (what was done to the picture as stored, the orientation tag included)', 'Method (how the copy was made)',
            'Prepared_Size_In_Bytes (of the copy)', 'Prepared_Checksum (SHA-256 of the copy)' ] ) + '\n' )
        for output_row in done:
            output_file.write( '\t'.join( output_row ) + '\n' )
    print( 'Prepared ' + str( len( done ) ) + ' files of ' + str( len( { row[ 'Dataset_Identifier' ] for row in rows } ) ) + ' datasets in ' + arguments.output_folder )


if __name__ == '__main__':
    main()
