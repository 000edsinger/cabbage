#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 24 | Purpose: make stand-ins for a GPU machine (ssh, rsync, nvidia-smi, uv) and for PyTorch, SAM 3 and Hugging Face, so that phase 2 step 1 can be tested here with no GPU and no connection
# Human: Eric Edsinger
#
# Usage (called by RUN-test_step_01-sam3.sh):  python3 make_fake_gpu_machine.py <scratch folder> <python with numpy, pillow, pycocotools and imageio-ffmpeg>
#
# The fake SAM 3 finds every black disc on white for the prompt "sand dollar", and nothing for any other. Its numbers are 16-bit, which
# cannot be read without .float(), as on the real machine. A file crash_after in a machine's folder makes it stop once, after that many images.

import os
import stat
import sys

scratch, python = sys.argv[ 1 : ]
commands, modules = os.path.join( scratch, 'commands' ), os.path.join( scratch, 'modules' )
for folder in ( commands, os.path.join( modules, 'torch' ), os.path.join( modules, 'sam3', 'model' ), os.path.join( modules, 'sam3-0.1.0.dist-info' ) ):
    os.makedirs( folder )


def write( path, text, executable = False ):
    with open( path, 'w' ) as output_file:
        output_file.write( text )
    if executable:
        os.chmod( path, os.stat( path ).st_mode | stat.S_IXUSR )


# ssh and rsync: the machine at port N is the folder pod_N here
write( os.path.join( commands, 'ssh' ), '''#!/usr/bin/env bash
port=""; for (( i = 1; i <= $#; i++ )); do [ "${!i}" = "-p" ] && { j=$(( i + 1 )); port="${!j}"; }; done
[ -f "%s/down_${port}" ] && { echo "connection refused" >&2; exit 255; }
command="${@: -1}"
exec bash -c "${command//"%s/pod"/"%s/pod_${port}"}"
''' % ( scratch, scratch, scratch ), True )
write( os.path.join( commands, 'rsync' ), '''#!/usr/bin/env python3
import os, re, subprocess, sys
arguments, kept, port = sys.argv[ 1 : ], [], ''
while arguments:
    argument = arguments.pop( 0 )
    if argument == '-e':
        port = re.search( r'-p ([0-9]+)', arguments.pop( 0 ) ).group( 1 )
    else:
        kept.append( argument )
if os.path.exists( '%s/down_' + port ):
    sys.exit( 255 )
kept = [ re.sub( r'^[a-z]+@[^:]+:', '', argument ).replace( '%s/pod/', '%s/pod_' + port + '/' ) for argument in kept ]
sys.exit( subprocess.run( [ '/usr/bin/rsync' ] + kept ).returncode )
''' % ( scratch, scratch, scratch ), True )
write( os.path.join( commands, 'nvidia-smi' ), '#!/usr/bin/env bash\necho "Fake GPU, 1.0, 24576 MiB"\n', True )
write( os.path.join( commands, 'uv' ), '''#!/usr/bin/env bash
case "$1 $2" in
    "venv --python") mkdir -p "$4/bin"; printf '#!/usr/bin/env bash\\nPYTHONDONTWRITEBYTECODE=1 PYTHONPATH="%s" exec "%s" "$@"\\n' > "$4/bin/python"; chmod u+x "$4/bin/python" ;;
    "pip freeze") echo "sam3==0.1.0" ;;
    *) echo "uv 0" ;;
esac
''' % ( modules, python ), True )

# PyTorch, SAM 3 and Hugging Face
write( os.path.join( modules, 'torch', '__init__.py' ), '''
import contextlib, types
__version__, bfloat16 = '2.10.0-fake', 'bfloat16'
in_16_bit = []
cuda = types.SimpleNamespace( is_available = lambda: True, get_device_name = lambda number: 'Fake GPU' )
backends = types.SimpleNamespace( cuda = types.SimpleNamespace( matmul = types.SimpleNamespace() ), cudnn = types.SimpleNamespace() )
@contextlib.contextmanager
def autocast( device, dtype ):
    in_16_bit.append( dtype )
    yield
    in_16_bit.pop()
''' )
write( os.path.join( modules, 'sam3', '__init__.py' ), '' )
write( os.path.join( modules, 'sam3', 'model', '__init__.py' ), '' )
write( os.path.join( modules, 'sam3', 'model_builder.py' ), 'def build_sam3_image_model():\n    return "model"\n' )
write( os.path.join( modules, 'sam3-0.1.0.dist-info', 'METADATA' ), 'Metadata-Version: 2.1\nName: sam3\nVersion: 0.1.0\n' )
write( os.path.join( modules, 'huggingface_hub.py' ), 'def whoami():\n    return "someone"\ndef hf_hub_download( repo_id, filename ):\n    return __file__\n' )
write( os.path.join( modules, 'sam3', 'model', 'sam3_image_processor.py' ), '''
import os
import numpy, torch
class Tensor:
    def __init__( self, array, sixteen_bit ):
        self.array, self.sixteen_bit = array, sixteen_bit
    def detach( self ): return self
    def cpu( self ): return self
    def float( self ): return Tensor( self.array, False )
    def numpy( self ):
        if self.sixteen_bit:
            raise TypeError( 'Got unsupported ScalarType BFloat16' )
        return self.array
class Sam3Processor:
    def __init__( self, model, confidence_threshold ):
        self.threshold, self.images = confidence_threshold, 0
    def set_image( self, image ):
        assert torch.in_16_bit == [ 'bfloat16' ], 'not in 16-bit calculation'
        assert set( image.getexif() ) <= { 0x011A, 0x011B, 0x0128, 0x0213 }, 'metadata was sent'   # resolution and color position: exiftool writes them with an orientation tag
        self.images += 1
        if os.path.exists( 'crash_after' ) and self.images > int( open( 'crash_after' ).read() ):
            os.remove( 'crash_after' )
            os._exit( 9 )
        return { 'dark': numpy.asarray( image.convert( 'L' ) ) < 128 }
    def reset_all_prompts( self, state ): pass
    def set_text_prompt( self, state, prompt ):
        masks, dark = [], state[ 'dark' ].copy()
        while prompt == 'sand dollar' and dark.any():
            y, x = ( int( value[ 0 ] ) for value in dark.nonzero() )
            mask, waiting = numpy.zeros_like( dark ), [ ( y, x ) ]
            while waiting:
                y, x = waiting.pop()
                if 0 <= y < dark.shape[ 0 ] and 0 <= x < dark.shape[ 1 ] and dark[ y, x ]:
                    dark[ y, x ], mask[ y, x ] = False, True
                    waiting += [ ( y + 1, x ), ( y - 1, x ), ( y, x + 1 ), ( y, x - 1 ) ]
            if mask.sum() > 50:
                masks.append( mask )
        boxes = [ [ m.any( 0 ).nonzero()[ 0 ][ 0 ], m.any( 1 ).nonzero()[ 0 ][ 0 ], m.any( 0 ).nonzero()[ 0 ][ -1 ], m.any( 1 ).nonzero()[ 0 ][ -1 ] ] for m in masks ]
        return { 'masks': Tensor( numpy.array( masks ).reshape( -1, 1, *dark.shape ), False ), 'boxes': Tensor( numpy.array( boxes, dtype = float ), True ), 'scores': Tensor( numpy.full( len( masks ), 0.9 ), True ) }
''' )
