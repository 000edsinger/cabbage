#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: send step 2's training set to a rented GPU machine, set up YOLO there, run script 003 (training, then outlines found in the validation images), bring the results back, and record the machine
# Human: Eric Edsinger
# The machine's handling is phase 2 step 1's (script 002), for one machine.

"""
CABBAGE phase 2, step 3, script 002: train on the GPU machine

For non-programmers: the analysis machine has no usable GPU, so the training runs on a rented machine (a Runpod pod) over SSH,
named when the run is started (RUN-workflow.sh root@<host>:<port>). In order:

  1. Check that the human approved sending the training images to the rented machine (the run's upload_to_rented_machines
     approval, convention 44), that the machine answers, and that it has a GPU.
  2. Set up YOLO there (Python 3.12, with uv; the versions pinned in yolo_gpu_requirements.txt).
  3. Send the training set: the images (PNG, without metadata, as step 2 wrote them) and their outlines.
  4. Start script 003 there. It keeps running if the connection is lost.
  5. Every minute or so, report the training's progress, until it has finished; then bring everything back: the best model, the
     scores of each round, Ultralytics' own plots, the scores on the validation images, and the outlines it found there.
  6. Record the machine, its GPU and the software.

If the machine stops, run RUN-workflow.sh again with the address of a running one: the training starts again from the beginning
(it takes minutes, not hours, for a set this size). Stop the pod afterwards: it bills while it runs.

Usage (normally called by the Snakefile, from the run folder):
    python3 002-python-train_on_gpu_machine.py --input_project_root <project> --input_config START_HERE-human_config.yaml --input_images <001's table>
        --output_folder output/2-output/2-<labels>-results --output_record output/2-output/2-gpu_machine_record.txt
"""

import argparse
import datetime
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time

import yaml

PYTORCH_INDEX = 'https://download.pytorch.org/whl/cu128'
YOLO_SCRIPT = '003-python-train_and_predict_yolo.py'
REQUIREMENTS_FILE = 'yolo_gpu_requirements.txt'
SECONDS_BETWEEN_LOOKS = float( os.environ.get( 'CABBAGE_SECONDS_BETWEEN_LOOKS', '60' ) )
LONGEST_WITHOUT_CONNECTION = 600
POD_ENVIRONMENT = ''
print_lock = threading.Lock()
HANDOFF = os.path.join( 'analysis', 'phase_02-segmentation', 'output_to_input', 'step_02-correct_segmentation' )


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


def say( text ):
    with print_lock:
        print( text, flush = True )


def now_text():
    return datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' )


def main():
    parser = argparse.ArgumentParser()
    for name in ( 'project_root', 'config', 'images' ):
        parser.add_argument( '--input_' + name, required = True )
    parser.add_argument( '--output_folder', required = True )
    parser.add_argument( '--output_record', required = True )
    arguments = parser.parse_args()
    run_folder = os.path.abspath( os.path.dirname( arguments.input_config ) or '.' )
    project_root = os.path.abspath( arguments.input_project_root )
    with open( arguments.input_config ) as input_file:
        config = yaml.safe_load( input_file )
    labels = str( config[ 'datasets' ][ 0 ][ 'dataset_identifier' ] )
    approval = subprocess.run( [ 'bash', os.path.join( project_root, 'code', 'cabbage_RUN_tools', 'RUN-record_human_approval.sh' ), '--check', run_folder, 'upload_to_rented_machines' ], capture_output = True, text = True )
    if approval.returncode != 0:
        print( approval.stderr.strip(), file = sys.stderr )
        sys.exit( 'CRITICAL ERROR: the human has not approved sending the training images to the rented machine (CONVENTIONS.md convention 26).' )
    print( approval.stdout.strip() )
    addresses = os.environ.get( 'CABBAGE_GPU_MACHINES', '' ).split()
    if len( addresses ) != 1 or not re.match( r'^([a-z_][a-z0-9_-]*)@([A-Za-z0-9.-]+):([0-9]+)$', addresses[ 0 ] ):
        sys.exit( 'CRITICAL ERROR: name one GPU machine: bash RUN-workflow.sh root@<host>:<port>' )
    user, host, port = re.match( r'^([a-z_][a-z0-9_-]*)@([A-Za-z0-9.-]+):([0-9]+)$', addresses[ 0 ] ).groups()
    machine = GpuMachine( 1, { 'user': user, 'host': host, 'port': port }, str( config[ 'private_key_file' ] ), run_folder )
    began = time.time()
    remote = str( config[ 'remote_folder' ] ).rstrip( '/' )
    remote_run = remote + '/runs/' + os.path.basename( run_folder )
    quoted, quoted_run = shlex.quote( remote ), shlex.quote( remote_run )
    python = remote + '/yolo_environment/bin/python'
    try:
        # 1. It answers, and has a GPU
        machine.run( 'true', 'Cannot reach it at ' + machine.address + ' port ' + machine.port + '. Is the pod running? Are host and port those under "SSH over exposed TCP"? Is the public half of the key added?' )
        gpu = machine.run( 'nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader', 'nvidia-smi failed: no usable NVIDIA GPU.' ).strip()
        say( machine.name + ': ' + gpu )
        # 2. YOLO's environment
        machine.run( 'mkdir -p ' + quoted + '/scripts ' + quoted_run + ' && (command -v rsync > /dev/null || (apt-get update -qq && apt-get install -y -qq rsync)) && (python3 -c "import cv2" 2> /dev/null; command -v ldconfig > /dev/null && (ldconfig -p | grep -q libGL.so.1 || (apt-get update -qq && apt-get install -y -qq libgl1 libglib2.0-0)) || true)',
                     'Could not prepare its working folder (or install rsync).' )
        for name in ( REQUIREMENTS_FILE, YOLO_SCRIPT ):
            machine.send( os.path.join( run_folder, name ), remote + '/scripts/' )
        say( machine.name + ': setting up YOLO (a few minutes the first time)' )
        machine.run( 'set -e; cd ' + quoted + '; command -v uv > /dev/null || python3 -m pip install --quiet uv; [ -x yolo_environment/bin/python ] || uv venv --python 3.12 yolo_environment; '
                     'uv pip install --quiet --python yolo_environment/bin/python --extra-index-url ' + PYTORCH_INDEX + ' --index-strategy unsafe-best-match -r scripts/' + REQUIREMENTS_FILE, 'Setting up YOLO failed.' )
        # 3. The training set, and the files script 003 reads
        training_set = os.path.join( project_root, HANDOFF, labels, '2-' + labels + '-training_set' )
        machine.send( os.path.realpath( training_set ) + '/', remote_run + '/data/', [ '--delete', '--exclude', 'classes.yaml' ] )
        with open( os.path.join( training_set, 'classes.yaml' ) ) as input_file:
            names = yaml.safe_load( input_file )[ 'names' ]
        os.makedirs( arguments.output_folder, exist_ok = True )
        data_path, settings_path = os.path.join( arguments.output_folder, 'data.yaml' ), os.path.join( arguments.output_folder, 'settings.json' )
        with open( data_path, 'w' ) as output_file:
            yaml.safe_dump( { 'path': remote_run + '/data', 'train': 'images/train', 'val': 'images/val', 'names': names }, output_file )
        with open( settings_path, 'w' ) as output_file:
            json.dump( config[ 'yolo' ], output_file, indent = 1 )
        machine.send( data_path, remote_run + '/data/data.yaml' )
        machine.send( settings_path, remote_run + '/settings.json' )
        say( machine.name + ': sent the training set' )
        # 4. Start script 003, after stopping one still running from an earlier attempt
        start = ( 'cd ' + quoted_run + '; if [ -f process_number ]; then kill -- -$(cat process_number) 2> /dev/null; sleep 1; fi; rm -rf exit_code results; '
                  'nohup setsid sh -c ' + shlex.quote( shlex.quote( python ) + ' ' + quoted + '/scripts/' + YOLO_SCRIPT + ' --input_settings settings.json --input_data data/data.yaml --output_folder results > log.txt 2>&1; echo $? > exit_code' ) +
                  ' > /dev/null 2>&1 < /dev/null & echo $! > process_number; echo started' )
        say( machine.name + ': YOLO ' + machine.run( start, 'YOLO could not be started.' ).strip() )
        # 5. Progress, until it has finished; then everything back
        last_contact, epochs = time.time(), int( config[ 'yolo' ][ 'epochs' ] )
        while True:
            time.sleep( SECONDS_BETWEEN_LOOKS )
            try:
                answer = machine.run( 'cd ' + quoted_run + '; cat exit_code 2> /dev/null || ( kill -0 $(cat process_number) 2> /dev/null && echo running || ( sleep 2; cat exit_code 2> /dev/null || echo gone ) ); '
                                      'tail -n +2 results/train/results.csv 2> /dev/null | wc -l', 'No answer.' ).splitlines()
            except MachineProblem:
                if time.time() - last_contact > LONGEST_WITHOUT_CONNECTION:
                    raise MachineProblem( 'No connection for ten minutes. Run RUN-workflow.sh again to start the training again.' )
                say( machine.name + ': no connection; trying again' )
                continue
            last_contact = time.time()
            state, done = answer[ 0 ].strip(), answer[ 1 ].strip()
            say( machine.name + ': epoch ' + done + ' of at most ' + str( epochs ) + ' (' + now_text() + ')' )
            if state == '0':
                break
            if state != 'running':
                log = machine.run( 'tail -n 12 ' + quoted_run + '/log.txt', 'The log cannot be read.' ).strip()
                raise MachineProblem( 'YOLO stopped' + ( ' (exit code ' + state + ')' if state.isdigit() else '' ) + '. Its log ends: ' + log.replace( '\n', ' | ' ) )
        if not machine.bring( remote_run + '/results/', arguments.output_folder + '/' ) or not machine.bring( remote_run + '/log.txt', os.path.join( arguments.output_folder, 'log.txt' ) ):
            raise MachineProblem( 'The results could not be brought back.' )
        # 6. Record the machine
        record = machine.run( 'cd ' + quoted + '; echo "## GPU"; nvidia-smi; echo "## Operating system"; head -2 /etc/os-release; uname -r; echo "## Python"; yolo_environment/bin/python --version; echo "## uv"; uv --version; '
                              'echo "## Starting model (as downloaded) and its SHA-256"; sha256sum ' + quoted_run + '/*.pt 2> /dev/null || find / -name ' + shlex.quote( str( config[ 'yolo' ][ 'starting_model' ] ) ) + ' -newer ' + quoted_run + '/settings.json 2> /dev/null | head -n 1 | xargs -r sha256sum; '
                              'echo "## Installed packages"; uv pip freeze --python yolo_environment/bin/python', 'Recording the machine failed.' )
    except MachineProblem as problem:
        print( 'CRITICAL ERROR: ' + machine.name + ': ' + str( problem ), file = sys.stderr )
        print( 'CRITICAL ERROR: Stop the machine in the Runpod console unless you are about to try again: it bills while it runs.', file = sys.stderr )
        sys.exit( 1 )
    say( machine.name + ': finished. It can be stopped in the Runpod console now: it bills while it runs.' )
    with open( arguments.output_record, 'w' ) as output_file:
        output_file.write( '# GPU machine record for this run\n\n- Recorded: ' + now_text() + '\n\n# ' + machine.name + '\n\n- Machine: a rented pod, port ' + machine.port + '\n- GPU: ' + gpu +
                           '\n- Time, all stages: ' + str( round( time.time() - began ) ) + ' seconds\n\n' + record )


if __name__ == '__main__':
    main()
