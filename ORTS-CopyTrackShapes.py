#!/usr/bin/env python3
# ORTS-CopyTrackShapes - copy the track shapes files in a file to a folder
#
# TODO: Copy associated textures
#
# Copyright (c) 2026 Roger Fischer. MIT License.
#

import argparse
import pathlib
import re
import shutil
import sys


### get first token in line, using comma or space as separator, and supporting double or single quotes
def get_first_field(line: str) -> str :
    field = ''
    match = re.match(r'^(?:"([^"]*)"|\'([^\']*)\'|([^,\s]+))', line)
    if match :
        field = next(g for g in match.groups() if g is not None)
    return field
# end function get_first_field(line)


### main

parser = argparse.ArgumentParser(description='''Copy the track shape files that are listed in a file
from the source folder to the destination folder. The .s and .sd files are copied (but not the required textures).
The input file may have a heading line, and it may have additional fields after the filename at the start of each line.''')
parser.add_argument('input_file_path', type=pathlib.Path, help='The path to the input file.')
parser.add_argument('source_dir_path', type=pathlib.Path, help='The path to the source folder.')
parser.add_argument('dest_dir_path', type=pathlib.Path, help='The path to the destination folder.')
parser.add_argument('-v', '--verbose', action='count', default=0, help='Be more verbose. Option may be repeated.')
args = parser.parse_args()
input_file_path = args.input_file_path
source_dir_path = args.source_dir_path
dest_dir_path = args.dest_dir_path
verbose = args.verbose

if not input_file_path.is_file() :
    print( f'Error: Input file "{input_file_path}" does not exist.', file=sys.stderr)
    sys.exit(1)

if not source_dir_path.is_dir() :
    print( f'Error: Source folder "{source_dir_path}" does not exist.', file=sys.stderr)
    sys.exit(1)

if not dest_dir_path.is_dir() :
    print( f'Error: Destination folder "{dest_dir_path}" does not exist.', file=sys.stderr)
    sys.exit(1)

with input_file_path.open("r") as file :
    num_lines = num_s_files = num_sd_files = num_warn = 0
    for line in file :
        filename = get_first_field(line)
        if not filename :
            if verbose > 1 : print(f'Warning: No first field found in line "{line}".', file=sys.stderr)
            num_warn += 1
        elif not filename.endswith('.s') and num_lines == 0 :
            pass  # skip header line
        elif not filename.endswith('.s') :
            if verbose > 0 : print(f'Warning: First field "{filename}" does not a shape file in line "{line}".', file=sys.stderr)
            num_warn += 1  # not a shape file
        else :
            try :
                source_path = source_dir_path / filename
                if not source_path.is_file() :
                    if verbose > 0 : print( f'Warning: shape file "{filename}" does not exist in "{source_dir_path}".', file=sys.stderr)
                    num_warn += 1
                else :
                    shutil.copy(source_path, dest_dir_path)
                    num_s_files += 1
                    source_path = source_dir_path / (filename + 'd')
                    if not source_path.is_file():
                        if verbose > 1 : print(f'Warning: shape file "{filename}" does not exist in "{source_dir_path}".', file=sys.stderr)
                    else :
                        shutil.copy(source_path, dest_dir_path)
                        num_sd_files += 1
            except Exception as ex :
                print(f'Warning: Failed to copy shape file "{filename}": exception {type(ex).__name__}, {ex}', file=sys.stderr)
        # end outer if
        num_lines += 1
        if num_lines % 200 == 0 : print('.', end='', file=sys.stderr, flush=True)
    # end for each line
    print('', file=sys.stderr, flush=True)
# end with file

print(f'Info: {num_lines} lines processed, {num_s_files} .s files copied, {num_sd_files} .sd files copied.')

exit(0)
# end ORTS-CopyTrackShapes.py
