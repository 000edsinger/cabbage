#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 30 | Purpose: send the listed images (without their metadata) and videos, and step 3's model, to the rented GPU machines, set up YOLO there, run script 003, bring the results back as they come, and record the machines
# Human: Eric Edsinger
# Adapted from phase 2 step 1's script 002 (several machines, results brought back as they come, carrying on after a stop, no metadata sent); YOLO instead of SAM 3, so no Hugging Face login.

"""
CABBAGE phase 2, step 4, script 002: apply the model on the GPU machines

For non-programmers: the analysis machine has no usable GPU, so this script does the GPU part on one or more rented machines
(Runpod pods) over SSH. The machines are named when the run is started (RUN-workflow.sh root@<host>:<port> ...), not in the
configuration: their addresses can change, and are no setting of the analysis. The datasets are shared out between them so that
each has about the same number of images still to do; a dataset stays on one machine. For each machine, all at the same time:

  1. Check that the machine answers and has a GPU, and that the human approved the upload.
  2. Set up YOLO there (Python 3.12, with uv; the versions pinned in yolo_gpu_requirements.txt, the same as step 3's).
  3. Send step 3's model (best.pt), and the images and videos of its datasets. Images are sent without their metadata (no location,
     camera or time): the picture itself is sent exactly as it is. Videos that hold a location were refused by script 001.
  4. Start script 003 there. It keeps running if the connection is lost.
  5. Bring the results back every minute or so, until it has finished. A connection that fails is tried again for ten minutes.
  6. Record the machine, its GPU, the software and the model's checksum.

If a machine stops, start it again, or another one, or more of them, and run RUN-workflow.sh again with their addresses: what
came back is sent to the machines, and only the images not yet done are done. Stop the pods afterwards: they bill while they run.

Usage (normally called by the Snakefile, from the run folder):
    python3 002-python-apply_on_gpu_machines.py --input_project_root ../../../.. --input_config START_HERE-human_config.yaml \
        --input_datasets output/1-output/1-<manifest>-datasets_to_segment.tsv --input_images output/1-output/1-<manifest>-images_to_segment.tsv \
        --output_folder output/2-output/2-<manifest>-results --output_record output/2-output/2-gpu_machine_record.txt
"""

import argparse
import concurrent.futures
import datetime
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time

from PIL import Image
import yaml

PYTORCH_INDEX = 'https://download.pytorch.org/whl/cu128'
YOLO_SCRIPT = '003-python-apply_yolo.py'
REQUIREMENTS_FILE = 'yolo_gpu_requirements.txt'
MODEL_HANDOFF = os.path.join( 'analysis', 'phase_02-segmentation', 'output_to_input', 'step_03-train_yolo' )
SECONDS_BETWEEN_LOOKS = float( os.environ.get( 'CABBAGE_SECONDS_BETWEEN_LOOKS', '60' ) )   # shorter in the tests
LONGEST_WITHOUT_CONNECTION = 600
POD_ENVIRONMENT = ''
print_lock = threading.Lock()


class MachineProblem( Exception ):
    """Something wrong with one machine, in the human's terms."""


def say( text ):
    with print_lock:
        print( text, flush = True )


def now_text():
    return datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' )


def read_table( path ):
    with open( path, 'r', encoding = 'utf-8' ) as input_file:
        names = [ header.split( ' (' )[ 0 ] for header in input_file.readline().rstrip( '\n' ).split( '\t' ) ]
        return [ dict( zip( names, line.rstrip( '\n' ).split( '\t' ) ) ) for line in input_file if line.strip() ]


class GpuMachine:

    def __init__( self, number, settings, private_key_file, run_folder ):
        self.number, self.host, self.port = number, str( settings[ 'host' ] ), str( settings[ 'port' ] )
        self.address = str( settings[ 'user' ] ) + '@' + self.host
        os.makedirs( os.path.join( run_folder, 'logs' ), exist_ok = True )
        self.ssh_options = [ '-p', self.port, '-i', os.path.expanduser( private_key_file ), '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20', '-o', 'ServerAliveInterval=15',
                             '-o', 'StrictHostKeyChecking=accept-new', '-o', 'UserKnownHostsFile=' + os.path.join( run_folder, 'logs', 'gpu_machine_known_hosts' ) ]
        self.name = 'GPU machine ' + str( number )

    def run( self, remote_command, problem_text ):
        result = subprocess.run( [ 'ssh' ] + self.ssh_options + [ self.address, POD_ENVIRONMENT + remote_command ], capture_output = True, text = True )
        if result.returncode != 0:
            last = ( result.stderr or result.stdout or '' ).strip().splitlines()[ -5 : ]
            raise MachineProblem( problem_text + ( ' [' + ' | '.join( last ) + ']' if last else '' ) )
        return result.stdout

    def rsync( self, arguments ):
        remote_shell = 'ssh ' + ' '.join( shlex.quote( option ) for option in self.ssh_options )
        return subprocess.run( [ 'rsync', '-a', '-e', remote_shell ] + arguments, capture_output = True, text = True )

    def send( self, local_path, remote_path, extra = () ):
        result = self.rsync( list( extra ) + [ local_path, self.address + ':' + remote_path ] )
        if result.returncode != 0:
            raise MachineProblem( 'Copying to the machine failed: ' + local_path + ' [' + result.stderr.strip()[ -300 : ] + ']' )

    def bring( self, remote_path, local_path ):
        return self.rsync( [ self.address + ':' + remote_path, local_path ] ).returncode == 0


def without_metadata( source, target ):
    """A copy of an image without its metadata, other than the turn stored in it; the compressed picture is exactly the same."""
    with Image.open( source ) as image:
        tag = image.getexif().get( 0x0112, 1 )
    if os.path.splitext( source )[ 1 ].lower() in ( '.jpg', '.jpeg' ):
        result = subprocess.run( [ 'jpegtran', '-copy', 'none', '-outfile', target, source ], capture_output = True, text = True )
    else:
        result = subprocess.run( [ 'exiftool', '-q', '-all=', '-o', target, source ], capture_output = True, text = True )
    if result.returncode == 0 and tag != 1:
        result = subprocess.run( [ 'exiftool', '-q', '-n', '-overwrite_original', '-Orientation=' + str( tag ), target ], capture_output = True, text = True )
    if result.returncode != 0 or not os.path.isfile( target ):
        raise MachineProblem( 'An image cannot be copied without its metadata: ' + source )


def work_on( machine, rows, images, config, project_root, run_folder, results_folder ):
    """Everything for one machine. Return the record of the machine."""
    began = time.time()
    remote = str( config[ 'remote_folder' ] ).rstrip( '/' )
    remote_run = remote + '/runs/' + os.path.basename( run_folder )
    quoted, quoted_run = shlex.quote( remote ), shlex.quote( remote_run )
    python = remote + '/yolo_environment/bin/python'

    # 1. It answers, and has a GPU
    machine.run( 'true', 'Cannot reach it at ' + machine.address + ' port ' + machine.port + '. Is the pod running? Are host and port those under "SSH over exposed TCP"? Is the public half of the key added in Runpod?' )
    gpu = machine.run( 'nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader', 'nvidia-smi failed: no usable NVIDIA GPU.' ).strip()
    say( machine.name + ': ' + gpu )

    # 2. YOLO's environment
    machine.run( 'mkdir -p ' + quoted + '/scripts ' + quoted_run + '/inputs ' + quoted_run + '/results && (command -v rsync > /dev/null || (apt-get update -qq && apt-get install -y -qq rsync))', 'Could not prepare its working folder (or install rsync).' )
    machine.run( '(python3 -c "import cv2" 2> /dev/null; command -v ldconfig > /dev/null && (ldconfig -p | grep -q libGL.so.1 || (apt-get update -qq && apt-get install -y -qq libgl1 libglib2.0-0)) || true)', 'Could not install the libraries OpenCV needs.' )
    for name in ( REQUIREMENTS_FILE, YOLO_SCRIPT ):
        machine.send( os.path.join( run_folder, name ), remote + '/scripts/' )
    say( machine.name + ': setting up YOLO (a few minutes the first time)' )
    machine.run( 'set -e; cd ' + quoted + '; command -v uv > /dev/null || python3 -m pip install --quiet uv; [ -x yolo_environment/bin/python ] || uv venv --python 3.12 yolo_environment; '
                 'uv pip install --quiet --python yolo_environment/bin/python --extra-index-url ' + PYTORCH_INDEX + ' --index-strategy unsafe-best-match -r scripts/' + REQUIREMENTS_FILE, 'Setting up YOLO failed.' )

    # 3. Step 3's model
    trained_on = str( config[ 'model_trained_on' ] )
    model = os.path.join( project_root, MODEL_HANDOFF, trained_on, '2-' + trained_on + '-results', 'train', 'weights', 'best.pt' )
    machine.run( 'mkdir -p ' + quoted_run + '/model', 'Could not make the model folder.' )
    machine.send( os.path.realpath( model ), remote_run + '/model/best.pt' )

    # 4. The images (without metadata) and videos, and the plan
    upload = os.path.join( run_folder, 'output', '2-output', 'upload', 'machine_' + str( machine.number ) )
    shutil.rmtree( upload, ignore_errors = True )
    tasks, pairs = [], []
    for row in rows:
        identifier = row[ 'dataset_identifier' ]
        entries = images[ identifier ]
        task = { 'dataset': identifier, 'width': int( row[ 'width_in_pixels' ] ), 'height': int( row[ 'height_in_pixels' ] ), 'images': [ int( entry[ 'image_number' ] ) for entry in entries ], 'video': '', 'files': {} }
        if row[ 'dataset_kind' ] == 'video':
            path = os.path.join( project_root, entries[ 0 ][ 'prepared_file' ] )
            task[ 'video' ] = 'inputs/' + os.path.basename( path )   # script 003 runs in the machine's folder of this run
            machine.send( path, remote_run + '/inputs/' )
        else:
            os.makedirs( os.path.join( upload, identifier ) )
            for entry in entries:
                name = os.path.basename( entry[ 'prepared_file' ] )
                pairs.append( ( os.path.join( project_root, entry[ 'prepared_file' ] ), os.path.join( upload, identifier, name ) ) )
                task[ 'files' ][ entry[ 'image_number' ] ] = 'inputs/' + identifier + '/' + name
        tasks.append( task )
    if pairs:
        with concurrent.futures.ThreadPoolExecutor( max_workers = max( 1, int( config.get( 'cores', 4 ) ) ) ) as pool:
            list( pool.map( lambda pair: without_metadata( *pair ), pairs ) )
        machine.send( upload + '/', remote_run + '/inputs/' )
        shutil.rmtree( upload, ignore_errors = True )   # only made to be sent
    plan_path = os.path.join( run_folder, 'output', '2-output', '2-tasks_machine_' + str( machine.number ) + '.json' )
    os.makedirs( os.path.dirname( plan_path ), exist_ok = True )
    with open( plan_path, 'w' ) as output_file:
        json.dump( { 'yolo': config[ 'yolo' ], 'tasks': tasks }, output_file )
    machine.send( plan_path, remote_run + '/tasks.json' )
    for task in tasks:   # what came back in an earlier attempt, where this machine does not have it
        earlier = os.path.join( results_folder, task[ 'dataset' ] + '.jsonl' )
        if os.path.exists( earlier ):
            machine.send( earlier, remote_run + '/results/', [ '--ignore-existing' ] )
    say( machine.name + ': sent %d datasets, %d images' % ( len( tasks ), sum( len( task[ 'images' ] ) for task in tasks ) ) )

    # 4b. Start script 003, after stopping one still running from an earlier attempt (it may have had other datasets; its results stay)
    start = ( 'cd ' + quoted_run + '; if [ -f process_number ]; then kill -- -$(cat process_number) 2> /dev/null; sleep 1; fi; rm -f exit_code; '
              'nohup setsid sh -c ' + shlex.quote( shlex.quote( python ) + ' ' + quoted + '/scripts/' + YOLO_SCRIPT + ' --input_tasks tasks.json --input_model model/best.pt --output_folder results > log.txt 2>&1; echo $? > exit_code' ) +
              ' > /dev/null 2>&1 < /dev/null & echo $! > process_number; echo started' )
    say( machine.name + ': YOLO ' + machine.run( start, 'YOLO could not be started.' ).strip() )

    # 6. Bring the results back until it has finished
    total, last_contact = sum( len( task[ 'images' ] ) for task in tasks ), time.time()
    while True:
        time.sleep( SECONDS_BETWEEN_LOOKS )
        try:
            answer = machine.run( 'cd ' + quoted_run + '; cat exit_code 2> /dev/null || ( kill -0 $(cat process_number) 2> /dev/null && echo running || ( sleep 2; cat exit_code 2> /dev/null || echo gone ) ); cat results/*.jsonl 2> /dev/null | grep -c \'"image"\'; tail -n 1 log.txt',
                                  'No answer.' ).splitlines()
            brought = machine.bring( remote_run + '/results/', results_folder + '/' )
        except MachineProblem:
            brought = False
        if not brought:
            if time.time() - last_contact > LONGEST_WITHOUT_CONNECTION:
                raise MachineProblem( 'No connection for ten minutes. What came back is kept; run RUN-workflow.sh again to carry on.' )
            say( machine.name + ': no connection; trying again' )
            continue
        last_contact = time.time()
        state, done = answer[ 0 ].strip(), answer[ 1 ].strip()
        say( machine.name + ': ' + done + ' of ' + str( total ) + ' images (' + now_text() + ')' )
        if state == '0':
            break
        if state != 'running':
            log = machine.run( 'tail -n 8 ' + quoted_run + '/log.txt', 'The log cannot be read.' ).strip()
            raise MachineProblem( 'YOLO stopped' + ( ' (exit code ' + state + ')' if state.isdigit() else '' ) + '. What came back is kept. Its log ends: ' + log.replace( '\n', ' | ' ) )

    # 7. Record the machine
    record = machine.run( 'cd ' + quoted + '; echo "## GPU"; nvidia-smi; echo "## Operating system"; head -2 /etc/os-release; uname -r; echo "## Python"; yolo_environment/bin/python --version; echo "## uv"; uv --version; '
                          'echo "## Model (step 3 best.pt, as sent) SHA-256"; sha256sum ' + quoted_run + '/model/best.pt | cut -d " " -f 1; '
                          'echo "## ffmpeg"; $(yolo_environment/bin/python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())") -version | head -1; echo "## Installed packages"; uv pip freeze --python yolo_environment/bin/python; echo "## Log of script 003"; cat ' + quoted_run + '/log.txt',
                          'Recording the machine failed.' )
    return '# ' + machine.name + '\n\n- Machine: a rented pod, port ' + machine.port + '\n- GPU: ' + gpu + '\n- Datasets: ' + ', '.join( row[ 'dataset_identifier' ] for row in rows ) + '\n- Time, all stages: ' + str( round( time.time() - began ) ) + ' seconds\n\n' + record


def main():
    parser = argparse.ArgumentParser( description = 'Apply the YOLO model on the rented GPU machines' )
    parser.add_argument( '--input_project_root', required = True )
    parser.add_argument( '--input_config', required = True )
    parser.add_argument( '--input_datasets', required = True )
    parser.add_argument( '--input_images', required = True )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_record', required = True )
    arguments = parser.parse_args()
    run_folder = os.path.abspath( os.path.dirname( arguments.input_config ) or '.' )
    with open( arguments.input_config, 'r' ) as input_file:
        config = yaml.safe_load( input_file )
    approval = subprocess.run( [ 'bash', os.path.join( os.path.abspath( arguments.input_project_root ), 'code', 'cabbage_RUN_tools', 'RUN-record_human_approval.sh' ),
                                 '--check', run_folder, 'upload_to_rented_machines' ], capture_output = True, text = True )
    if approval.returncode != 0:
        print( approval.stderr.strip(), file = sys.stderr )
        print( 'CRITICAL ERROR: the human has not approved sending these images to the rented machines (CONVENTIONS.md convention 26).', file = sys.stderr )
        sys.exit( 1 )
    print( approval.stdout.strip() )
    rows, images = read_table( arguments.input_datasets ), {}
    for image in read_table( arguments.input_images ):
        images.setdefault( image[ 'dataset_identifier' ], [] ).append( image )
    os.makedirs( arguments.output_folder, exist_ok = True )

    machines = []
    for number, text in enumerate( os.environ.get( 'CABBAGE_GPU_MACHINES', '' ).split(), start = 1 ):
        match = re.match( r'^([a-z_][a-z0-9_-]*)@([A-Za-z0-9.-]+):([0-9]+)$', text )
        if not match:
            print( 'CRITICAL ERROR: "' + text + '" is not a GPU machine: root@<host>:<port>', file = sys.stderr )
            sys.exit( 1 )
        machines.append( GpuMachine( number, dict( zip( ( 'user', 'host', 'port' ), match.groups() ) ), str( config[ 'private_key_file' ] ), run_folder ) )
    if not machines:
        print( 'CRITICAL ERROR: no GPU machine is named. Start the run with: bash RUN-workflow.sh root@<host>:<port> [ root@<host>:<port> ... ]', file = sys.stderr )
        sys.exit( 1 )

    # Shared out: the dataset with the most images still to do first, each to the machine with the fewest so far
    still_to_do = {}
    for row in rows:
        path, done = os.path.join( arguments.output_folder, row[ 'dataset_identifier' ] + '.jsonl' ), 0
        if os.path.exists( path ):
            with open( path, 'r' ) as input_file:
                done = sum( 1 for line in input_file if line.startswith( '{"image"' ) )
        still_to_do[ row[ 'dataset_identifier' ] ] = max( 0, len( images[ row[ 'dataset_identifier' ] ] ) - done )
    loads, share = { machine.number: 0 for machine in machines }, { machine.number: [] for machine in machines }
    for row in sorted( rows, key = lambda row: -still_to_do[ row[ 'dataset_identifier' ] ] ):
        number = min( loads, key = lambda number: ( loads[ number ], len( share[ number ] ) ) )
        loads[ number ] += still_to_do[ row[ 'dataset_identifier' ] ]
        share[ number ].append( row )
    say( 'Images still to do, per GPU machine: ' + ', '.join( str( loads[ machine.number ] ) for machine in machines ) )

    records, problems = {}, []
    with concurrent.futures.ThreadPoolExecutor( max_workers = len( machines ) ) as pool:
        jobs = { pool.submit( work_on, machine, share[ machine.number ], images, config, os.path.abspath( arguments.input_project_root ), run_folder, os.path.abspath( arguments.output_folder ) ): machine
                 for machine in machines if share[ machine.number ] }
        for job in concurrent.futures.as_completed( jobs ):
            machine = jobs[ job ]
            try:
                records[ machine.number ] = job.result()
                say( machine.name + ': finished. It can be stopped in the Runpod console now: it bills while it runs.' )
            except MachineProblem as problem:
                problems.append( machine.name + ': ' + str( problem ) )
                say( 'PROBLEM: ' + problems[ -1 ] )
    if problems:
        for problem in problems + [ 'Stop the machines in the Runpod console unless you are about to try again: they bill while they run.' ]:
            print( 'CRITICAL ERROR: ' + problem, file = sys.stderr )
        sys.exit( 1 )
    with open( arguments.output_record, 'w' ) as output_file:
        output_file.write( '# GPU machine record for this run\n\n- Recorded: ' + now_text() + '\n\n' + '\n\n'.join( records[ number ] for number in sorted( records ) ) )
    print( 'Results are in ' + arguments.output_folder + '. STOP THE PODS in the Runpod console now: they bill while they run.' )


if __name__ == '__main__':
    main()
