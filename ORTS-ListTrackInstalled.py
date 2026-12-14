#!/usr/bin/env python3
# ORTS-ListTrackInstalled - list the tracks that are installed in GLOBAL
#
# Copyright (c) 2026 Roger Fischer. MIT License.
#

import orts_tsection_dat
import argparse
import pathlib
import sys

# Update this list to check if a shape is part of a specific track system.
track_systems = {
    'Original' : r'D:\MSTS\Backups\02 MSTS-after-initial-install\GLOBAL\SHAPES',
    'XTracks' : r'H:\OpenRails-Originals\Track Systems\XTracks\GLOBAL\SHAPES',
    'MTracks' : r'H:\OpenRails-Originals\Track Systems\MTracks\GLOBAL\shapes',
    'NewRoads' : r'H:\OpenRails-Originals\Track Systems\NewRoads\Global\Shapes',
    'ATracks' : r'H:\OpenRails-Originals\Track Systems\ATracks-with-tunnelfix\GLOBAL\shapes',
    'ScaleRail' : r'H:\OpenRails-Originals\Track Systems\ScaleRail\ScaleRail-ModernProfile\GLOBAL\SHAPES',
    'ScaleRoads' : r'H:\OpenRails-Originals\Track Systems\ScaleRail\ScaleRoads\Global\Shapes',
    'US3Tracks' : r'H:\OpenRails-Originals\Track Systems\US3Tracks\Shapes',
    'YTracks' : r'H:\OpenRails-Originals\Track Systems\YTracks\Global\shapes',
    'ZTracks' : r'H:\OpenRails-Originals\Track Systems\ZTracks\Global\Shapes'
    # 'DBTracks' : r''
}


### main

parser = argparse.ArgumentParser(description='''List the track sections installed in GLOBAL.
Scans the specified tsection.dat and checks if the referenced shape file exists.
Outputs a line for each installed track section, indexed by the shape file name.
Optionally checks what track system supports the track shape.
Does _not_ consider tracks in the route specific tsection.dat.''')
parser.add_argument('tsection_file_path', type=pathlib.Path, help='The path to the tsection.dat file.')
parser.add_argument('global_dir_path', nargs='?', type=pathlib.Path, help='Optional. The path to the GLOBAL folder. Defaults to the folder of the tsection.dat file.')
parser.add_argument('shapes_dir_path', nargs='?', type=pathlib.Path, help='Optional. The path to the SHAPES folder. Defaults to the SHAPES folder in the same folder as the tsection.dat file.')
parser.add_argument('-a', '--all', action='store_true', help='Report all shape files, not just the installed ones.')
parser.add_argument('-t', '--track-only', action='store_true', help='Report only on track (not roads).')
parser.add_argument('-s', '--system', action='store_true', help='Report what track systems includes the shape file. Uses a built-in list of track systems.')
parser.add_argument('-v', '--verbose', action='count', default=0, help='Be more verbose. Option may be repeated.')
args = parser.parse_args()
tsection_file_path = args.tsection_file_path
global_dir_path = args.global_dir_path
shapes_dir_path = args.shapes_dir_path
list_all = args.all
track_only = args.track_only
report_track_system = args.system
verbose = args.verbose

if not tsection_file_path.is_file() :
    print( f'Error: tsection.dat file "{tsection_file_path}" does not exist.', file=sys.stderr)
    sys.exit(1)

if not global_dir_path :
    global_dir_path = tsection_file_path.resolve().parent
if not global_dir_path.is_dir() :
    print( f'Error: Global folder "{global_dir_path}" does not exist.', file=sys.stderr)
    sys.exit(1)

if not shapes_dir_path :
    shapes_dir_path = pathlib.Path(global_dir_path / 'SHAPES')
if not shapes_dir_path.is_dir() :
    print( f'Error: Shapes folder "{shapes_dir_path}" does not exist.', file=sys.stderr)
    sys.exit(1)

tsd_file = orts_tsection_dat.TSectionDatFile(tsection_file_path)
num_warn = tsd_file.parse_file()
(num_files, more_warn) = tsd_file.build_shape_file_list()
print(f'Info: tsection.dat parsed with {num_warn + more_warn} warnings; found {num_files} shape files referenced.', file=sys.stderr)

num_files = num_installed = num_other = 0
processed_file_list = list()
sys_count = {}
header_str = 'FileName,Category,Type,SubType,Author'
if list_all : header_str += ',Installed'
if report_track_system:
    for track_sys_key in track_systems :
        sys_count[track_sys_key] = 0
        header_str += f',"{track_sys_key}"'
    header_str += ',other'
print(header_str)

# some shape files are used by more than one shape; the dictionary key has a number added, but the object has just the file name
for file_key in tsd_file.shape_file_dict :
    shape_file = tsd_file.shape_file_dict[file_key]
    if track_only and not shape_file.category.startswith(orts_tsection_dat.C_TRACK) : continue

    filename = shape_file.filename
    if filename in processed_file_list : continue
    processed_file_list.append(filename)

    filepath = pathlib.Path(shapes_dir_path / filename)
    is_installed = filepath.is_file()
    if is_installed or list_all :
        num_files += 1
        if is_installed : num_installed += 1
        out_str = f'"{filename}",{shape_file.category},{shape_file.shape_type},"{shape_file.subtype}","{shape_file.shape_author}"'
        if list_all : out_str += ',y' if is_installed else ','

        if report_track_system :
            num_found = 0
            for track_sys_key in track_systems :
                track_sys_file_path = pathlib.Path(track_systems[track_sys_key]) / filename
                if track_sys_file_path.is_file() :
                    out_str += ',y'
                    sys_count[track_sys_key] += 1
                    num_found += 1
                else : out_str += ','
            if num_found > 0 : out_str += ','
            else : out_str += ',y' ; num_other += 1

        print(out_str)
# end for each shape file

print(f'Info: {num_files} files found, of which {num_installed} are installed.', file=sys.stderr)

if report_track_system :
    for track_sys_key in sys_count :
        print(f'{track_sys_key:<12}{sys_count[track_sys_key]: >6}', file=sys.stderr)
    print(f'{"other":<12}{num_other: >6}', file=sys.stderr)

exit(0)
