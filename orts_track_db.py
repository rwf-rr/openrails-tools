# orts_track_db.py - Module to parse Open Rails Train Simulator track database (.tdb) files.
#
# This module parses an Open Rails or Microsoft Train Simulator track database (.tdb) file.
# It creates a list of track shapes used, with counts of how many times they are used.
# Together with the orts_tsection_dat.py module, this module may be used to create a list
# of track files used.
#
# Copyright (c) 2026 Roger Fischer. MIT License.
#

import pathlib
import re
import sys

# Constants
MAX_INDEX = 40000
"""Largest index seen in tsection.dat version 60."""

# Track Node Types
NT_END = 'TrEndNode' ; NT_VECTOR = 'TrVectorNode' ; NT_JUNCTION = 'TrJunctionNode' ; NT_UNDEFINED = 'undefined'

verbose = 2  # may be changed directly from outside


def warn(level: int, message: str) :
    if level <= verbose : print(message, file=sys.stderr)
# end warn()


def find_end_of_block(block_text: str, start_offset: int, limit: int) -> int:
    """Find the end of the block and return its offset. Handles nested sub-blocks.
    start_offset is where to start searching for the end of the block.
    limit is the maximum number of characters to search across."""
    char_cnt = 1 ; sub_block_cnt = 0
    for i in range(start_offset, start_offset+limit) :
        if block_text[i] == ')' and sub_block_cnt <= 0 : break
        elif block_text[i] == ')' : sub_block_cnt -= 1
        elif block_text[i] == '(' : sub_block_cnt += 1
        char_cnt += 1
    return char_cnt + 1
# end function find_end_of_block


###########################################################################

class TrPin :
    """A link to an adjacent track node."""

    def __init__(self, other_node_index=-1, end_at_other_node=0) :
        self.other_node_ref = other_node_index
        """The index of the adjacent track node."""
        self.end_of_other = end_at_other_node
        """The adjacent node's end. 1 when the other node is flipped in regard to the pin's node."""
    # end constructor

# end class Pin


###########################################################################

class LocationReference :
    """A set of fields that define the location and orientation of a track node. Also called UiD.
    wz, wz and wuid identify the world location.tx and tz identify the tile.
    x, y, and z are the location within the tile. ax, ay, and az are the angle the node is rotated."""

    def __init__(self, wx=0, wz=0, wuid=0, tx=0, tz=0, x=0.0, y=0.0, z=0.0, ax=0.0, ay=0.0, az=0.0) :
        self.wx = wx ; self.wz = wz ; self.wuid = wuid
        self.tx = tx ; self.tz = tz
        self.x = x ; self.y = y; self.z = z
        self.ax = ax ; self.ay = ay ; self.az = az
    # end constructor

    def format_in_dot_notation(self, prefix_with_dot: str) -> str :
        uid_prefix = f'{prefix_with_dot}UiD.'
        out = f'{uid_prefix}WorldX: {self.wx}\n{uid_prefix}WorldZ: {self.wz}\n{uid_prefix}WorldFileUiD: {self.wuid}\n'
        out += f'{uid_prefix}TileX: {self.tx}\n{uid_prefix}TileZ: {self.tz}\n'
        out += f'{uid_prefix}X: {self.x}\n{uid_prefix}Y: {self.y}\n{uid_prefix}Z: {self.z}\n'
        out += f'{uid_prefix}AngleX: {self.ax}\n{uid_prefix}AngleY: {self.ay}\n{uid_prefix}AngleZ: {self.az}\n'
        return out
    # end format_in_dot_notation()

# end class LocationReference


###########################################################################

class TrVectorSection :
    """A section of track in a vector node. References a track shape in the tsection.dat."""

    def __init__(self, section_index=-1, shape_index=-1, flag1=0, flag2=0, location: LocationReference=None):
        self.section_ref = section_index
        """Index of the track section (in tsection.dat)."""
        self.shape_ref = shape_index
        """Index of track shape (in tsection.dat)."""
        self.flag1 = flag1
        """FLags set 1: tbd"""
        self.flag2 = flag2
        """FLags set 2. tbd"""
        self.location_uid = location
        """The location and orientation of the vector section."""
    # end constructor

    def format_in_dot_notation(self, prefix_with_dot: str, ordinal: int) -> str :
        vs_prefix = f'{prefix_with_dot}TrVectorSection({ordinal:0>3}).'
        out = f'{vs_prefix}SectionIndex : {self.section_ref}\n{vs_prefix}ShapeIndex: {self.shape_ref}\n'
        out += f'{vs_prefix}Flag1: {self.flag1:b}\n{vs_prefix}Flag2: {self.flag2:b}\n'
        out += self.location_uid.format_in_dot_notation(vs_prefix)
        return out
    # end format_in_dot_notation()

# end class VectorSection


###########################################################################

class TrackNode :
    """Represents a track node, either a vector node, junction node or end node.
    At this time, limited info is captured."""

    def __init__(self, index=-1, node_type=NT_UNDEFINED) :
        self.node_index = index
        """The index of the track node. -1 if not defined."""
        self.node_type = node_type
        """The type of the track node. One of EndNode, VectorNode or JunctionNode."""
        self.vector_section_list: list[TrVectorSection] = list()
        """The list of vector sections. For vector nodes only."""
        self.item_ref_list: list[int] = list()
        """The list of referenced track items. For vector nodes only."""
        self.num_in_pins = 0
        """The number on incoming pins from adjacent track nodes."""
        self.num_out_pins = 0
        """The number of outgoing links to adjacent track nodes."""
        self.pin_list: list[TrPin] = list()
        """The list of links to adjacent track nodes."""
        self.location_uid = None
        """The location and orientation of the track node. Vector Nodes have the location in the Vector Section."""
        self.shape_ref_list: list[int] = list()
        """List of referenced shape nodes (in tsection.dat). Zero for end nodes, one for junction nodes,
        one or more for vector nodes. Supplemental."""
    # end constructor

    @classmethod
    def format_header(cls) -> str :
        return 'NodeIndex,NodeType,#Sections,TrackShapeIndices,#InPins,InPinIdx/Dir,#OutPins,OutPinIdx/Dir'
    # end format_header()

    def format_row(self) -> str :
        """Format the data from the track node into a CSV row."""
        in_pins = out_pins = ''
        shapes = ';'.join(map(str, self.shape_ref_list))
        for i in range(0, self.num_in_pins) : in_pins += f'{self.pin_list[i].other_node_ref}/{self.pin_list[i].end_of_other};'
        for i in range(self.num_in_pins, len(self.pin_list)) : out_pins += f'{self.pin_list[i].other_node_ref}/{self.pin_list[i].end_of_other};'
        out = f'{self.node_index},{self.node_type},{len(self.vector_section_list)},"{shapes}",{self.num_in_pins},"{in_pins}",{self.num_out_pins},"{out_pins}"'
        return out
    # end format_row()

    def format_in_dot_notation(self, prefix_with_dot: str) -> str :
        node_prefix = f'{prefix_with_dot}TrackNode({self.node_index:0>4}).'
        out = f'{node_prefix}NodeIndex: {self.node_index}\n{node_prefix}NodeType: {self.node_type}\n'
        if self.node_type == NT_VECTOR :
            out += f'{node_prefix}TrVectorSections: {len(self.vector_section_list)}\n'
            vs_prefix = f'{node_prefix}TrVectorSections.'
            for i in range(0, len(self.vector_section_list)) :
                vs = self.vector_section_list[i]
                out += vs.format_in_dot_notation(vs_prefix, i)
            out += f'{node_prefix}TrItemRefs: {len(self.item_ref_list)}\n'
            for i in range(0, len(self.item_ref_list)) :
                out += f'{node_prefix}TrItemRefs.TrItemRef({i:0>2}).ItemIndex: {self.item_ref_list[i]}\n'
        elif self.node_type == NT_JUNCTION :
            out += f'{node_prefix}ShapeIndex: {self.shape_ref_list[0]}\n'
        pins_prefix = f'{node_prefix}TrPins.'
        out += f'{pins_prefix}InPins: {self.num_in_pins}\n'
        for i in range(0, self.num_in_pins) :
            out += f'{pins_prefix}InPin({i}).NodeIndex: {self.pin_list[i].other_node_ref}\n{pins_prefix}InPin({i}).NodeEnd: {self.pin_list[i].end_of_other}\n'
        out += f'{pins_prefix}OutPins: {self.num_out_pins}\n'
        for i in range(self.num_in_pins, len(self.pin_list)) :
            out += f'{pins_prefix}OutPin({i}).NodeIndex: {self.pin_list[i].other_node_ref}\n{pins_prefix}OutPin({i}).NodeEnd: {self.pin_list[i].end_of_other}\n'
        if self.location_uid :
            out += self.location_uid.format_in_dot_notation(node_prefix)
        return out
    # end format_in_dot_notation()

# end class TrackNode


###########################################################################

class TrItem :
    """Represents a track item (an object associated with a location on the track).
    May be one of many subtypes, such as signal item, speed post item, platform item, etc.
    Not yet implemented."""

    def __init__(self, item_id: int = -1, item_type: str = 'unknown') :
        self.item_id = item_id
        """The ID (index) of the track item."""
        self.item_type = item_type
        """The type of the track item."""
    # end constructor

# end class TrItem


###########################################################################

class TrackDB :
    """Represents the track database (.tdb) file. Provides methods to read and parse the file,
    and build a list of track nodes and track items. Only track nodes are currently implemented."""

    def __init__(self, file_path: pathlib.Path) :
        self.file_path = file_path
        """The path of the track DB (.tdb) file."""
        self.track_node_list: list[TrackNode] = list()
        """The list of track nodes, indexed by track node index. It should be a contiguous list."""
        self.track_item_list: list[TrItem] = list()
        """The list of tack items, indexed by the track item index. It should be a contiguous list."""
        self.track_shape_dict: dict[int, int] = {}
        """Dictionary of track shapes (from tsection.dat). Key is the track shape index, 
        value is the number of times the track shape is used in the track database. Supplemental."""
        self._file_text = ''
        """The full text of the track database (.tdb) file."""

        # read the file, which is either utf-16 or utf8
        file_bytes = self.file_path.read_bytes()
        enc = 'utf-8' if 0 < file_bytes[0] < 128 else "utf-16"
        self._file_text = file_bytes.decode(encoding=enc, errors='replace')
    # end constructor

    def parse_track_nodes(self) -> int :
        """Parse the track nodes section and build the list of track nodes.
        Returns the number of warnings."""

        num_nodes = num_matches = num_warn = 0
        match = re.search('^\\s*TrackNodes\\s+\\(\\s*(\\d+)\\s*', self._file_text, flags=re.IGNORECASE | re.MULTILINE)
        if not match or match.lastindex < 1 :
            warn(1, f'Warning: TrackNodes section not found in file {self.file_path}.')
            num_warn += 1
        else :
            num_nodes = int(match.group(1))
            self.track_node_list = [None] * (num_nodes + 1)

            nodes_text = self._file_text[match.end():]
            offset = 0
            matches = re.finditer('^\\s*TrackNode\\s+\\(\\s*(\\d+)\\s*', nodes_text, flags=re.IGNORECASE | re.MULTILINE)
            # matches always evaluates to True; there is no easy way to check if it did not find any matches
            for match in matches:
                num_matches += 1
                node_index = int(match.group(1))
                track_node = TrackNode(node_index)
                offset = match.end()
                end_offset = offset + find_end_of_block(nodes_text, offset, 30000)  # largest seen so far is 20K

                m1 = re.search('TrVectorNode\\s+\\(\\s*', nodes_text[offset:end_offset], flags=re.IGNORECASE | re.MULTILINE)
                if m1 :
                    track_node.node_type = NT_VECTOR
                    num_warn += self._parse_vector_node(nodes_text[offset + m1.end():end_offset], node_index, track_node)
                else :
                    m2 = re.search('TrJunctionNode\\s+\\(\\s*', nodes_text[offset:end_offset], flags=re.IGNORECASE | re.MULTILINE)
                    if m2 :
                        track_node.node_type = NT_JUNCTION
                        num_warn += self._parse_junction_node(nodes_text[offset + m2.end():end_offset], node_index, track_node)
                    else :
                        m3 = re.search('TrEndNode\\s+\\(\\s*', nodes_text[offset:end_offset], flags=re.IGNORECASE | re.MULTILINE)
                        if m3 :
                            track_node.node_type = NT_END
                            # nothing else specific to end nodes
                        else :
                            warn(2, f'Subtype not found for Track Node with index {node_index}.')
                            num_warn += 1
                # end if vector node or junction node or end node

                m = re.search('TrPins\\s+\\(\\s*(\\d+)\\s+(\\d+)\\s+', nodes_text[offset:end_offset], flags=re.IGNORECASE | re.MULTILINE)
                if not m or m.lastindex < 2 :
                    warn(2, f'Warning: TrPins section missing for Track Node with index {node_index}.')
                    num_warn += 1
                else :
                    track_node.num_in_pins = int(m.group(1))
                    track_node.num_out_pins = int(m.group(2))
                    num_warn += self._parse_pins(nodes_text[offset + m.end():end_offset], node_index, track_node)

                m = re.search('UiD\\s+\\(\\s*', nodes_text[offset:end_offset], flags=re.IGNORECASE | re.MULTILINE)
                if m :
                    num_warn += self._parse_uid(nodes_text[offset + m.end():end_offset], node_index, track_node)

                self.track_node_list[node_index] = track_node   # PyCharm gives a false warning about node_index
                offset = end_offset
            # end for each track node
        # end if TrackNodes block found

        if num_matches != num_nodes :
            warn(1, f'Warning: Track Nodes mismatch, expected {num_nodes}, found {num_matches}.')
            num_warn += 1
        elif num_matches == 0 :
            warn(1, f'Warning: No Track Nodes found, expected {num_nodes}.')
            num_warn += 1

        return num_warn
    # end parse_track_nodes()

    def _parse_vector_node(self, text_block: str, node_index: int, track_node: TrackNode) -> int :
        """Parse a Vector Node. Appends to the Track Node's vector list and item reference list.
        Returns the number of warnings."""
        num_warn = 0

        m = re.search('TrVectorSections\\s+\\(\\s*(\\d+)\\s*', text_block, flags=re.IGNORECASE | re.MULTILINE)
        if not m or m.lastindex < 1 :
            warn(2, f'Warning: TrVectorSections block not found for Track Node with index {node_index}.')
            num_warn += 1
        else :
            num_sections = int(m.group(1))
            num_matches = 0
            # <section-index> <shape-index> <wx> <wz> <wuid> <f1> <f2> <not-used> <tx> <tz> <x> <y> <z> <ax> <ay> <az>
            matches = re.finditer('\\s*(\\d+)\\s+(\\d+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s*',
                                  text_block[m.end():], flags=re.IGNORECASE | re.MULTILINE)
            # matches always evaluates to True; there is no easy way to check if it did not find any matches
            for match in matches :
                if match.lastindex < 16 :
                    warn(2, f'Warning: failed to parse TrVectorSection {num_matches} for Vector Node with index {node_index}.')
                    num_warn += 1
                else :
                    num_matches += 1
                    section_index = int(match.group(1))
                    shape_index = int(match.group(2))
                    track_node.shape_ref_list.append(shape_index)
                    flag_1 = int(match.group(6)) ; flag_2 = int(match.group(7))
                    location = LocationReference(int(match.group(3)), int(match.group(4)), int(match.group(5)), int(match.group(9)), int(match.group(10)),
                                                 float(match.group(11)), float(match.group(12)), float(match.group(13)), float(match.group(14)), float(match.group(15)), float(match.group(16)), )
                    vector_section = TrVectorSection(section_index, shape_index, flag_1, flag_2, location)
                    track_node.vector_section_list.append(vector_section)
            # end for each vector section (match)

            if num_matches != num_sections :
                warn(2, f'Warning: Vector Sections mismatch for track node with index {node_index}, expected {num_sections}, found {num_matches}.')
                num_warn += 1
        # end vector sections

        m = re.search('TrItemRefs\\s+\\(\\s*(\\d+)\\s*', text_block, flags=re.IGNORECASE | re.MULTILINE)
        if not m or m.lastindex < 1 :
            warn(3, f'Note: No TrItemRefs block found for Track Node with index {node_index}.')
        else :
            num_item_refs = int(m.group(1))
            num_matches = 0
            matches = re.finditer('TrItemRef\\s+\\(\\s*(\\d+)\\s*\\)', text_block[m.end():], flags=re.IGNORECASE | re.MULTILINE)
            # matches always evaluates to True; there is no easy way to check if it did not find any matches
            for match in matches :
                if match.lastindex < 1 :
                    warn(2, f'Warning: failed to parse ItemRef {num_matches} for Vector Node with index {node_index}.')
                    num_warn += 1
                else :
                    num_matches += 1
                    item_index = match.group(1)
                    track_node.item_ref_list.append(item_index)
            # end for each item reference (match)

            if num_matches != num_item_refs:
                warn(2, f'Warning: Item Reference mismatch, expected {num_item_refs}, found {num_matches}.')
                num_warn += 1
            elif num_matches == 0 :
                warn(2, f'Warning: No pints found, expected {num_item_refs}.')
                num_warn += 1
        # end item references

        return num_warn
    # end parse_vector_node()

    def _parse_junction_node(self, text_block: str, node_index: int, track_node: TrackNode) -> int :
        """Parse a Junction Node. Add to the Track Node's shape list. Returns the number of warnings."""
        num_warn = 0
        m = re.search('\\s*\\S+\\s+(\\d+)\\s+[^)]*\\)', text_block, flags=re.IGNORECASE | re.MULTILINE)
        if not m or m.lastindex < 1:
            warn(2, f'Warning: Shape index not found for JunctionNode with index {node_index}.')
            num_warn += 1
        else :
            track_node.node_type = NT_JUNCTION
            shape_index = int(m.group(1))
            track_node.shape_ref_list.append(shape_index)
        return num_warn
    # end parse_junction_node()

    def _parse_pins(self, text_block: str, node_index: int, track_node: TrackNode) -> int :
        """Parse the TrPins block of a track node. Adds the pins to the track node. Returns the number of warnings."""
        num_matches = num_warn = 0
        num_pins = track_node.num_in_pins + track_node.num_out_pins
        matches = re.finditer('TrPin\\s+\\(\\s*(\\d+)\\s+(\\d+)\\s*\\)', text_block, flags=re.IGNORECASE | re.MULTILINE)
        # matches always evaluates to True; there is no easy way to check if it did not find any matches
        for match in matches:
            if match.lastindex < 2:
                warn(2, f'Warning: failed to parse TrPin {num_matches} for Track Node with index {node_index}.')
                num_warn += 1
            else:
                num_matches += 1
                other_node_index = int(match.group(1))
                end_at_other_node = int(match.group(2))
                pin = TrPin(other_node_index, end_at_other_node)
                track_node.pin_list.append(pin)
        # end for each item reference (match)

        if num_matches != num_pins :
            warn(2, f'Warning: Pin mismatch, expected {num_pins}, found {num_matches}.')
            num_warn += 1
        elif num_matches == 0 :
            warn(2, f'Warning: No Pins found, expected {num_pins}.')
            num_warn += 1

        return num_warn
    # end parse_pins()

    def _parse_uid(self, text_block: str, node_index: int, track_node: TrackNode) -> int :
        """Parse a location UiD. Adds the UiD to the Track Node. Returns the number of warnings."""
        num_warn = 0
        # <wx> <wz> <wid> <not-used> <tx> <tz> <x> <y> <z> <ax> <ay> <az>
        m = re.search('\\s*(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)\\s*',
                      text_block, flags=re.IGNORECASE | re.MULTILINE)
        if not m or m.lastindex < 12 :
            warn(2, f'Warning: failed to parse location UiD for Track Node with index {node_index}.')
            num_warn += 1
        else:
            location = LocationReference(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(5)), int(m.group(6)),
                                         float(m.group(7)), float(m.group(8)), float(m.group(9)), float(m.group(10)), float(m.group(11)), float(m.group(12)))
            track_node.location_uid = location
        return num_warn


    def get_counts(self) -> [int, int] :
        """Count the number of tracks nodes, total and by type.
        Returns number of tract nodes, vector_nodes, junction_nodes, and end_nodes."""
        num_track_nodes = num_vector_nodes = num_junction_nodes = num_end_nodes = num_other = 0
        for tn in self.track_node_list :
            if tn and tn.node_index >= 0 :
                num_track_nodes += 1
                if tn.node_type == NT_VECTOR : num_vector_nodes += 1
                elif tn.node_type == NT_JUNCTION : num_junction_nodes += 1
                elif tn.node_type == NT_END : num_end_nodes += 1
                else : num_other += 1
        if num_other > 0 : warn(1, f'Warning: {num_other} undefined track nodes found.')
        return num_track_nodes, num_vector_nodes, num_junction_nodes, num_end_nodes
    # end get_counts()

    def build_track_shape_list(self):
        """Build the track shape list. It is a dictionary with the track shape index as the key and the count of use as the value."""
        for track_node in self.track_node_list :
            if not track_node or track_node.node_index == -1 : continue
            for shape_index in track_node.shape_ref_list :
                if shape_index in self.track_shape_dict : self.track_shape_dict[shape_index] += 1
                else : self.track_shape_dict[shape_index] = 1
    # end build_track_shape_list()

# end class TrackDatabase


###########################################################################

if __name__ == "__main__" :
    import argparse

    parser = argparse.ArgumentParser(description='''Parse the specified track database (.tdb) file. TrItems are not yet implemented.''')
    parser.add_argument('tdb_file_path', type=pathlib.Path, help='The path to a route\'s track database (.tdb) file.')
    parser.add_argument('-dn', '--dump-nodes', action='store_true', help='Dump the Track Nodes (in an abbreviated form).')
    parser.add_argument('-ds', '--dump-shapes', action='store_true', help='Dump the shape counts (track shape index and number of times used).')
    parser.add_argument('-dd', '--dump-dot_notation', action='store_true', help='Dump the Track DB in dot notation.')
    parser.add_argument('-v', '--verbose', action='count', default=0, help='Be more verbose. Option may be repeated.')

    args = parser.parse_args()
    tdb_file_path = args.tdb_file_path
    verbose = args.verbose
    dump_shape_counts = args.dump_shapes
    dump_nodes = args.dump_nodes
    dump_dot_notation = args.dump_dot_notation

    if not tdb_file_path.is_file() :
        print( f'Error: Track Database (.tdb) file "{tdb_file_path}" does not exist.', file=sys.stderr)
        sys.exit(1)

    tdb = TrackDB(tdb_file_path)
    num_warn = tdb.parse_track_nodes()

    print(f'Info: parsed the track database file, {num_warn} warnings.', file=sys.stderr)
    (num_track_nodes, num_vector_nodes, num_junction_nodes, num_end_nodes) = tdb.get_counts()
    print(f'Info: {num_track_nodes} track nodes, {num_vector_nodes} vector nodes, {num_junction_nodes} junction nodes, {num_end_nodes} end nodes.', file=sys.stderr)

    tdb.build_track_shape_list()
    print(f'info: {len(tdb.track_shape_dict)} unique shapes in {num_track_nodes} track nodes', file=sys.stderr)

    if dump_nodes :
        print(TrackNode.format_header())
        for tn in tdb.track_node_list :
            if not tn or tn.node_index < 0 : continue
            print(tn.format_row())

    if dump_shape_counts :
        print('TrackShapeIndex,NumUsed')
        for key, value in sorted(tdb.track_shape_dict.items(), key=lambda item: item[1], reverse=True):
            print(f'{key: >15},{value: >7}')

    if dump_dot_notation :
        print(f'TrackDB.TrackNodes: {num_track_nodes}')
        for tn in tdb.track_node_list :
            if not tn or tn.node_index < 0 : continue
            print(tn.format_in_dot_notation('TrackDB.TrackNodes.'), end='')

    exit(0)
# end module orts_track_db.py
