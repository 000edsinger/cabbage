#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 17 | Purpose: send the listed images and videos, without their metadata, to the rented GPU machines, set up SAM 3 there, run script 003, bring the results back as they come, and record the machines
# Human: Eric Edsinger
# 2026-11-26: checks the human's approval of sending the images, the run's upload_to_rented_machines (RUN-record_human_approval.sh --check), just before anything is sent (Eric, 2026-11-25).
# 2026-11-25: uses the pod's own Hugging Face folder (HF_HOME), which an SSH connection doesn't know by itself; found on the first real pod.
# 2026-11-24: rewritten for phase 1's prepared datasets: videos, several machines, results brought back as they come, carrying on after a stop, no metadata sent.

"""
CABBAGE phase 2, step 1, script 002: segment on the GPU machines

For non-programmers: the analysis machine may have no usable GPU, so this script does the GPU part on one or more rented
machines (Runpod pods) over SSH. The machines are named when the run is started (RUN-workflow.sh root@<host>:<port> ...), not
in the configuration: their addresses can change, and are no setting of the analysis. The datasets are shared out between them
so that each has about the same number of images still to do; a dataset stays on one machine. For each machine, all at the same time:

  1. Check that the machine answers and has a GPU, and that the human approved the upload.
  2. Set up SAM 3 there (Python 3.12, with uv). It is kept on the machine and used again.
  3. Check that its Hugging Face login can download SAM 3. The human logs in on the machine; no token is ever stored here.
  4. Send the images and videos of its datasets. Images are sent without their metadata (no location, camera or time): the
     picture itself is sent exactly as it is. Videos that hold a location were refused by script 001.
  5. Start script 003 there. It keeps running if the connection is lost.
  6. Bring the results back every minute or so, until it has finished. A connection that fails is tried again for ten minutes.
  7. Record the machine, its GPU, the software and the exact SAM 3 checkpoint.

If a machine stops, start it again, or another one, or more of them, and run RUN-workflow.sh again with their addresses: what
came back is sent to the machines, and only the images not yet done are done. Stop the pods afterwards: they bill while they run.

Usage (normally called by the Snakefile, from the run folder):
    python3 002-python-segment_on_gpu_machines.py --input_project_root ../../../.. --input_config START_HERE-human_config.yaml \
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
SAM3_SCRIPT = '003-python-segment_with_sam3.py'
REQUIREMENTS_FILE = 'sam3_gpu_requirements.txt'
SECONDS_BETWEEN_LOOKS = float( os.environ.get( 'CABBAGE_SECONDS_BETWEEN_LOOKS', '60' ) )   # shorter in the tests
LONGEST_WITHOUT_CONNECTION = 600
# A pod may keep its Hugging Face login and downloads in a folder of its own choice (HF_HOME, set for the pod as a whole)
POD_ENVIRONMENT = 'HF_HOME="$( { tr "\\0" "\\n" < /proc/1/environ; } 2> /dev/null | sed -n "s/^HF_HOME=//p" | tail -n 1 )"; if [ -n "$HF_HOME" ]; then export HF_HOME; else unset HF_HOME; fi; '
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
    python = remote + '/environment/bin/python'

    # 1. It answers, and has a GPU
    machine.run( 'true', 'Cannot reach it at ' + machine.address + ' port ' + machine.port + '. Is the pod running? Are host and port those under "SSH over exposed TCP"? Is the public half of the key added in Runpod?' )
    gpu = machine.run( 'nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader', 'nvidia-smi failed: no usable NVIDIA GPU.' ).strip()
    say( machine.name + ': ' + gpu )

    # 2. SAM 3's environment
    machine.run( 'mkdir -p ' + quoted + '/scripts ' + quoted_run + '/inputs ' + quoted_run + '/results && (command -v rsync > /dev/null || (apt-get update -qq && apt-get install -y -qq rsync))', 'Could not prepare its working folder (or install rsync).' )
    for name in ( REQUIREMENTS_FILE, SAM3_SCRIPT ):
        machine.send( os.path.join( run_folder, name ), remote + '/scripts/' )
    say( machine.name + ': setting up SAM 3 (a few minutes the first time)' )
    machine.run( 'set -e; cd ' + quoted + '; command -v uv > /dev/null || python3 -m pip install --quiet uv; [ -x environment/bin/python ] || uv venv --python 3.12 environment; '
                 'uv pip install --quiet --python environment/bin/python --extra-index-url ' + PYTORCH_INDEX + ' --index-strategy unsafe-best-match -r scripts/' + REQUIREMENTS_FILE, 'Setting up SAM 3 failed.' )

    # 3. Hugging Face
    machine.run( shlex.quote( python ) + ' -c "from huggingface_hub import whoami; whoami()"',
                 'It is not logged in to Hugging Face. The human logs in on the machine: ' + remote + '/environment/bin/hf auth login, and pastes a token there. The token never goes into any file here.' )
    machine.run( shlex.quote( python ) + ' -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id=\'facebook/sam3\', filename=\'config.json\')"',
                 'Its Hugging Face account cannot download facebook/sam3. Is it the account that was granted access, and does the token allow gated repositories?' )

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
        json.dump( { 'prompts': config[ 'segmentation' ][ 'text_prompts' ], 'threshold': float( config[ 'segmentation' ][ 'confidence_threshold' ] ), 'crops': config.get( 'crops' ) or [], 'tasks': tasks }, output_file )
    machine.send( plan_path, remote_run + '/tasks.json' )
    for task in tasks:   # what came back in an earlier attempt, where this machine does not have it
        earlier = os.path.join( results_folder, task[ 'dataset' ] + '.jsonl' )
        if os.path.exists( earlier ):
            machine.send( earlier, remote_run + '/results/', [ '--ignore-existing' ] )
    say( machine.name + ': sent %d datasets, %d images' % ( len( tasks ), sum( len( task[ 'images' ] ) for task in tasks ) ) )

    # 5. Start script 003, after stopping one still running from an earlier attempt (it may have had other datasets; its results stay)
    start = ( 'cd ' + quoted_run + '; if [ -f process_number ]; then kill -- -$(cat process_number) 2> /dev/null; sleep 1; fi; rm -f exit_code; '
              'nohup setsid sh -c ' + shlex.quote( shlex.quote( python ) + ' ' + quoted + '/scripts/' + SAM3_SCRIPT + ' --input_tasks tasks.json --output_folder results > log.txt 2>&1; echo $? > exit_code' ) +
              ' > /dev/null 2>&1 < /dev/null & echo $! > process_number; echo started' )
    say( machine.name + ': SAM 3 ' + machine.run( start, 'SAM 3 could not be started.' ).strip() )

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
            raise MachineProblem( 'SAM 3 stopped' + ( ' (exit code ' + state + ')' if state.isdigit() else '' ) + '. What came back is kept. Its log ends: ' + log.replace( '\n', ' | ' ) )

    # 7. Record the machine
    record = machine.run( 'cd ' + quoted + '; echo "## GPU"; nvidia-smi; echo "## Operating system"; head -2 /etc/os-release; uname -r; echo "## Python"; environment/bin/python --version; echo "## uv"; uv --version; '
                          'echo "## Checkpoint (facebook/sam3, sam3.pt): path in the Hugging Face cache (includes the revision) and SHA-256"; '
                          'path=$(environment/bin/python -c "from huggingface_hub import hf_hub_download; print(hf_hub_download(repo_id=\'facebook/sam3\', filename=\'sam3.pt\'))"); echo "$path"; readlink -f "$path"; sha256sum "$(readlink -f "$path")" | cut -d " " -f 1; '
                          'echo "## ffmpeg"; $(environment/bin/python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())") -version | head -1; echo "## Installed packages"; uv pip freeze --python environment/bin/python; echo "## Log of script 003"; cat ' + quoted_run + '/log.txt',
                          'Recording the machine failed.' )
    return '# ' + machine.name + '\n\n- Machine: a rented pod, port ' + machine.port + '\n- GPU: ' + gpu + '\n- Datasets: ' + ', '.join( row[ 'dataset_identifier' ] for row in rows ) + '\n- Time, all stages: ' + str( round( time.time() - began ) ) + ' seconds\n\n' + record


def main():
    parser = argparse.ArgumentParser( description = 'Run SAM 3 on the rented GPU machines' )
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
