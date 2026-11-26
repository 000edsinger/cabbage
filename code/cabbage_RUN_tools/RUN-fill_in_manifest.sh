#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: fill in or carry over the human's values of a phase 1 manifest from other tables (an earlier manifest, a list of values) into a new version of it, with a record of every cell
# Human: Eric Edsinger
#
# Usage (run by the AI when the human asks; AI_BEHAVIOR.md, "Rounds of human input"):
#     bash code/cabbage_RUN_tools/RUN-fill_in_manifest.sh <manifest> <values> [ <values> ... ]
# Example:
#     bash code/cabbage_RUN_tools/RUN-fill_in_manifest.sh .../<new manifest>-updated_00.tsv .../<old manifest>-updated_02.tsv .../data_quality.tsv
#
# - <manifest>: the version to start from, in human/research_notebook/input_preparation/ (the template -updated_00, or a later one).
# - <values>: one or more tab-separated tables with the human's values. Each has a column Identifier, Added_Path or
#   Added_File_Name (the first of these that it has says which dataset a row is), and any of the manifest's Human Input columns,
#   with or without the description in the header. Later tables win over earlier ones.
# - It writes the next version of the manifest's series (the highest number there, plus one) beside it, and a record of every
#   cell it filled in or changed, with the checksums of the tables used: <new version>-record.tsv. It never writes over a file.
# - Only Human Input columns are taken. An empty cell changes nothing. Facts stay the manifest's own; where a table has another
#   fact, or a row or column the manifest doesn't have, that is said.
#
# Why (Eric, 2026-11-24): the AI had filled in manifests with throwaway code, twice, and only the chat recorded how
# (brainstorms/code_ai_and_human.md, "twice means a tool").

set -euo pipefail
if [ "$#" -lt 2 ]; then
    echo "Usage: bash $0 <manifest> <values> [ <values> ... ]"
    exit 1
fi
project_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../.." && pwd )"
python3 - "${project_folder}" "$@" <<'PYTHON'
import collections
import hashlib
import os
import re
import sys

project, manifest_path, *values_paths = sys.argv[ 1 : ]
PREFIXES = ( 'Human Input Required: ', 'Human Input Optional: ' )
KEYS = ( 'Identifier', 'Added_Path', 'Added_File_Name' )


def stop( lines ):
    for line in lines:
        print( 'ERROR: ' + line, file = sys.stderr )
    print( 'Nothing was written.', file = sys.stderr )
    sys.exit( 1 )


def name_of( header ):
    for prefix in PREFIXES:
        if header.startswith( prefix ):
            header = header[ len( prefix ) : ]
    return header.split( ' (' )[ 0 ].strip()


def clean( cell ):
    cell = cell.strip()
    return cell[ 1 : -1 ].replace( '""', '"' ).strip() if len( cell ) >= 2 and cell[ 0 ] == cell[ -1 ] == '"' else cell


def read_table( path ):
    """( headers, rows ); the line endings and quotes a spreadsheet program may write are accepted."""
    if not os.path.isfile( path ):
        stop( [ 'Not there: ' + path ] )
    try:
        with open( path, 'rb' ) as input_file:
            text = input_file.read().decode( 'utf-8-sig' )
    except UnicodeDecodeError:
        stop( [ 'Not UTF-8 text: ' + path + '. Save it as tab-separated text (.tsv).' ] )
    lines = [ [ clean( cell ) for cell in line.split( '\t' ) ] for line in re.split( '\r\n|\n|\r', text ) if line.strip() ]
    if not lines or len( lines[ 0 ] ) < 2:
        stop( [ 'Not a tab-separated table with a header: ' + path ] )
    headers = lines[ 0 ]
    while headers and headers[ -1 ] == '':
        headers.pop()
    rows = []
    for number, cells in enumerate( lines[ 1 : ], start = 2 ):
        while len( cells ) > len( headers ) and cells[ -1 ] == '':
            cells.pop()
        if len( cells ) > len( headers ):
            stop( [ os.path.basename( path ) + ', line ' + str( number ) + ': has ' + str( len( cells ) ) + ' cells, and ' + str( len( headers ) ) + ' headers.' ] )
        rows.append( cells + [ '' ] * ( len( headers ) - len( cells ) ) )
    return headers, rows


def checksum( path ):
    with open( path, 'rb' ) as input_file:
        return hashlib.sha256( input_file.read() ).hexdigest()


preparation = os.path.join( os.path.realpath( project ), 'human', 'research_notebook', 'input_preparation' ) + os.sep
folder, manifest_name = os.path.split( os.path.realpath( manifest_path ) )
if not ( folder + os.sep ).startswith( preparation ):
    stop( [ 'The manifest is not in human/research_notebook/input_preparation/: ' + manifest_path ] )
match = re.match( r'(.+)-updated_([0-9]{2,})\.tsv$', manifest_name )
if not match:
    stop( [ 'The manifest\'s name does not end in -updated_NN.tsv: ' + manifest_name ] )
headers, rows = read_table( manifest_path )
names = [ name_of( header ) for header in headers ]
human = [ name for name, header in zip( names, headers ) if header.startswith( PREFIXES ) ]
if not human or any( key not in names for key in KEYS ):
    stop( [ 'Not a manifest of phase 1 step 2: ' + manifest_name ] )
at = { name: position for position, name in enumerate( names ) }

problems, records, notes = [], [], []
counts = collections.OrderedDict( ( name, [ 0, 0, 0 ] ) for name in human )   # filled in, changed, the same already
for values_path in values_paths:
    values_name, values_checksum = os.path.basename( values_path ), checksum( values_path ) if os.path.isfile( values_path ) else ''
    value_headers, value_rows = read_table( values_path )
    value_names = [ name_of( header ) for header in value_headers ]
    twice = sorted( { name for name in value_names if name and value_names.count( name ) > 1 } )
    key = next( ( key for key in KEYS if key in value_names ), None )
    if key is None or twice:
        problems.append( values_name + ': ' + ( 'has none of the columns ' + ', '.join( KEYS ) if key is None else 'has a column more than once: ' + ', '.join( twice ) ) )
        continue
    taken = [ name for name in value_names if name in human ]
    unknown = [ name for name in value_names if name and name not in names ]
    if unknown:
        notes.append( ( values_name, 'columns the manifest does not have, not used: ' + ', '.join( unknown ) ) )
    if not taken:
        problems.append( values_name + ': has none of the manifest\'s Human Input columns' )
    seen, matched = set(), set()
    for cells in value_rows:
        value = dict( zip( value_names, cells ) )
        if not value[ key ]:
            if any( value[ name ] for name in taken ):
                problems.append( values_name + ': a row with values has no ' + key )
            continue
        if value[ key ] in seen:
            problems.append( values_name + ': ' + value[ key ] + ' is on more than one row' )
            continue
        seen.add( value[ key ] )
        found = [ row for row in rows if row[ at[ key ] ] == value[ key ] ]
        if len( found ) > 1:
            problems.append( values_name + ': ' + value[ key ] + ' is on ' + str( len( found ) ) + ' rows of the manifest; use Identifier instead' )
            continue
        if not found:
            notes.append( ( values_name, 'not in the manifest, not used: ' + ( value.get( 'Added_File_Name' ) or value[ key ] ) ) )
            continue
        row = found[ 0 ]
        matched.add( row[ at[ 'Identifier' ] ] )
        for name in value_names:
            if name in human and value[ name ]:
                before = row[ at[ name ] ]
                counts[ name ][ 0 if before == '' else 2 if before == value[ name ] else 1 ] += 1
                if before != value[ name ]:
                    records.append( ( values_name, values_checksum, row[ at[ 'Identifier' ] ], row[ at[ 'Added_File_Name' ] ], name, before, value[ name ] ) )
                    row[ at[ name ] ] = value[ name ]
            elif name in names and name not in human and value[ name ] != row[ at[ name ] ]:
                notes.append( ( values_name, 'another fact, the manifest\'s kept: ' + row[ at[ 'Added_File_Name' ] ] + ', ' + name + ': "' + value[ name ] + '", manifest "' + row[ at[ name ] ] + '"' ) )
    without = [ row[ at[ 'Added_File_Name' ] ] for row in rows if row[ at[ 'Identifier' ] ] not in matched ]
    if without:
        notes.append( ( values_name, 'has no row for ' + str( len( without ) ) + ' of the manifest\'s ' + str( len( rows ) ) + ' datasets: ' + ', '.join( without[ : 5 ] ) + ( ' ...' if len( without ) > 5 else '' ) ) )
if problems:
    stop( problems )
if not records:
    stop( [ 'The values are in the manifest already: there is nothing to fill in or change.' ] )

numbers = [ int( found.group( 1 ) ) for found in ( re.match( re.escape( match.group( 1 ) ) + r'-updated_([0-9]{2,})\.tsv$', name ) for name in os.listdir( folder ) ) if found ]
base = match.group( 1 ) + '-updated_%02d' % ( max( numbers ) + 1 )
with open( os.path.join( folder, base + '.tsv' ), 'x', encoding = 'utf-8' ) as output_file:
    output_file.write( '\t'.join( headers ) + '\n' )
    for row in rows:
        output_file.write( '\t'.join( row ) + '\n' )
with open( os.path.join( folder, base + '-record.tsv' ), 'x', encoding = 'utf-8' ) as output_file:
    output_file.write( '\t'.join( [ 'Values_File (the table the value is from; for a note, the table it is about)', 'Values_File_Checksum (SHA-256)', 'Identifier', 'Added_File_Name', 'Column',
                                    'Value_Before (in ' + manifest_name + ')', 'Value_After', 'Note' ] ) + '\n' )
    output_file.write( '\t'.join( [ manifest_name, checksum( manifest_path ), '', '', '', '', '', 'the manifest that was started from' ] ) + '\n' )
    for record in records:
        output_file.write( '\t'.join( record + ( '', ) ) + '\n' )
    for values_name, note in notes:
        output_file.write( '\t'.join( [ values_name, '', '', '', '', '', '', note ] ) + '\n' )

print( 'Wrote ' + base + '.tsv and its record, ' + base + '-record.tsv' )
for name, ( filled, changed, same ) in counts.items():
    if filled or changed:
        print( '- ' + name + ': ' + ', '.join( text for text in ( str( filled ) + ' filled in' if filled else '', str( changed ) + ' changed' if changed else '', str( same ) + ' the same already' if same else '' ) if text ) )
for record in records:
    if record[ 5 ]:
        print( '  changed: ' + record[ 3 ] + ', ' + record[ 4 ] + ': "' + record[ 5 ] + '" to "' + record[ 6 ] + '" (' + record[ 0 ] + ')' )
for values_name, note in notes:
    print( '- Note (' + values_name + '): ' + note )
PYTHON
