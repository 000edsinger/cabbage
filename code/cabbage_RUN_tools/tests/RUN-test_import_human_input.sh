#!/usr/bin/env bash
# AI: Claude Code | Opus 5.5 | 2026 November 20 | Purpose: tests of code/cabbage_RUN_tools/RUN-import_human_input.sh in scratch
# projects: the table and image sets, numbering, identity by checksum, links, the layout and the two series, --verify,
# other projects, and the locked folders. Each run's output is compared with expected_output.txt, and explicit checks
# (ASSERT lines) must all pass.
# Human: Eric Edsinger
# History:
#   2026-11-20  Written in /tmp during the import rework (Eric's decisions of 2026-11-19 and 2026-11-20), then moved
#               here after the first review (ai_records/reviews/2026-11-20_restructures-*), with assertions, the
#               reference output, and new cases for locks under failure, signals, symlinked folders and the record.
#   2026-11-22  K21: a name with a tab stops the import (reviews of 2026-11-22).
#
# Usage, from anywhere (it writes only in a scratch folder under /tmp, removed at the end):
#     bash code/cabbage_RUN_tools/tests/RUN-test_import_human_input.sh                     run; exit 0 only if all passes
#     bash code/cabbage_RUN_tools/tests/RUN-test_import_human_input.sh --update-expected   after reviewing a changed output,
#                                                                                        make it the new reference
#     add --keep to keep the scratch folder for inspection
set -u
tests_folder="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
repository_folder="$( cd "${tests_folder}/../../.." && pwd )"
update_expected=0; keep_scratch=0
for argument in "$@"; do
    case "${argument}" in
        --update-expected) update_expected=1 ;;
        --keep) keep_scratch=1 ;;
        *) echo "Usage: bash $0 [--update-expected] [--keep]"; exit 2 ;;
    esac
done
if [ "${RUN_TEST_INNER:-0}" != 1 ]; then
    # outer run: run the cases once, save the output, compare it with the reference
    output_file="$( mktemp /tmp/cabbage_import_tests-output-XXXXXX.txt )"
    RUN_TEST_INNER=1 bash "${BASH_SOURCE[0]}" "$@" > "${output_file}" 2>&1
    normalize() { sed -E 's#/tmp/cabbage_import_tests-[A-Za-z0-9]+#SCRATCH#g; s/[0-9]{8}_[0-9]{6}/STAMP/g; s/20[0-9]{2}-[0-9]{2}-[0-9]{2} [0-9:]{8} UTC/TIME/g; s/[0-9]{10}\.[0-9]{9}/SECONDS/g; s/[0-9a-f]{64}/SHA/g; s/[0-9a-f]{40}/COMMIT/g' "$1"; }
    failed_assertions=$( grep -c '^ *ASSERT FAILED' "${output_file}" )
    if [ "${update_expected}" = 1 ]; then
        normalize "${output_file}" > "${tests_folder}/expected_output.txt"
        echo "Reference updated: ${tests_folder}/expected_output.txt ($( grep -c '^== ' "${tests_folder}/expected_output.txt" ) cases). Review the change with git diff before committing."
    fi
    if diff <( normalize "${tests_folder}/expected_output.txt" ) <( normalize "${output_file}" ) > /dev/null; then
        same=yes
    else
        same=no
        echo "Output differs from expected_output.txt (first differences):"
        diff <( normalize "${tests_folder}/expected_output.txt" ) <( normalize "${output_file}" ) | head -30
    fi
    echo "Cases: $( grep -c '^== ' "${output_file}" ); assertions passed: $( grep -c '^ *ASSERT ok' "${output_file}" ), failed: ${failed_assertions}; output as expected: ${same}. Full output: ${output_file}"
    [ "${failed_assertions}" = 0 ] && [ "${same}" = yes ] && exit 0
    exit 1
fi

base="$( mktemp -d /tmp/cabbage_import_tests-XXXXXX )"
new_script="${repository_folder}/code/cabbage_RUN_tools/RUN-import_human_input.sh"
old_script="${base}/original-RUN-import_outside_data.sh"   # the tool before 2026-11-20, for the old-map case T12
git -C "${repository_folder}" show a23195f:code/cababa_RUN_tools/RUN-import_outside_data.sh > "${old_script}"   # the path as it was in that commit
tab=$'\t'
assertions_failed=0
assert_that() {   # $1 = what is checked; the rest = a command that must succeed
    local description="$1"; shift
    if "$@"; then echo "     ASSERT ok: ${description}"; else echo "     ASSERT FAILED: ${description}"; assertions_failed=$(( assertions_failed + 1 )); fi
}
is_locked() { [ -z "$( find "$1" -maxdepth 0 -perm /222 )" ]; }
is_unlocked() { [ -n "$( find "$1" -maxdepth 0 -perm /222 )" ]; }

make_project() {   # $1 = project folder, $2 = script to install
    [ -d "$1" ] && chmod -R u+w "$1"
    rm -rf "$1"
    mkdir -p "$1/code/cabbage_RUN_tools" "$1/human/input/added/outside_data"
    cp "$2" "$1/code/cabbage_RUN_tools/RUN-import_human_input.sh"
    local u="$1/human/input/added/outside_data"
    mkdir -p "$u/folder one" "$u/folder two" "$u/timelapse A" "$u/timelapse B" "$u/timelapse C"
    echo "video one" > "$u/folder one/clip 1.MOV"
    echo "video two" > "$u/folder two/clip 1.MOV"
    echo "notes" > "$u/folder two/notes.txt"
    for i in $( seq -w 1 11 ); do echo "A $i" > "$u/timelapse A/IMG_00$i.jpg"; done
    echo "A png" > "$u/timelapse A/IMG_0099.png"
    for i in 1 2 3; do echo "B $i" > "$u/timelapse B/frame $i.JPG"; done
    echo "C 1" > "$u/timelapse C/c1.tif"; echo "C 2" > "$u/timelapse C/c2.jpeg"; echo "junk" > "$u/timelapse C/.DS_Store"
}
use_project() { project="$1"; imported="${project}/human/input/imported"; outside_data="${project}/human/input/added/outside_data"; added="${project}/human/input/added"; }
run() { echo "\$ import $*"; bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" "$@" 2>&1 | sed 's/^/    /'; echo "    exit ${PIPESTATUS[0]}"; [ "${auto_unlock:-1}" = 1 ] && find "${project}/human/input/added" "${project}/human/input/imported" -type d -exec chmod u+w {} + 2>/dev/null; true; }
table() {   # entries starting with "timelapse" are folders in added/outside_data/
    local lines=(); for entry in "$@"; do if [[ "$entry" == timelapse* ]]; then lines+=( "outside_data/$entry" ); else lines+=( "$entry" ); fi; done
    printf '%s\n' "Folder_Path (test header)${tab}Additional_Image_Endings (test header)" "${lines[@]}" > "${project}/human/input/image_sets_sequential.tsv"; }
map_rows() {   # $1 = python condition on row, $2 = columns to show, separated by commas
    python3 - "${imported}/human_input_identifiers.tsv" "$1" "$2" <<'PYEOF'
import sys
path, condition, columns = sys.argv[ 1 ], sys.argv[ 2 ], sys.argv[ 3 ].split( ',' )
lines = open( path ).read().rstrip( '\n' ).split( '\n' )
names = [ field.split( ' (' )[ 0 ] for field in lines[ 0 ].split( '\t' ) ]
for line in lines[ 1: ]:
    row = dict( zip( names, line.split( '\t' ) ) )
    if eval( condition, { 'row': row } ):
        print( '     ' + '  |  '.join( row[ column ] for column in columns ) )
PYEOF
}
record_last() {   # the newest import record: counts by action, then up to 12 lines other than Run and Verified
    local newest; newest=$( ls "${imported}" | grep '^import_record-' | sort | tail -1 )
    echo "     record ${newest}: $( tail -n +2 "${imported}/${newest}" | cut -f1 | sort | uniq -c | awk '{ print $2 " " $1 }' | paste -sd',' )"
    tail -n +2 "${imported}/${newest}" | grep -v -P '^(Run|Verified)\t' | head -12 | cut -f1,2,3,4,6 | sed 's/\t/  |  /g; s/^/       /'
}
link_of() { echo "     link $1 -> $( readlink "${imported}/$1" 2>/dev/null || echo 'MISSING' )"; }

echo "################ A. basics"
use_project "${base}/test_project"; make_project "${project}" "${new_script}"
echo "== T1 check before any import (expect IMPORT NEEDED, exit 1)"; run --check
echo "== T2 dry run (expect a plan, nothing created)"; run --dry-run; ls "${project}/human/input"
echo "== T3 sets listed, timelapse C holds .DS_Store (expect a stop naming it, exit 1)"; table "timelapse A" "timelapse B" "timelapse C"; run
echo "== T4 .DS_Store removed (expect import of 3 singles and 3 sets)"; rm "${outside_data}/timelapse C/.DS_Store"; run
echo "   imported/:"; ls "${imported}" | sed 's/^/     /'
echo "   map header:"; head -1 "${imported}/human_input_identifiers.tsv" | tr '\t' '\n' | sed 's/ (.*//; s/^/     /'
echo "   two map rows:"; map_rows "row['Identifier'] in ( 'cabbage_outside_data_0000000001', 'cabbage_outside_data_0000000004_image_02' )" "Identifier,Added_Path,Checksum,Size_In_Bytes,Modification_Time_In_Seconds,Change_Time_In_Seconds,Image_Set_Sequential"
echo "   link target:"; link_of cabbage_outside_data_0000000001.MOV; cat "${imported}/cabbage_outside_data_0000000001.MOV"
record_last
echo "== T5 check (expect pass)"; run --check
echo "== T6 import again, nothing changed (expect Nothing to import, no new table copy, no new record)"; run; ls "${imported}" | grep -E "image_sets|import_record" | sed 's/^/     /'
echo "== T7 change a single file (expect check to fail, then retire 1 and import 1 new)"; echo "changed" >> "${outside_data}/folder one/clip 1.MOV"; run --check; run
echo "   retired rows:"; map_rows "row['Status'] == 'Retired'" "Identifier,Status,Retired_Reason"
echo "   links for clip 1:"; ls "${imported}" | grep -E "0000000001|0000000007" | sed 's/^/     /'
echo "== T8 add an image to set B (expect set retired and imported again under a new counter)"; echo "B 4" > "${outside_data}/timelapse B/frame 4.JPG"; run
ls "${imported}" | grep -E "_image_" | sed 's/_image_.*//' | sort | uniq -c | sed 's/^/     /'
echo "== T9 take timelapse C out of the table (expect its 2 images retired and imported as single files; new table copy)"; table "timelapse A" "timelapse B"; run; ls "${imported}" | grep image_sets | sed 's/^/     /'
echo "== T10 a set folder with an unlisted ending, .gif (expect a stop)"; echo "gif" > "${outside_data}/timelapse A/x.gif"; run --check; rm "${outside_data}/timelapse A/x.gif"
echo "== T11 a map row with a missing field (expect a stop, not a silent skip)"; cp "${imported}/human_input_identifiers.tsv" "${base}/map_backup.tsv"; sed -i '3s/\t[^\t]*$//' "${imported}/human_input_identifiers.tsv"; run --check; cp "${base}/map_backup.tsv" "${imported}/human_input_identifiers.tsv"; run --check

echo "################ B. the table"
echo "== T13 a .HEIC image added to set A, ending not listed (expect check to stop, naming the file and the column Additional_Image_Endings)"
echo "A heic" > "${outside_data}/timelapse A/IMG_0050.HEIC"; run --check
echo "== T14 ending listed without its dot, heic (expect a stop)"; table "timelapse A${tab}heic" "timelapse B"; run --check
echo "== T15 endings listed as ' .heic, .DNG ' (spaces, capitals) (expect set A imported again with 13 images, the .HEIC at its sorted place; new table copy)"
table "timelapse A${tab} .heic, .DNG " "timelapse B"; run
ls "${imported}" | grep -E "_image_" | sed 's/_image_.*//' | sort | uniq -c | sed 's/^/     /'
map_rows "row['Status'] == 'Imported' and any( name in row['Added_Path'] for name in ( 'IMG_0011', 'IMG_0050', 'IMG_0099' ) )" "Imported_File_Name,Added_Path"
echo "   check:"; run --check
cp "${project}/human/input/image_sets_sequential.tsv" "${base}/table_backup.tsv"
echo "== T16 header line missing from the table (expect a stop naming what was found)"; printf '%s\n' "outside_data/timelapse A${tab}.heic" "outside_data/timelapse B" > "${project}/human/input/image_sets_sequential.tsv"; run --check; run
echo "== T17 a folder listed twice (expect a stop)"; table "timelapse A${tab}.heic" "timelapse B" "timelapse B/"; run --check
echo "== T18 a line with 3 fields (expect a stop)"; table "timelapse A${tab}.heic${tab}extra" "timelapse B"; run --check
echo "== T19 endings without a folder (expect a stop)"; table "timelapse A${tab}.heic" "timelapse B" "${tab}.dng"; run --check
echo "== T20 comment and blank lines are skipped (expect check to pass)"; table "timelapse A${tab}.heic" "" "# a note" "timelapse B"; run --check
cp "${base}/table_backup.tsv" "${project}/human/input/image_sets_sequential.tsv"; echo "   table restored:"; run --check

echo "################ C. numbering of image sets"
base_sets=( "timelapse A${tab} .heic, .DNG " "timelapse B" )
echo "== T23 unpadded numbers, d 1, d 2, d 10 (expect check and import to stop on the numbering, naming d 1.jpg and d 10.jpg; nothing imported)"
mkdir -p "${outside_data}/timelapse D"; for i in 1 2 10; do echo "D $i" > "${outside_data}/timelapse D/d $i.jpg"; done
table "${base_sets[@]}" "timelapse D"; run --check; run
echo "   map rows for timelapse D: $(grep -c 'timelapse D' "${imported}/human_input_identifiers.tsv")"
echo "== T24 the same images renamed with leading zeros, d 01, d 02, d 10 (expect import; positions follow the numbers)"
for i in 1 2; do mv "${outside_data}/timelapse D/d $i.jpg" "${outside_data}/timelapse D/d 0$i.jpg"; done; run
map_rows "row['Status'] == 'Imported' and 'timelapse D' in row['Added_Path']" "Imported_File_Name,Added_Path"
base_sets+=( "timelapse D" )
echo "== T25 the same number written two ways, e 1, e 01, e 2 (expect a stop on the numbering)"
mkdir -p "${outside_data}/timelapse E"; for name in "e 1" "e 01" "e 2"; do echo "$name" > "${outside_data}/timelapse E/$name.jpg"; done
table "${base_sets[@]}" "timelapse E"; run --check
echo "== T26 same-width numbers after different text, a_001, a_002, b_001 (expect no stop)"
mkdir -p "${outside_data}/timelapse F"; for name in a_001 a_002 b_001; do echo "$name" > "${outside_data}/timelapse F/$name.jpg"; done
table "${base_sets[@]}" "timelapse F"; run --dry-run
echo "== T27 one width but too few digits: 10 images, g 0 to g 9 (expect a stop: 10 images need 2 digits)"
mkdir -p "${outside_data}/timelapse G"; for i in $( seq 0 9 ); do echo "G $i" > "${outside_data}/timelapse G/g $i.jpg"; done
table "${base_sets[@]}" "timelapse G"; run --check
echo "== T28 120 images named by date and time, 2025-05-23_HH-MM-00 (hour and minute change, 2 digits each; 4 together for 120 images) (expect no stop)"
mkdir -p "${outside_data}/timelapse H"; for i in $( seq 0 119 ); do m=$(( i * 3 )); printf -v name '2025-05-23_%02d-%02d-00.png' $(( 17 + m / 60 )) $(( m % 60 )); echo "$name" > "${outside_data}/timelapse H/$name"; done
ls "${outside_data}/timelapse H" | sed -n '1p;$p' | sed 's/^/     first and last: /'
table "${base_sets[@]}" "timelapse H"; run --dry-run
echo "== T29 names that do not follow one pattern, k 001, k 002, k 002 (1) (expect a stop)"
mkdir -p "${outside_data}/timelapse K"; for name in "k 001" "k 002" "k 002 (1)"; do echo "$name" > "${outside_data}/timelapse K/$name.jpg"; done
table "${base_sets[@]}" "timelapse K"; run --check
echo "== T30 no number that changes, m a, m b (expect a stop)"
mkdir -p "${outside_data}/timelapse M"; for name in "m a" "m b"; do echo "$name" > "${outside_data}/timelapse M/$name.jpg"; done
table "${base_sets[@]}" "timelapse M"; run --check
echo "== T31 numbering fine but the order differs by number, a1.jpg and a!2.jpg (expect the last safeguard, the order check, to stop)"
mkdir -p "${outside_data}/timelapse N"; for name in "a1" 'a!2'; do echo "$name" > "${outside_data}/timelapse N/$name.jpg"; done
table "${base_sets[@]}" "timelapse N"; run --check
echo "== T32 a set of one image without numbers, only.jpg (expect no stop)"
mkdir -p "${outside_data}/timelapse P"; echo "only" > "${outside_data}/timelapse P/only.jpg"
table "${base_sets[@]}" "timelapse P"; run --dry-run

echo "################ D. identity: path, size, times and checksum (a fresh project)"
use_project "${base}/test_project_identity"; make_project "${project}" "${new_script}"; rm "${outside_data}/timelapse C/.DS_Store"
table "timelapse A" "timelapse B" "timelapse C"; run > /dev/null; echo "   first import done:"; map_rows "row['Image_Set_Sequential'] == ''" "Identifier,Added_Path"
echo "== D1 a single file touched: new modification time, same contents (expect check to fail; import keeps cabbage_outside_data_0000000001, Updated)"
touch "${outside_data}/folder one/clip 1.MOV"; run --check; run; record_last; run --check
echo "== D2 a file's permissions changed: only the change time differs (expect check to fail; import keeps the identifier, Updated)"
chmod g-w "${outside_data}/folder two/notes.txt"; run --check; run; record_last
echo "== D3 contents edited in place, same size, modification time set back (expect the change time to catch it: new identifier; old one retired, contents changed)"
python3 - "${outside_data}/folder two/notes.txt" <<'PYEOF'
import os, sys
path = sys.argv[ 1 ]
status = os.stat( path )
with open( path, 'r+b' ) as output_file:
    output_file.write( b'N' )   # notes -> Notes, same size
os.utime( path, ns = ( status.st_atime_ns, status.st_mtime_ns ) )
PYEOF
run --check; run; record_last
echo "== D4 a file renamed (expect its identifier to move with it: Moved, link pointing to the new path)"
mv "${outside_data}/folder two/clip 1.MOV" "${outside_data}/folder two/clip one.MOV"; run; record_last; link_of cabbage_outside_data_0000000002.MOV; run --check
echo "== D5 renamed again, ending now in small letters, .mov (expect Moved; the link is now cabbage_outside_data_0000000002.mov)"
mv "${outside_data}/folder two/clip one.MOV" "${outside_data}/folder two/clip one.mov"; run; record_last; link_of cabbage_outside_data_0000000002.mov; link_of cabbage_outside_data_0000000002.MOV
echo "== D6 a copy of a file added elsewhere (expect a new identifier for the copy; the original keeps its own)"
mkdir -p "${outside_data}/folder three"; cp -p "${outside_data}/folder one/clip 1.MOV" "${outside_data}/folder three/clip 1 copy.MOV"; run; record_last
echo "== D7 of the two copies, one is moved (expect the moved copy to keep its identifier: one lost, one new, same checksum)"
mkdir -p "${outside_data}/folder four"; mv "${outside_data}/folder three/clip 1 copy.MOV" "${outside_data}/folder four/clip 1 copy.MOV"; run; record_last
echo "== D8 both copies moved (expect no guess: two new identifiers; the two old ones retired with the copies note)"
mkdir -p "${outside_data}/folder five"; mv "${outside_data}/folder one/clip 1.MOV" "${outside_data}/folder five/a.MOV"; mv "${outside_data}/folder four/clip 1 copy.MOV" "${outside_data}/folder five/b.MOV"; run; record_last
echo "== D9 two files swap contents (expect both identifiers to follow their contents: two Moved)"
echo "x contents" > "${outside_data}/folder two/x.txt"; echo "y contents" > "${outside_data}/folder two/y.txt"; run > /dev/null
map_rows "row['Status'] == 'Imported' and row['Added_File_Name'] in ( 'x.txt', 'y.txt' )" "Identifier,Added_Path"
mv "${outside_data}/folder two/x.txt" "${outside_data}/folder two/tmp.txt"; mv "${outside_data}/folder two/y.txt" "${outside_data}/folder two/x.txt"; mv "${outside_data}/folder two/tmp.txt" "${outside_data}/folder two/y.txt"; run; record_last
map_rows "row['Status'] == 'Imported' and row['Added_File_Name'] in ( 'x.txt', 'y.txt' )" "Identifier,Added_Path"
echo "== D10 one file moved onto another's path, y.txt over x.txt (expect y's identifier to move to x.txt; x's identifier retired: contents changed)"
mv "${outside_data}/folder two/y.txt" "${outside_data}/folder two/x.txt"; run; record_last
echo "== D11 a file deleted (expect its identifier retired: removed from added/)"
rm "${outside_data}/folder two/x.txt"; run; record_last; run --check
echo "== D12 every image of set B touched (expect the set kept: 3 Updated, no new set)"
touch "${outside_data}/timelapse B/"*; run; record_last
echo "== D13 set B's folder renamed and the table updated (expect the set kept: 3 Moved, Image_Set_Sequential names the new folder)"
mv "${outside_data}/timelapse B" "${outside_data}/timelapse B renamed"; table "timelapse A" "timelapse B renamed" "timelapse C"; run; record_last
map_rows "row['Status'] == 'Imported' and 'timelapse B' in row['Added_Path']" "Identifier,Added_Path,Image_Set_Sequential"
echo "== D14 set C's folder renamed but the table not updated (expect a stop: the table lists a folder that is not in added/)"
mv "${outside_data}/timelapse C" "${outside_data}/timelapse C2"; run --check; mv "${outside_data}/timelapse C2" "${outside_data}/timelapse C"; echo "   folder put back:"; run --check
echo "== D15 a copy of set C listed as a set too (expect a new set for the copy; set C keeps its identifiers)"
cp -rp "${outside_data}/timelapse C" "${outside_data}/timelapse C copy"; table "timelapse A" "timelapse B renamed" "timelapse C" "timelapse C copy"; run; record_last
echo "== D16 an image of set A renamed with its order kept, IMG_0011 -> IMG_0012 (expect the set kept: 1 Moved within the set)"
mv "${outside_data}/timelapse A/IMG_0011.jpg" "${outside_data}/timelapse A/IMG_0012.jpg"; run; record_last
echo "== D17 a dry run after a rename (expect the planned move; the map unchanged)"
before=$( sha256sum "${imported}/human_input_identifiers.tsv" | cut -c1-16 ); mv "${outside_data}/folder two/clip one.mov" "${outside_data}/folder two/clip two.mov"; run --dry-run
echo "     map unchanged by the dry run: $( [ "${before}" = "$( sha256sum "${imported}/human_input_identifiers.tsv" | cut -c1-16 )" ] && echo yes || echo NO )"; run > /dev/null; run --check

echo "== L1 a link deleted from imported/ (expect check to report it missing; import repairs it, with a record of the run)"
rm "${imported}/cabbage_outside_data_0000000002.mov"; run --check; run; record_last; link_of cabbage_outside_data_0000000002.mov; run --check
echo "== L2 a link not made by the import (expect check to report it; import stops and asks for it to be removed)"
ln -s "../added/outside_data/folder two/notes.txt" "${imported}/stray_link.txt"; run --check; run; rm "${imported}/stray_link.txt"; echo "   removed:"; run --check
echo "== L3 a link pointing elsewhere (expect check to report it; import repoints it)"
rm "${imported}/cabbage_outside_data_0000000002.mov"; ln -s "../added/outside_data/folder five/a.MOV" "${imported}/cabbage_outside_data_0000000002.mov"; run --check; run; link_of cabbage_outside_data_0000000002.mov; run --check

echo "################ G. the layout and the two series"
echo "== G1 a manifest added in cabbage_inputs/phase_01/ (expect cabbage_input_0000000001.tsv; the outside data counter untouched)"
printf 'Identifier\tRotation_In_Degrees\n' > "${added}/cabbage_inputs/phase_01/cabbage-phase_01-human_manifest_01.tsv"; run; record_last; ls "${imported}" | grep cabbage_input | sed 's/^/     /'
echo "== G2 a loose file directly in added/ (expect check and import to stop, pointing to outside_data_details/)"
echo "notes" > "${added}/notes.md"; run --check; run; rm "${added}/notes.md"
echo "== G3 another folder in added/ (expect a stop)"
mkdir -p "${added}/misc"; run --check; rmdir "${added}/misc"
echo "== G4 a file moved from outside_data/ to cabbage_inputs/ (expect no move across series: old identifier retired, a new cabbage_input identifier)"
mv "${outside_data}/folder two/clip two.mov" "${added}/cabbage_inputs/phase_02/clip two.mov"; run; record_last; run --check
echo "== G5 an image set inside cabbage_inputs/phase_02/ (expect cabbage_input_NNNNNNNNNN_image_N identifiers)"
mkdir -p "${added}/cabbage_inputs/phase_02/selection"; for i in 1 2; do echo "S $i" > "${added}/cabbage_inputs/phase_02/selection/s_$i.png"; done
table "timelapse A" "timelapse B renamed" "timelapse C" "timelapse C copy" "cabbage_inputs/phase_02/selection"; run; record_last
echo "== G6 a set folder listed without its series folder (expect a stop)"
table "timelapse A" "timelapse B renamed" "timelapse C" "timelapse C copy" "phase_02/selection"; run --check
table "timelapse A" "timelapse B renamed" "timelapse C" "timelapse C copy" "cabbage_inputs/phase_02/selection"; echo "   table restored:"; run --check

echo "################ E. --verify"
echo "== E1 --verify with everything intact (expect every file read; a record with one Verified line per identifier; nothing else changed)"
run --verify; record_last; echo "     identifiers now: $( map_rows "row['Status'] == 'Imported'" "Identifier" | wc -l )"
echo "== E2 a recorded checksum that no longer matches although path, size and times do (simulated corruption: the map's checksum of one file altered)"
cp "${imported}/human_input_identifiers.tsv" "${base}/map_backup_identity.tsv"
python3 - "${imported}/human_input_identifiers.tsv" <<'PYEOF'
import sys
path = sys.argv[ 1 ]
lines = open( path ).read().split( '\n' )
names = [ field.split( ' (' )[ 0 ] for field in lines[ 0 ].split( '\t' ) ]
for index, line in enumerate( lines[ 1: ], start = 1 ):
    fields = line.split( '\t' )
    if len( fields ) == len( names ) and fields[ names.index( 'Identifier' ) ] == 'cabbage_outside_data_0000000004_image_01':
        fields[ names.index( 'Checksum' ) ] = '0' * 64
        lines[ index ] = '\t'.join( fields )
open( path, 'w' ).write( '\n'.join( lines ) )
PYEOF
before=$( sha256sum "${imported}/human_input_identifiers.tsv" | cut -c1-16 )
echo "   a normal check and import do not notice (the quick test reads no file):"; run --check; run
echo "   --verify (expect a stop naming the file; nothing changed):"; run --verify
echo "     map unchanged by the stopped --verify: $( [ "${before}" = "$( sha256sum "${imported}/human_input_identifiers.tsv" | cut -c1-16 )" ] && echo yes || echo NO )"
cp "${base}/map_backup_identity.tsv" "${imported}/human_input_identifiers.tsv"; echo "   map restored:"; run --check

echo "################ F. other projects"
echo "== T12 an old-format map, made by the original script, moved into the new layout (expect the new script to stop on the columns)"
use_project "${base}/test_project_old"; rm -rf "${project}"
mkdir -p "${project}/code/cabbage_RUN_tools" "${project}/INPUT_human/outside_data/uploaded/folder one"; cp "${old_script}" "${project}/code/cabbage_RUN_tools/RUN-import_outside_data.sh"
echo "video one" > "${project}/INPUT_human/outside_data/uploaded/folder one/clip 1.MOV"
bash "${project}/code/cabbage_RUN_tools/RUN-import_outside_data.sh" > /dev/null 2>&1; echo "    old import exit $?"
mkdir -p "${project}/human/input/added"; mv "${project}/INPUT_human/outside_data/uploaded" "${project}/human/input/added/outside_data"; mv "${project}/INPUT_human/outside_data/imported" "${project}/human/input/imported"
cp "${new_script}" "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh"
run --check; run
echo "== T21 a fresh project with no table and an empty added/ (expect the import to create the two-column table; the check then passes)"
use_project "${base}/test_project_fresh"
rm -rf "${project}"; mkdir -p "${project}/code/cabbage_RUN_tools"; cp "${new_script}" "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh"
run; echo "   created table header:"; head -1 "${project}/human/input/image_sets_sequential.tsv" | tr '\t' '\n' | sed 's/^/     /'; run --check

echo "################ K. locked folders (the harness no longer unlocks after each run)"
auto_unlock=0
use_project "${base}/test_project_lock"; make_project "${project}" "${new_script}"; rm "${outside_data}/timelapse C/.DS_Store"; table "timelapse A" "timelapse B" "timelapse C"
perms() { stat -c '%A %n' "$@" | sed "s|${project}/||; s/^/     /"; }
echo "== K1 first import (expect import, then Locked N folders; added/, its folders and imported/ without w; sandbox made)"; run
perms "${added}" "${outside_data}" "${outside_data}/folder one" "${added}/cabbage_inputs/phase_01" "${imported}"; ls -d "${project}/human/research_notebook/input_preparation/cabbage_inputs/phase_10" | sed "s|${project}/||; s/^/     /"
echo "   files stay writable:"; perms "${outside_data}/folder one/clip 1.MOV"
echo "== K2 delete, rename and add in a locked folder (expect Permission denied three times)"
rm "${outside_data}/folder one/clip 1.MOV" 2>&1 | sed 's/^/     /'; mv "${outside_data}/folder two/notes.txt" "${outside_data}/folder two/n.txt" 2>&1 | sed 's/^/     /'; echo x > "${outside_data}/folder one/new.txt" 2>&1 | sed 's/^/     /'
( echo x > "${outside_data}/folder one/new.txt" ) 2>&1 | sed 's/^/     /'
echo "== K3 a link deleted in imported/ (expect Permission denied)"; ( rm "${imported}/cabbage_outside_data_0000000001.MOV" ) 2>&1 | sed 's/^/     /'
echo "== K4 check with everything locked (expect pass, no Note)"; run --check
echo "== K5 the human unlocks one folder and adds a file; check (expect IMPORT NEEDED, exit 1)"; chmod u+w "${outside_data}/folder one"; echo "video three" > "${outside_data}/folder one/clip 2.MOV"; run --check
echo "== K6 import (expect 1 new file; folder one locked again)"; run; perms "${outside_data}/folder one" "${imported}"
echo "== K7 the human unlocks a folder and changes nothing; check (expect pass with a Note naming it)"; chmod u+w "${outside_data}/folder two"; run --check
echo "== K8 import with nothing to import (expect Nothing to import, then Locked; check passes without Note)"; run; run --check
echo "== K9 a failed import: unlock folder two, add a loose file in added/ itself (expect a stop; imported/ locked; folder two still unlocked)"
chmod u+w "${added}" "${outside_data}/folder two"; echo loose > "${added}/loose.txt"; run; perms "${added}" "${outside_data}/folder two" "${imported}"
echo "== K10 the human removes the loose file and imports (expect Nothing to import, then all locked)"; rm "${added}/loose.txt"; run; perms "${added}" "${outside_data}/folder two" "${imported}"
echo "== K11 dry run and check change no permissions"; chmod u+w "${outside_data}/folder two"; run --dry-run >/dev/null; run --check | tail -2; perms "${outside_data}/folder two" "${imported}"
echo "== K12 a missing phase folder under a locked cabbage_inputs/ (expect the import to recreate it and lock it)"
chmod u+w "${added}/cabbage_inputs"; rmdir "${added}/cabbage_inputs/phase_10"; chmod a-w "${added}/cabbage_inputs"; run; perms "${added}/cabbage_inputs" "${added}/cabbage_inputs/phase_10"
echo "== K13 --verify locks too (expect verified, Locked)"; chmod u+w "${outside_data}/folder two"; run --verify | tail -3; perms "${outside_data}/folder two"
assert_that "K1: outside_data_details/ created with the structure" test -d "${project}/human/input/outside_data_details"
assert_that "K13: added/ and imported/ locked after --verify" bash -c "[ -z \"\$( find '${added}' '${imported}' -type d -perm /222 )\" ]"

echo "################ K2. locked folders after failures, signals, symlinked folders, the record (review fixes of 2026-11-20)"
echo "== K14 a stray link under real locks (expect the import to stop; imported/ locked again; after the link is removed, the check passes)"
chmod u+w "${imported}"; ln -s "../added/outside_data/folder two/notes.txt" "${imported}/stray_link.txt"; chmod a-w "${imported}"; run
assert_that "K14: imported/ locked after the stopped import" is_locked "${imported}"
chmod u+w "${imported}"; rm "${imported}/stray_link.txt"; chmod a-w "${imported}"; run --check
echo "== K15 a failed --verify under real locks (simulated corruption in the map; expect a stop; imported/ and added/ locked; map unchanged)"
cp "${imported}/human_input_identifiers.tsv" "${base}/map_backup_lock.tsv"
chmod u+w "${imported}"
python3 - "${imported}/human_input_identifiers.tsv" <<'PYEOF'
import sys
path = sys.argv[ 1 ]
lines = open( path ).read().split( '\n' )
names = [ field.split( ' (' )[ 0 ] for field in lines[ 0 ].split( '\t' ) ]
for index, line in enumerate( lines[ 1: ], start = 1 ):
    fields = line.split( '\t' )
    if len( fields ) == len( names ) and fields[ names.index( 'Identifier' ) ] == 'cabbage_outside_data_0000000001':
        fields[ names.index( 'Checksum' ) ] = '0' * 64
        lines[ index ] = '\t'.join( fields )
open( path, 'w' ).write( '\n'.join( lines ) )
PYEOF
chmod a-w "${imported}"; before=$( sha256sum "${imported}/human_input_identifiers.tsv" | cut -c1-16 ); run --verify
assert_that "K15: imported/ locked after the stopped --verify" is_locked "${imported}"
assert_that "K15: added/ still locked" is_locked "${added}"
assert_that "K15: map unchanged by the stopped --verify" test "${before}" = "$( sha256sum "${imported}/human_input_identifiers.tsv" | cut -c1-16 )"
chmod u+w "${imported}"; cp "${base}/map_backup_lock.tsv" "${imported}/human_input_identifiers.tsv"; chmod a-w "${imported}"; run --check
echo "== K16 a failed import that first had to make a missing folder under a locked parent (phase_09 missing, a loose file in added/; expect a stop; cabbage_inputs/ and the new phase_09/ locked again)"
chmod u+w "${added}/cabbage_inputs"; rmdir "${added}/cabbage_inputs/phase_09"; chmod a-w "${added}/cabbage_inputs"
chmod u+w "${added}"; echo loose > "${added}/loose.txt"; chmod a-w "${added}"; run
assert_that "K16: phase_09/ made again" test -d "${added}/cabbage_inputs/phase_09"
assert_that "K16: cabbage_inputs/ locked again after the failed import" is_locked "${added}/cabbage_inputs"
assert_that "K16: the new phase_09/ locked too" is_locked "${added}/cabbage_inputs/phase_09"
assert_that "K16: imported/ locked" is_locked "${imported}"
chmod u+w "${added}"; rm "${added}/loose.txt"; run | tail -2
echo "== K17 --check with only imported/ unlocked (expect pass with a Note naming imported/)"
chmod u+w "${imported}"; run --check
run --check | grep -q "imported/"; assert_that "K17: the Note names imported/" test $? = 0
run > /dev/null
echo "== K18 an import stopped by SIGHUP while it reads checksums (a named pipe in added/ makes the read wait; expect exit 129; imported/ still locked; no map change)"
chmod u+w "${outside_data}/folder one"; mkfifo "${outside_data}/folder one/waits.fifo"
before=$( sha256sum "${imported}/human_input_identifiers.tsv" | cut -c1-16 )
bash "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" > "${base}/k18.log" 2>&1 &
import_bash_pid=$!
for attempt in $( seq 1 100 ); do grep -q "^Reading" "${base}/k18.log" && break; sleep 0.1; done
import_python_pid=$( pgrep -P "${import_bash_pid}" python3 )
kill -HUP "${import_python_pid}"; wait "${import_bash_pid}"; k18_exit=$?
sed 's/^/    /' "${base}/k18.log" | grep -E "Reading|STOPPED"; echo "    exit ${k18_exit}"
assert_that "K18: exit code 129 (SIGHUP)" test "${k18_exit}" = 129
assert_that "K18: imported/ locked" is_locked "${imported}"
assert_that "K18: map unchanged" test "${before}" = "$( sha256sum "${imported}/human_input_identifiers.tsv" | cut -c1-16 )"
rm "${outside_data}/folder one/waits.fifo"; run > /dev/null
echo "== K19 a symlinked folder in added/ (expect check and import to stop, naming it with a /)"
chmod u+w "${outside_data}"; ln -s "folder one" "${outside_data}/folder one link"; run --check
run --check 2>&1 | grep -q "folder one link/"; assert_that "K19: the stop names the symlinked folder" test $? = 0
rm "${outside_data}/folder one link"; run > /dev/null
echo "== K20 the record names the tool's own SHA-256 (this scratch project is not a git repository)"
chmod u+w "${outside_data}/folder two"; echo "video four" > "${outside_data}/folder two/clip 4.MOV"; run > /dev/null
newest=$( ls "${imported}" | grep '^import_record-' | sort | tail -1 ); run_line=$( grep -P '^Run\t' "${imported}/${newest}" | cut -f6 )
echo "     ${run_line}" | sed -E 's/[0-9a-f]{64}/SHA/g'
tool_sha=$( sha256sum "${project}/code/cabbage_RUN_tools/RUN-import_human_input.sh" | cut -c1-64 )
assert_that "K20: the Run line names the tool's SHA-256" bash -c "grep -q 'tool file SHA-256 ${tool_sha}, not in a git repository' <<< '${run_line}'"
assert_that "K20: everything locked at the end" bash -c "[ -z \"\$( find '${added}' '${imported}' -type d -perm /222 )\" ]"

echo "== K21 a file name with a tab in added/ (expect check and import to stop, naming it; nothing imported)"
chmod u+w "${outside_data}/folder two"; touch "${outside_data}/folder two/bad${tab}name.txt"
run --check 2>&1 | sed 's/^/    /' | head -3
run 2>&1 | grep -q "tab or a line break"; assert_that "K21: the import stops on a name with a tab" test $? = 0
assert_that "K21: the name is not in the map" bash -c "! grep -qF 'bad${tab}name.txt' '${imported}/human_input_identifiers.tsv'"
rm "${outside_data}/folder two/bad${tab}name.txt"; run > /dev/null

echo "################ end"
echo "assertions failed: ${assertions_failed}"
if [ "${keep_scratch}" = 1 ]; then echo "scratch kept: ${base}"; else chmod -R u+w "${base}"; rm -rf "${base}"; fi
