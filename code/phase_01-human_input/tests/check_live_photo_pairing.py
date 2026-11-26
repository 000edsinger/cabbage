#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 21 | Purpose: check script 004's Live Photo pairing with a stand-in for exiftool (a test still with Apple's ContentIdentifier cannot be made: Apple keeps it in its maker notes)
# Human: Eric Edsinger
#
# Usage (called by RUN-test_step_02-describe_datasets.sh):
#     python3 check_live_photo_pairing.py <path of 004-python-read_image_facts.py>
# Prints "pairing ok" when: one still and one movie sharing an identifier are paired; two stills sharing one with a single
# movie are not (ambiguous); a movie with no identifier is not. Prints "failure ok" when the script stops both on output
# exiftool cannot give as records and on output that leaves out a file (review 2026-11-21, finding 2.14).
# Writes no __pycache__ into code/ (sys.dont_write_bytecode; review finding 2.17).

import importlib.util
import os
import stat
import sys
import tempfile

sys.dont_write_bytecode = True

STAND_IN = '''#!/usr/bin/env python3
import json, sys
identifiers = { 'still_A': 'A', 'movie_A': 'A', 'still_B1': 'B', 'still_B2': 'B', 'movie_B': 'B' }
paths = [ argument for argument in sys.argv[ 1 : ] if not argument.startswith( '-' ) ]
records = []
for path in paths:
    record = { 'SourceFile': path }
    for name, identifier in identifiers.items():
        if name in path:
            record[ 'ContentIdentifier' ] = identifier
    records.append( record )
print( json.dumps( records ) )
'''
STAND_IN_BROKEN = '''#!/usr/bin/env python3
print( 'this is not JSON' )
'''
STAND_IN_LEAVES_ONE_OUT = '''#!/usr/bin/env python3
import json, sys
paths = [ argument for argument in sys.argv[ 1 : ] if not argument.startswith( '-' ) ]
print( json.dumps( [ { 'SourceFile': path } for path in paths[ 1 : ] ] ) )
'''


def install( folder, text ):
    stand_in = os.path.join( folder, 'exiftool' )
    with open( stand_in, 'w' ) as output_file:
        output_file.write( text )
    os.chmod( stand_in, os.stat( stand_in ).st_mode | stat.S_IEXEC )


def main():
    specification = importlib.util.spec_from_file_location( 'read_image_facts', sys.argv[ 1 ] )
    module = importlib.util.module_from_spec( specification )
    specification.loader.exec_module( module )
    with tempfile.TemporaryDirectory() as folder:
        os.environ[ 'PATH' ] = folder + os.pathsep + os.environ[ 'PATH' ]
        stills = [ ( 's_A', '/x/still_A.jpg' ), ( 's_B1', '/x/still_B1.heic' ), ( 's_B2', '/x/still_B2.heic' ) ]
        movies = [ ( 'm_A', '/x/movie_A.mov' ), ( 'm_B', '/x/movie_B.mov' ), ( 'm_none', '/x/movie_none.mov' ) ]
        install( folder, STAND_IN )
        pairs = module.read_live_photo_pairs( stills, movies )
        stopped = []
        for text in ( STAND_IN_BROKEN, STAND_IN_LEAVES_ONE_OUT ):
            install( folder, text )
            try:
                module.read_live_photo_pairs( stills, movies )
                stopped.append( False )
            except SystemExit as stop:
                stopped.append( stop.code == 1 )
    expected = [ ( 's_A', 'm_A', 'A' ) ]
    print( 'pairs: ' + str( pairs ) )
    print( 'pairing ok' if pairs == expected else 'pairing WRONG, expected ' + str( expected ) )
    print( 'failure ok' if all( stopped ) else 'failure WRONG: the script did not stop on every exiftool failure ' + str( stopped ) )


if __name__ == '__main__':
    main()
