#!/usr/bin/env python3
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: for the tests, write a made-up Claude Code session transcript in which the AI asks a question and the human answers it, where RUN-record_human_approval.sh looks for it under a scratch home folder
# Human: Eric Edsinger
"""
Usage: python3 make_fake_session.py <scratch home> <project folder> <session identifier> "<the AI's question>" "<the human's answer>"
Appends to the session's transcript if it exists, so a test can add several questions and answers. Prints nothing.
The lines are shaped like Claude Code's own (type, message, timestamp), with a harness notice and a tool result in between,
which the tool must skip.
"""
import datetime
import json
import os
import sys

home, project, session, question, answer = sys.argv[ 1 : ]
folder = os.path.join( home, '.claude', 'projects', os.path.abspath( project ).replace( '/', '-' ).replace( '_', '-' ) )
os.makedirs( folder, exist_ok = True )
now = datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%dT%H:%M:%S.000Z' )
lines = [
    { 'type': 'assistant', 'timestamp': now, 'message': { 'model': 'a-model', 'content': [ { 'type': 'text', 'text': 'Here is where things stand.\n\n**' + question + '**' } ] } },
    { 'type': 'user', 'timestamp': now, 'message': { 'content': [ { 'type': 'tool_result', 'content': 'output of a tool' } ] } },
    { 'type': 'user', 'timestamp': now, 'message': { 'content': '<task-notification>a helper finished</task-notification>' } },
    { 'type': 'user', 'timestamp': now, 'message': { 'content': [ { 'type': 'text', 'text': answer } ] } },
]
with open( os.path.join( folder, session + '.jsonl' ), 'a', encoding = 'utf-8' ) as output_file:
    for line in lines:
        output_file.write( json.dumps( line ) + '\n' )
