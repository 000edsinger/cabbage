#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: tests of CABBAGE phase 1 step 4's scripts 003 (prepare the copies) and 004 (verify them) on made-up images and videos: every turn, what cannot be turned, and that the verification catches damage
# Human: Eric Edsinger
#
# Usage (called by RUN-test_step_04-prepare_datasets.sh):
#     python3 check_step_04_copies.py <scratch folder> <003 script> <004 script>

import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageOps, PngImagePlugin, TiffImagePlugin

scratch, script_003, script_004 = sys.argv[ 1 : ]
passed = failed = 0


def load( name, path ):
    specification = importlib.util.spec_from_file_location( name, path )
    module = importlib.util.module_from_spec( specification )
    specification.loader.exec_module( module )
    return module


def check( description, condition ):
    global passed, failed
    print( ( '  ASSERT ok: ' if condition else '  ASSERT FAILED: ' ) + description )
    passed, failed = passed + bool( condition ), failed + ( not condition )


prepare, verify = load( 'prepare', script_003 ), load( 'verify', script_004 )
work = os.path.join( scratch, 'copies_check' )
os.makedirs( work )
CLOCKWISE = { 90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90 }


def four_corners( size = ( 96, 64 ) ):
    """Red, green, blue and yellow corners: each of the eight ways round looks different."""
    image = Image.new( 'RGB', size, 'gray' )
    half = ( size[ 0 ] // 2, size[ 1 ] // 2 )
    for color, at in ( ( 'red', ( 0, 0 ) ), ( 'green', ( half[ 0 ], 0 ) ), ( 'blue', ( 0, half[ 1 ] ) ), ( 'yellow', half ) ):
        image.paste( color, at + ( at[ 0 ] + half[ 0 ], at[ 1 ] + half[ 1 ] ) )
    return image


def jpeg( name, tag = None, size = ( 96, 64 ), **options ):
    path = os.path.join( work, name )
    image = four_corners( size )
    exif = image.getexif()
    if tag:
        exif[ 0x0112 ] = tag
    inner = exif.get_ifd( 0x8769 )
    inner[ 36867 ], inner[ 37521 ], inner[ 36881 ] = '2025:08:21 11:04:44', '843', '-07:00'
    image.save( path, 'JPEG', exif = exif, quality = 90, **options )
    return path


def row_of( source, copy, kind, rotation, mirror, turn, method ):
    return { 'Kind': kind, 'Rotation_In_Degrees_Clockwise': str( rotation ), 'Mirror': mirror, 'Turn': turn, 'Method': method,
             'Checksum': prepare.checksum_of_file( source ), 'Prepared_Checksum': prepare.checksum_of_file( copy ) }


def refuses( function, *arguments ):
    try:
        function( *arguments )
    except ( prepare.FileProblem, verify.CopyProblem ) as problem:
        return str( problem )
    return ''


print( '== Images: every stored turn, with every rotation and mirror' )
for tag in ( None, 1, 2, 3, 4, 5, 6, 7, 8 ):
    source = jpeg( 'tag_' + str( tag ) + '.jpg', tag )
    right = verified = kept = True
    for rotation in ( 0, 90, 180, 270 ):
        for mirror in ( 'None', 'Horizontal' ):
            copy = os.path.join( work, 'copy.jpg' )
            turn, method = prepare.prepare_image( source, copy, rotation, mirror )
            with Image.open( source ) as image:
                expected = ImageOps.exif_transpose( image ).convert( 'RGB' )
            if rotation:
                expected = expected.transpose( CLOCKWISE[ rotation ] )
            if mirror == 'Horizontal':
                expected = expected.transpose( Image.Transpose.FLIP_LEFT_RIGHT )
            with Image.open( copy ) as image:
                found, new_tag = image.convert( 'RGB' ), image.getexif().get( 0x0112, 1 )
            quarter = ( expected.size[ 0 ] // 4, expected.size[ 1 ] // 4 )
            points = [ quarter, ( 3 * quarter[ 0 ], quarter[ 1 ] ), ( quarter[ 0 ], 3 * quarter[ 1 ] ), ( 3 * quarter[ 0 ], 3 * quarter[ 1 ] ) ]
            right = right and new_tag == 1 and found.size == expected.size and all( max( abs( a - b ) for a, b in zip( found.getpixel( point ), expected.getpixel( point ) ) ) <= 12 for point in points )
            verified = verified and not refuses( verify.verify_image, source, copy, row_of( source, copy, 'Image', rotation, mirror, turn, method ) )
            with Image.open( copy ) as image:
                kept = kept and image.getexif().get_ifd( 0x8769 ).get( 37521 ) == '843'
    check( 'tag ' + str( tag ) + ': right way round, tag 1 or none, in all 8 combinations', right )
    check( '  each is verified, and keeps the time it was taken', verified and kept )
source, copy = jpeg( 'as_17.17.53.jpg', 8 ), os.path.join( work, 'copy.jpg' )
turn, method = prepare.prepare_image( source, copy, 90, 'None' )
with open( source, 'rb' ) as first, open( copy, 'rb' ) as second:
    differing = sum( a != b for a, b in zip( first.read(), second.read() ) )
check( 'tag 8 and 90 clockwise (as 17.17.53): the picture stays as stored, and only the tag changes', turn == 'none' and 'tag 8 set to 1' in method and differing == 1 and os.path.getsize( source ) == os.path.getsize( copy ) )
source = jpeg( 'plain.jpg', 1 )
prepare.prepare_image( source, copy, 0, 'None' )
check( 'no turn: the copy is the same file, byte for byte', prepare.checksum_of_file( source ) == prepare.checksum_of_file( copy ) )
source = jpeg( 'progressive.jpg', 1, progressive = True )
turn, method = prepare.prepare_image( source, copy, 180, 'None' )
check( 'a progressive JPEG is turned and verified', not refuses( verify.verify_image, source, copy, row_of( source, copy, 'Image', 180, 'None', turn, method ) ) )
for tag in ( None, 1, 2, 3, 4, 5, 6, 7, 8 ):
    source = jpeg( 'odd_' + str( tag ) + '.jpg', tag, size = ( 85, 45 ) )
    if tag is None:
        four_corners( ( 85, 45 ) ).save( source, 'JPEG', quality = 90 )   # no metadata at all
    right, stored, caught = True, 0, True
    for rotation in ( 0, 90, 180, 270 ):
        for mirror in ( 'None', 'Horizontal' ):
            turn, method = prepare.prepare_image( source, copy, rotation, mirror )
            stored += method.startswith( prepare.STORED_INSTEAD )
            row = row_of( source, copy, 'Image', rotation, mirror, turn, method )
            right = right and not refuses( verify.verify_image, source, copy, row )
            caught = caught and bool( refuses( verify.verify_image, source, copy, dict( row, Mirror = 'None' if mirror == 'Horizontal' else 'Horizontal' ) ) )
    check( 'odd size, tag ' + str( tag ) + ': all 8 combinations are verified, the turn in the tag where it cannot be done (%d)' % stored, right and stored >= 3 )
    check( '  and the verification catches the wrong one', caught )

def every_turn( source, ending ):
    """Every rotation and mirror of a file: ( all verified, the wrong one caught, how many stored instead, methods )."""
    copy = os.path.join( work, 'copy' + ending )
    verified, caught, stored, methods = True, True, 0, []
    for rotation in ( 0, 90, 180, 270 ):
        for mirror in ( 'None', 'Horizontal' ):
            turn, method = prepare.prepare_image( source, copy, rotation, mirror )
            row = row_of( source, copy, 'Image', rotation, mirror, turn, method )
            problem = refuses( verify.verify_image, source, copy, row )
            verified = verified and not problem
            caught = caught and bool( refuses( verify.verify_image, source, copy, dict( row, Mirror = 'None' if mirror == 'Horizontal' else 'Horizontal' ) ) )
            stored += method.startswith( prepare.STORED_INSTEAD )
            methods.append( method )
    return verified, caught, stored, methods


def gray_values( mode, size = ( 37, 23 ) ):
    """A picture of many different values, of which no two ways round are the same."""
    count = size[ 0 ] * size[ 1 ]
    if mode == 'I;16':
        return Image.frombytes( 'I;16', size, b''.join( ( ( position * 73 ) % 65536 ).to_bytes( 2, 'little' ) for position in range( count ) ) )
    if mode == 'F':
        image = Image.new( 'F', size )
        image.putdata( [ position * 0.37 - 5 for position in range( count ) ] )
        return image
    if mode == 'I':
        image = Image.new( 'I', size )
        image.putdata( [ position * 1000003 % 2000000000 for position in range( count ) ] )
        return image
    return four_corners( size ).convert( mode )


print( '== PNG: every rotation and mirror, without loss' )
for mode in ( '1', 'L', 'LA', 'P', 'RGB', 'RGBA', 'I;16' ):
    source, information = os.path.join( work, 'png_' + mode.replace( ';', '' ) + '.png' ), PngImagePlugin.PngInfo()
    information.add_text( 'Description', 'kept' )
    gray_values( mode ).save( source, pnginfo = information, dpi = ( 100, 200 ), **( { 'transparency': 1 } if mode == 'P' else {} ) )
    verified, caught, stored, methods = every_turn( source, '.png' )
    check( mode + ': verified in all 8 combinations, exactly; the wrong one is caught; none only stored', verified and caught and stored == 0 )
    prepare.prepare_image( source, os.path.join( work, 'copy.png' ), 90, 'None' )
    with Image.open( source ) as first, Image.open( os.path.join( work, 'copy.png' ) ) as second:
        check( '  its text and resolution are kept, the resolution turned with it', second.text == { 'Description': 'kept' } and first.mode == second.mode and
               [ round( value ) for value in second.info[ 'dpi' ] ] == [ round( value ) for value in first.info[ 'dpi' ] ][ : : -1 ] )
source = os.path.join( work, 'png_tag_6.png' )
picture = gray_values( 'RGB' )
exif = picture.getexif()
exif[ 0x0112 ] = 6
picture.save( source, exif = exif )
verified, caught, stored, _ = every_turn( source, '.png' )
check( 'a PNG with a stored turn (tag 6): verified in all 8, none only stored', verified and caught and stored == 0 )
source = os.path.join( work, 'png_48.png' )
subprocess.run( [ 'ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=64x48', '-frames:v', '1', '-pix_fmt', 'rgb48be', source ], check = True )
verified, caught, stored, methods = every_turn( source, '.png' )
check( 'a PNG with 16 bits per color, which cannot be written the same here: the turn is stored instead in all 7, and verified', verified and stored == 7 and 'kind of values' in methods[ 2 ] )

print( '== TIFF: every rotation and mirror, without loss' )
for mode, compression in ( ( '1', None ), ( '1', 'group4' ), ( 'L', None ), ( 'L', 'tiff_lzw' ), ( 'RGB', 'tiff_lzw' ), ( 'RGB', 'tiff_adobe_deflate' ), ( 'RGBA', None ), ( 'P', 'packbits' ), ( 'I;16', None ), ( 'I;16', 'tiff_lzw' ), ( 'I', None ), ( 'F', None ), ( 'F', 'zstd' ) ):
    source, tags = os.path.join( work, 'tiff.tif' ), TiffImagePlugin.ImageFileDirectory_v2()
    tags[ 270 ], tags[ 305 ], tags[ 65000 ] = 'ImageJ=1.54\nunit=micron', 'a microscope', 'its own tag'
    tags.tagtype[ 65000 ] = 2
    gray_values( mode ).save( source, compression = compression, tiffinfo = tags, dpi = ( 100, 200 ) )
    verified, caught, stored, methods = every_turn( source, '.tif' )
    check( mode + ', ' + str( compression or 'uncompressed' ) + ': verified in all 8 combinations, exactly; the wrong one is caught; none only stored', verified and caught and stored == 0 )
    prepare.prepare_image( source, os.path.join( work, 'copy.tif' ), 90, 'None' )
    with Image.open( source ) as first, Image.open( os.path.join( work, 'copy.tif' ) ) as second:
        check( '  its tags and compression are kept, the resolution turned with it', [ second.tag_v2.get( number ) for number in ( 270, 305, 65000 ) ] == [ first.tag_v2.get( number ) for number in ( 270, 305, 65000 ) ] and
               second.info[ 'compression' ] == first.info[ 'compression' ] and ( float( second.tag_v2[ 282 ] ), float( second.tag_v2[ 283 ] ) ) == ( 200, 100 ) )
for tag in range( 1, 9 ):
    source, tags = os.path.join( work, 'tiff_tag.tif' ), TiffImagePlugin.ImageFileDirectory_v2()
    tags[ 274 ] = tag
    gray_values( 'RGB' ).save( source, tiffinfo = tags )
    verified, caught, stored, _ = every_turn( source, '.tif' )
    check( 'a TIFF with a stored turn (tag %d): verified in all 8, none only stored' % tag, verified and caught and stored == 0 )
source = os.path.join( work, 'tiff_jpeg.tif' )
gray_values( 'RGB', ( 64, 48 ) ).save( source, compression = 'jpeg' )
verified, caught, stored, methods = every_turn( source, '.tif' )
check( 'a TIFF compressed with loss: the turn is stored instead in all 7, and verified', verified and stored == 7 and 'loses something' in methods[ 2 ] )
source = os.path.join( work, 'tiff_48.tif' )
subprocess.run( [ 'ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=64x48', '-frames:v', '1', '-pix_fmt', 'rgb48le', '-compression_algo', 'raw', source ], check = True )
verified, caught, stored, methods = every_turn( source, '.tif' )
check( 'a TIFF with 16 bits per color: the turn is stored instead in all 7, and verified', verified and stored == 7 )
source = os.path.join( work, 'tiff_pages.tif' )
gray_values( 'L' ).save( source, save_all = True, append_images = [ gray_values( 'L' ) ] )
check( 'a TIFF with two pages is refused if it needs a turn, and copied if not', '2 pages' in refuses( prepare.prepare_image, source, os.path.join( work, 'copy.tif' ), 90, 'None' ) and prepare.prepare_image( source, os.path.join( work, 'copy.tif' ), 0, 'None' )[ 1 ] == 'copied unchanged' )
import pillow_heif
pillow_heif.from_pillow( four_corners() ).save( os.path.join( work, 'picture.heic' ) )
check( 'a HEIC is refused if it needs a turn, and copied if not', 'not a JPEG, PNG or TIFF' in refuses( prepare.prepare_image, os.path.join( work, 'picture.heic' ), copy, 90, 'None' ) and prepare.prepare_image( os.path.join( work, 'picture.heic' ), copy, 0, 'None' )[ 1 ] == 'copied unchanged' )

print( '== PNG and TIFF: the verification catches' )
source, copy_png = os.path.join( work, 'png_RGB.png' ), os.path.join( work, 'copy.png' )
turn, method = prepare.prepare_image( source, copy_png, 90, 'None' )
with Image.open( copy_png ) as image:
    changed = image.copy()
changed.putpixel( ( 3, 3 ), tuple( ( value + 1 ) % 256 for value in changed.getpixel( ( 3, 3 ) ) ) )
changed.save( copy_png )
check( 'one value changed by one', 'not exactly' in refuses( verify.verify_image, source, copy_png, row_of( source, copy_png, 'Image', 90, 'None', turn, method ) ) )

copy = os.path.join( work, 'copy.jpg' )
print( '== Images: the verification catches' )
source = jpeg( 'original.jpg', 1 )
turn, method = prepare.prepare_image( source, copy, 90, 'None' )
check( 'a copy turned another way than the manifest says', 'not turned the right way' in refuses( verify.verify_image, source, copy, row_of( source, copy, 'Image', 270, 'None', turn, method ) ) or
       'pixels' in refuses( verify.verify_image, source, copy, row_of( source, copy, 'Image', 180, 'None', turn, method ) ) )
check( 'the same size, upside down', 'not turned the right way' in refuses( verify.verify_image, source, copy, row_of( source, copy, 'Image', 270, 'None', turn, method ) ) )
with Image.open( source ) as image:
    image.transpose( CLOCKWISE[ 90 ] ).save( copy, 'JPEG', quality = 95, exif = image.getexif() )
check( 'a copy that was compressed again', 'differs from the original' in refuses( verify.verify_image, source, copy, row_of( source, copy, 'Image', 90, 'None', 'rotate_90', method ) ) )

print( '== Videos: every stored turn, with every rotation' )
base = os.path.join( work, 'base.mov' )
four_corners( ( 192, 128 ) ).save( os.path.join( work, 'corners.png' ) )
subprocess.run( [ 'ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', os.path.join( work, 'corners.png' ), '-frames:v', '30', '-r', '30', '-pix_fmt', 'yuv420p', base ], check = True )
for ending in ( '.mov', '.mp4' ):
    for stored in ( 0, 90, 180, 270 ):
        source, right = os.path.join( work, 'stored_%d%s' % ( stored, ending ) ), True
        subprocess.run( [ 'ffmpeg', '-v', 'error', '-y', '-display_rotation:v:0', str( -stored ), '-i', base, '-c', 'copy', source ], check = True )
        caught = True
        for rotation in ( 0, 90, 180, 270 ):
            for mirror in ( 'None', 'Horizontal' ):
                copy = os.path.join( work, 'copy' + ending )
                turn, method = prepare.prepare_video( source, copy, rotation, mirror )
                row = row_of( source, copy, 'Video', rotation, mirror, turn, method )
                right = right and not refuses( verify.verify_video, source, copy, row )
                caught = caught and bool( refuses( verify.verify_video, source, copy, dict( row, Mirror = 'None' if mirror == 'Horizontal' else 'Horizontal' ) ) )
        check( ending + ' stored turn ' + str( stored ) + ': verified with every rotation, mirrored and not', right )
        check( '  and the verification catches a mirror missed or added', caught )
        mirrored_source = os.path.join( work, 'mirrored_%d%s' % ( stored, ending ) )
        prepare.prepare_video( source, mirrored_source, 0, 'Horizontal' )
        back = os.path.join( work, 'copy' + ending )
        turn, method = prepare.prepare_video( mirrored_source, back, 0, 'Horizontal' )
        check( '  a video stored mirrored, mirrored again, is shown as at first', verify.difference( verify.frame( source, 0.5 ), verify.frame( back, 0.5 ) ) < 1 )
copy, source = os.path.join( work, 'copy.mov' ), os.path.join( work, 'stored_0.mov' )
prepare.prepare_video( source, copy, 90 )
picture = verify.frame( copy, 0.5 )
corners = [ picture.getpixel( point ) for point in ( ( 32, 48 ), ( 96, 48 ), ( 32, 144 ), ( 96, 144 ) ) ]
check( 'turned 90 clockwise, its corners are blue, red, yellow, green', picture.size == ( 128, 192 ) and corners[ 0 ][ 2 ] > 150 and corners[ 1 ][ 0 ] > 150 > corners[ 1 ][ 1 ] and corners[ 2 ][ 0 ] > 150 < corners[ 2 ][ 1 ] and corners[ 3 ][ 1 ] > 90 > corners[ 3 ][ 0 ] )
prepare.prepare_video( source, copy, 0 )
check( 'rotation 0: the same file, byte for byte', prepare.checksum_of_file( source ) == prepare.checksum_of_file( copy ) )
two = os.path.join( work, 'two.mp4' )
subprocess.run( [ 'ffmpeg', '-v', 'error', '-y', '-i', base, '-map', '0:v', '-map', '0:v', '-c', 'copy', two ], check = True )
check( 'a video with two video tracks is refused', '2 video tracks' in refuses( prepare.prepare_video, two, copy, 90 ) )

print( '== Videos: the verification catches' )
turn, method = prepare.prepare_video( source, copy, 180 )
check( 'another turn than the manifest says', 'another than the one wanted' in refuses( verify.verify_video, source, copy, row_of( source, copy, 'Video', 90, 'None', turn, method ) ) )
with open( copy, 'r+b' ) as output_file:
    output_file.seek( os.path.getsize( copy ) // 2 )
    byte = output_file.read( 1 )
    output_file.seek( os.path.getsize( copy ) // 2 )
    output_file.write( bytes( [ byte[ 0 ] ^ 1 ] ) )
check( 'one changed bit elsewhere in the file', 'beyond the turn' in refuses( verify.verify_video, source, copy, row_of( source, copy, 'Video', 180, 'None', turn, method ) ) )
with open( copy, 'ab' ) as output_file:
    output_file.write( b'x' )
check( 'another size', 'another size' in refuses( verify.verify_video, source, copy, row_of( source, copy, 'Video', 180, 'None', turn, method ) ) )

shutil.rmtree( work )
print( 'Checks passed: %d, failed: %d.' % ( passed, failed ) )
sys.exit( 1 if failed else 0 )
