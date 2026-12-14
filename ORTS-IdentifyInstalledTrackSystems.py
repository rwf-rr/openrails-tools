#!/usr/bin/env python3
# ORTS-IdentifyInstalledTrackSystems - determine which track systems are installed in the Shapes folder
#
# Copyright (c) 2026 Roger Fischer. MIT License.
#

import orts_tsection_dat
import argparse
import pathlib
import math
import sys

GREEN = '\033[32m' ; YELLOW = '\033[33m' ; BLACK = '\033[0m'

NO_OVERLAP_CNT = 5  # when there is no overlap between track systems, 5 or fewer shapes are provided for checking
track_systems = {
    'OriginalTracks': { 'A1t0_3mStrt.s': 1297, 'A1t0_8mStrt.s': 1292, 'A1t15mStrt.s': 1293, 'A1t164r10d.s': 5446, 'A2t6000r5d.s': 17990, 'A1tYPnt6d.s': 3889,
                        'a1tHPnt2_0dRgt.s': 81708, 'Road2LCross.s': 766, 'DirtRoad4LStrt50m.s': 604, 'US1Rd4l1500r5d.s': 1153 },
    'XTracks': { 'A1t0_3mStrt.s': 1151, 'A1t0_8mStrt.s': 1107, 'A1t15mStrt.s': 973, 'A1t164r10d.s': 5883, 'A2t6000r5d.s': 10975, 'A1tYPnt6d.s': 6783,
                 'A10t44_46mStrt.s': 10591, 'a1tHPnt2_0dRgt.s': 81708, 'a2t100m7bridge2.s': 22691 },
    'ATracks': { 'A1t0_3mStrt.s': 2415, 'A1t0_8mStrt.s': 2404, 'A1t15mStrt.s': 2412, 'A1t164r10d.s': 13620, 'A2t6000r5d.s': 151733, 'A1tYPnt6d.s': 17281,
                 'A10t44_46mStrt.s': 131430, 'a1t2000r1dConcrete.s': 6153, 'a1tHPnt2_0dRgt.s': 34254, 'a2t65r15d.s': 41881,
                 'a1t0_2mstrt.s': 2403, 'a1t0_4mstrtconcrete.s': 2459, 'a1tpnt120r10drgtmnl.s': 27011, 'a2t45r45d.s': 122597 },
    'YTracks': { 'Y1t190-1-7.5_31mStrt.S': 1939, 'Y1t3Hz190-1-9Lft-Rgt.S': 7937, 'y1thz190-1-7.5lftshrt.s': 8642, 'Y2tSc1-9Xover.s': 8756 },
    'MTracks': { 'M1tPntNo24LftConcrete.s': -9187, 'M2tC0800d0100r.s': -33034, 'M_Tun_1tC0800d0050r.s': -10214, 'M2tC0130d0010r.s': -11117, 'M1tC1100d0010r.s': -2803 },
    'ScaleRail': { 'SR_4tCrv_c_01000r20d.s': 0, 'SR_1tSwt_w_ia03dL.s': -66443, 'SR_1tSwt_c_im10dL_Div.s': -96623, 'SR_1tXvr_w_11d.s': -9399, 'SR_1tBrg_w_100m.s': -10723 },
    'ZTracks': { 'Z1t54r20d.s': -135776, 'ZH1t2mStrt.s': -9394, 'MT1tPnt20dLft.s': -7646, 'ZG1tPnt20dRgt.s': -107427 },
    'USTracks': {},
    'US3Tracks': {},
    'NewRoads': { 'cr2l2wnaStrt5mnpslrr.s': 588, 'hwy2l2wna20r90dnp.s': 4034, 'hwy3lblankStrt20m.s': 778, 'hwy3lblankStrt5m.s': 773, 'SM_Sunken_Road.s': 557, 'Urban4LStrt5mnp_rr.s': 1038 },
    'ScaleRoads': { 'SR_Rural_2LStr_075m.s': -672, 'SR_Rural_4LCrv_4000r05d.s': -1430, 'SR_City_4LStr_085m.s': -1557, 'SR_Urban_4LCrv_1000r10d.s': -4411 }
}  # 0 indicates presence is enough, negative numbers indicate higher tolerance for the size difference

### main

parser = argparse.ArgumentParser(description='''Determine what track systems are installed in a Shapes folder.
Checks for the presence and size of a set of shape files. If most are present with very similar size,
then the track system is considered installed.''')
parser.add_argument('shapes_dir_path', type=pathlib.Path, help='The path to the SHAPES folder to check.')
parser.add_argument('-d', '--details', action='store_true', help='Report on all files, not just installed or not installed.')
parser.add_argument('-v', '--verbose', action='count', default=0, help='Be more verbose. Option may be repeated.')
args = parser.parse_args()
shapes_dir_path: pathlib.Path = args.shapes_dir_path
show_details: bool = args.details
verbose: int = args.verbose

if not shapes_dir_path.is_dir() :
    print( f'Error: Shapes folder "{shapes_dir_path}" does not exist.', file=sys.stderr)
    sys.exit(1)

for track_system_name in track_systems :
    file_list = track_systems[track_system_name]

    num_files = len(file_list)
    if num_files <= 0 : continue

    num_match = 0
    for filename in file_list :
        expected_size = file_list[filename]
        accepted_diff = int(expected_size * 0.03)
        if expected_size < 0 :
            expected_size = 0 - expected_size
            accepted_diff = int(expected_size * 0.1)
        file_path = shapes_dir_path / filename
        if not file_path.is_file() :
            if show_details : print(f'Shape {filename} does not exist in {shapes_dir_path}')
        elif expected_size == 0 :
            num_match += 1
            if show_details: print(f'{track_system_name:12} {filename:25} exists and that is good enough')
        else :
            file_stats = file_path.stat()
            file_size = file_stats.st_size
            actual_diff = int(math.fabs(file_size - expected_size))
            if show_details : print( f'{track_system_name:12} {filename:25} {file_size: >8} expect {expected_size: >8} diff {actual_diff}')
            if actual_diff < accepted_diff : num_match += 1
    # end for each filename

    if num_match >= num_files:
        print(f'{GREEN}{track_system_name} is installed{BLACK}')
    elif num_files > NO_OVERLAP_CNT and num_match >= (num_files - 2) :
        print(f'{YELLOW}{track_system_name} seems installed{BLACK}')
    else :
        print(f'{track_system_name} not found')
# end for each track system

exit(0)
