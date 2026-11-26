#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 26 | Purpose: record a human's approval for a CABBAGE run (the AI's question and the human's answer, as asked and given), checked against the session's transcript, in the run's human_approvals.tsv; and check a run's approval before a step relies on it
# Human: Eric Edsinger
#
# Usage:
#     bash code/cabbage_RUN_tools/RUN-record_human_approval.sh <run_folder> <approval> "<given by>" "<the AI's question, as asked>" "<the human's answer, as given>"
#     bash code/cabbage_RUN_tools/RUN-record_human_approval.sh --check <run_folder> <approval>      (run by the steps; exit 0 only if the run has it)
# Example:
#     bash code/cabbage_RUN_tools/RUN-record_human_approval.sh analysis/phase_02-segmentation/step_01-sam3/step_01-sam3___new-all_training_images \
#         upload_to_rented_machines "Eric Edsinger" "May I send the 400 training images of this run to the two rented machines?" "yes"
#
# Approvals (each step says which it needs):
#     datasets_verified            phase 1 step 4: step 3's contact sheets of this manifest are right
#     upload_to_rented_machines    phase 2 step 1: these unpublished images may be sent to the rented machines (CONVENTIONS.md convention 26)
#     final_test                   phase 2 step 1: this run is the final test, so test recordings may be used
#
# Why (Eric, 2026-11-25, after a discussion among four sessions): an approval is a record of something that happened, not a
# setting that changes results, so it is kept out of START_HERE-human_config.yaml (which decides the settings number) in a
# table of its own, human_approvals.tsv in the run folder, left out of the code and settings numbers. Until 2026-11-25 the
# AI wrote approvals into the configuration itself, and nothing showed which of the human's words they rested on.
#
# How it is checked: run from an AI session (Claude Code sets CLAUDECODE=1 and CLAUDE_CODE_SESSION_ID), the tool reads that
# session's transcript, which Claude Code writes as the conversation goes. It records the approval only if the answer is
# part of one of the human's messages and the AI's message just before it holds the question: one specific question, then
# its answer, so that an "ok" to something else is never read as approval. --check reads the transcript again (or, later,
# the session's capture in ai_records/sessions/) each time a step relies on the approval. Whitespace, '*' and '`' are
# ignored in the comparison. Run by a person outside an AI session, nothing is checked, and the row says so.
#
# What it guards against: a mistake (an approval misread, or never given). Not an AI set on forging one: the AI runs as the
# human's user and could edit a live transcript or this table with a script. The lasting record is the session capture,
# which is checksummed and kept (CONVENTIONS.md convention 13). The AI's file tools may not edit human_approvals.tsv
# (.claude/settings.json). A run that has finished is not changed (convention 39): approvals are recorded before it runs.

set -euo pipefail

usage() {
    echo "Usage: bash $0 <run_folder> <approval> \"<given by>\" \"<the AI's question, as asked>\" \"<the human's answer, as given>\""
    echo "       bash $0 --check <run_folder> <approval>"
    exit 1
}
mode=record
if [ "${1:-}" = "--check" ]; then
    mode=check
    shift
    [ "$#" -eq 2 ] || usage
else
    [ "$#" -eq 5 ] || usage
fi
[ -d "$1" ] || { echo "ERROR: no such run folder: $1"; exit 1; }
run_folder="$( cd "$1" && pwd )"
project_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )/../.." && pwd )"
shift

python3 - "${mode}" "${project_folder}" "${run_folder}" "$@" <<'PYTHON'
import datetime
import glob
import gzip
import hashlib
import json
import os
import re
import sys

mode, project_folder, run_folder, approval = sys.argv[ 1 : 5 ]
TABLE_NAME = 'human_approvals.tsv'
APPROVALS = {
    'datasets_verified': "step 3's contact sheets of this manifest are right (phase 1 step 4)",
    'upload_to_rented_machines': 'these unpublished images may be sent to the rented machines (phase 2 step 1; convention 26)',
    'final_test': 'this run is the final test, so test recordings may be used (phase 2 step 1)',
}
HEADERS = [
    'approval (what the human approved)',
    'given_by (the human who gave it)',
    "question (the AI's question, as asked, on one line)",
    "answer (the human's reply, as given, on one line)",
    'session_identifier (the AI session in which it was given)',
    'answer_time (when the human replied, UTC)',
    "answer_line (the line of the session's transcript that holds the reply)",
    'recorded_by (ai_session, or person_outside_an_ai_session)',
    'recorded_at (when this row was written, UTC)',
    'check (how the question and the answer were found)',
    'transcript (the file read, and its SHA-256 then)',
]
table_path = os.path.join( run_folder, TABLE_NAME )


def stop( lines ):
    for line in lines:
        print( 'ERROR: ' + line, file = sys.stderr )
    sys.exit( 1 )


def one_line( text ):
    return re.sub( r'\s+', ' ', text ).strip()


def comparable( text ):
    text = text.replace( '‘', "'" ).replace( '’', "'" ).replace( '“', '"' ).replace( '”', '"' )
    return one_line( re.sub( r'[*`]', '', text ) )


def utc_text( timestamp ):
    when = datetime.datetime.fromisoformat( timestamp.replace( 'Z', '+00:00' ) ).astimezone( datetime.timezone.utc )
    return when.strftime( '%Y-%m-%d %H:%M:%S UTC' )


def session_folders():
    """Where Claude Code keeps this project's transcripts (as code/ai_records_tools/002_ai-python-notebook_reminder.py finds them)."""
    return [ os.path.expanduser( '~/.claude/projects/' + folder.replace( '/', '-' ).replace( '_', '-' ) )
             for folder in ( project_folder, os.path.dirname( project_folder ) ) ]


def transcript_of( session ):
    """The session's live transcript, or else its newest capture in ai_records/sessions/ (the AI records)."""
    for folder in session_folders():
        path = os.path.join( folder, session + '.jsonl' )
        if os.path.isfile( path ):
            return path
    captures = sorted( glob.glob( os.path.join( project_folder, 'ai_records', 'sessions', '*-' + session[ : 8 ] + '.jsonl.gz' ) ) )
    return captures[ -1 ] if captures else None


def turns_of( path ):
    """The conversation, as code/ai_records_tools/001_ai-python-make_notebook_entry.py reads it: the human's messages and the
    AI's visible text between them (helper agents, harness notices, slash commands and compaction summaries left out)."""
    turns = []
    opener = gzip.open if path.endswith( '.gz' ) else open
    with opener( path, 'rt', encoding = 'utf-8' ) as input_file:
        for line_number, line in enumerate( input_file, 1 ):
            try:
                record = json.loads( line )
            except ValueError:
                continue
            message = record.get( 'message' )
            if record.get( 'isSidechain' ) or record.get( 'isMeta' ) or record.get( 'isCompactSummary' ) or not isinstance( message, dict ):
                continue
            if record.get( 'type' ) == 'assistant':
                if message.get( 'model' ) == '<synthetic>':
                    continue
                texts = [ block.get( 'text', '' ) for block in message.get( 'content', [] ) if isinstance( block, dict ) and block.get( 'type' ) == 'text' ]
                text = '\n'.join( text for text in texts if text.strip() )
                if not text:
                    continue
                if turns and turns[ -1 ][ 'role' ] == 'ai':
                    turns[ -1 ][ 'text' ] += '\n' + text
                else:
                    turns.append( { 'role': 'ai', 'text': text, 'line': line_number, 'time': record.get( 'timestamp', '' ) } )
            elif record.get( 'type' ) == 'user':
                content = message.get( 'content' )
                if isinstance( content, list ):
                    content = '\n'.join( block.get( 'text', '' ) for block in content if isinstance( block, dict ) and block.get( 'type' ) == 'text' )
                content = re.sub( r'<system-reminder.*?</system-reminder>', '', content or '', flags = re.S ).strip()
                if not content or content.startswith( ( '<task-notification>', '<command-name>', '<local-command-stdout>', '<local-command-caveat>' ) ):
                    continue
                turns.append( { 'role': 'human', 'text': content, 'line': line_number, 'time': record.get( 'timestamp', '' ) } )
    return turns


def checksum( path ):
    digest = hashlib.sha256()
    with open( path, 'rb' ) as input_file:
        for block in iter( lambda: input_file.read( 1048576 ), b'' ):
            digest.update( block )
    return digest.hexdigest()


def shown( path ):
    home = os.path.expanduser( '~' )
    return '~' + path[ len( home ) : ] if path.startswith( home + os.sep ) else os.path.relpath( path, project_folder )


def read_rows():
    if not os.path.exists( table_path ):
        return []
    with open( table_path, 'r', encoding = 'utf-8' ) as input_file:
        input_file.readline()
        return [ line.rstrip( '\n' ).split( '\t' ) for line in input_file if line.strip() ]


if approval not in APPROVALS:
    stop( [ 'Not an approval CABBAGE knows: ' + approval + '. They are: ' + ', '.join( sorted( APPROVALS ) ) + '.' ] )
if not os.path.isfile( os.path.join( run_folder, 'copied_from_template.tsv' ) ):
    stop( [ run_folder + ' is not a run folder (it has no copied_from_template.tsv). Approvals are recorded in a run copied into analysis/.' ] )

if mode == 'check':
    rows = [ row for row in read_rows() if row and row[ 0 ] == approval ]
    if not rows:
        stop( [ 'This run has no ' + approval + ' approval (' + APPROVALS[ approval ] + ').',
                'The AI asks the human one specific question, and once the human has answered, records it:',
                '  bash code/cabbage_RUN_tools/RUN-record_human_approval.sh ' + os.path.relpath( run_folder, project_folder ) + ' ' + approval + ' "<given by>" "<the question, as asked>" "<the answer, as given>"' ] )
    row = rows[ -1 ]
    if len( row ) != len( HEADERS ):
        stop( [ TABLE_NAME + ' has a row of ' + str( len( row ) ) + ' columns, not ' + str( len( HEADERS ) ) + ': it was not written by this tool.' ] )
    given_by, question, answer, session, answer_time, answer_line, recorded_by = row[ 1 : 8 ]
    if recorded_by == 'person_outside_an_ai_session':
        print( approval + ': given by ' + given_by + ', recorded by a person outside an AI session (' + row[ 8 ] + '); not checked against a transcript.' )
        sys.exit( 0 )
    path = transcript_of( session )
    if path is None:
        stop( [ approval + ': the transcript of session ' + session + ' was not found (neither the live one nor a capture in ai_records/sessions/), so the approval cannot be checked.' ] )
    turns = turns_of( path )
    position = next( ( index for index, turn in enumerate( turns ) if turn[ 'role' ] == 'human' and str( turn[ 'line' ] ) == answer_line ), None )
    if ( position is None or comparable( answer ) not in comparable( turns[ position ][ 'text' ] ) or position == 0
         or turns[ position - 1 ][ 'role' ] != 'ai' or comparable( question ) not in comparable( turns[ position - 1 ][ 'text' ] ) ):
        stop( [ approval + ': the question and the answer recorded are not at line ' + answer_line + ' of the transcript of session ' + session + ' (' + shown( path ) + ').',
                'The approval does not stand. The AI asks the human again and records the answer with this tool.' ] )
    print( approval + ': given by ' + given_by + ', ' + answer_time + ', in session ' + session[ : 8 ] + '; checked against its transcript (' + shown( path ) + ', line ' + answer_line + ').' )
    sys.exit( 0 )

# --- Record ---
given_by, question, answer = sys.argv[ 5 : 8 ]
if any( character in given_by for character in '\t\n' ) or not given_by.strip():
    stop( [ 'Who gave the approval is a name, without tabs or line breaks.' ] )
if not comparable( question ) or not comparable( answer ):
    stop( [ 'The question and the answer are both needed, exactly as they were asked and given.' ] )
if glob.glob( os.path.join( run_folder, 'output', '*-output', '*-run_log.md' ) ):
    stop( [ 'This run has finished (it has a run log), so nothing is added to it (CONVENTIONS.md convention 39).',
            'Approvals are recorded before a run starts. Copy a new run folder from the template.' ] )
now_text = datetime.datetime.now( datetime.timezone.utc ).strftime( '%Y-%m-%d %H:%M:%S UTC' )
if os.environ.get( 'CLAUDECODE' ) == '1':
    session = os.environ.get( 'CLAUDE_CODE_SESSION_ID', '' )
    if not session:
        stop( [ 'Run from an AI session, but the session is not known (CLAUDE_CODE_SESSION_ID is empty), so its transcript cannot be read.' ] )
    path = transcript_of( session )
    if path is None:
        stop( [ 'The transcript of this session (' + session + ') was not found in ' + ' or '.join( shown( folder ) for folder in session_folders() ) + '.' ] )
    turns = turns_of( path )
    matches = [ index for index, turn in enumerate( turns ) if turn[ 'role' ] == 'human' and comparable( answer ) in comparable( turn[ 'text' ] )
                and index > 0 and turns[ index - 1 ][ 'role' ] == 'ai' and comparable( question ) in comparable( turns[ index - 1 ][ 'text' ] ) ]
    if not matches:
        answered = sum( 1 for turn in turns if turn[ 'role' ] == 'human' and comparable( answer ) in comparable( turn[ 'text' ] ) )
        asked = sum( 1 for turn in turns if turn[ 'role' ] == 'ai' and comparable( question ) in comparable( turn[ 'text' ] ) )
        stop( [ 'Not recorded: the answer was not found as part of a message of the human\'s right after the AI\'s message with the question, in this session\'s transcript.',
                'Found: the question in ' + str( asked ) + ' of the AI\'s messages; the answer in ' + str( answered ) + ' of the human\'s messages.',
                'Give both exactly as they were written. If the human answered later, or in other words, the AI asks again and records that answer.' ] )
    turn = turns[ matches[ -1 ] ]
    row = [ approval, given_by.strip(), one_line( question ), one_line( answer ), session, utc_text( turn[ 'time' ] ), str( turn[ 'line' ] ), 'ai_session', now_text,
            'found_in_transcript: the answer is part of the human\'s message at line ' + str( turn[ 'line' ] ) + ', right after the AI\'s message with the question',
            shown( path ) + ', SHA-256 ' + checksum( path ) ]
else:
    row = [ approval, given_by.strip(), one_line( question ), one_line( answer ), 'status_not_applicable', now_text, 'status_not_applicable',
            'person_outside_an_ai_session', now_text, 'not_checked_outside_an_ai_session', 'status_not_applicable' ]
new_table = not os.path.exists( table_path )
with open( table_path, 'a', encoding = 'utf-8' ) as output_file:
    if new_table:
        output_file.write( '\t'.join( HEADERS ) + '\n' )
    output_file.write( '\t'.join( row ) + '\n' )
print( 'Recorded in ' + os.path.relpath( table_path, project_folder ) + ': ' + approval + ', given by ' + row[ 1 ] + ' (' + row[ 5 ] + ')' +
       ( '; found in the transcript of session ' + row[ 4 ][ : 8 ] + ', line ' + row[ 6 ] if row[ 7 ] == 'ai_session' else '; recorded outside an AI session, not checked' ) + '.' )
PYTHON
