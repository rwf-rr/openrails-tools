# orts_tsection_dat.py - Module to parse Open Rails Train Simulator tsection.dat files.
#
# This module parses an Open Rails or Microsoft Train Simulator tsection.dat file.
# It is intended to create an augmented representation of the defined track objects in the form of a CSV file.
# As such it treats most fields as strings (not numbers).
# The module also parses the informal (as comments) section of authors.
#
# To use this module:
# - Instantiate a TSectionDatFile, eg: tsection_dat = orts_tsection_dat.TSectionDatFile(<file-path>)
# - Parse the file, eg: tsection_dat.parse_file()
# - Access the data, eg:
#   - list_of_sections = tsection_dat.track_sections.sections_list
#   - a_section = tsection_dat.track_sections.get_section(<index>)
#   - list_of_shapes = tsection_dat.track_shapes.shape_list
#   - a_shape = tsection_dat.track_shapes.get_shape(<index>)
#   - list_of_shape_files = tsection_dat.shape_files
#   - a_shape_file = tsection_dat.shape_files[<file-name>]
#
# Class TSectionDatFile represents the tsection.dat file. It comprises the track section authors, track sections,
# track shape authors, and track shapes. It adds a supplemental list, track files, which represents the combination
# of shapes and sections, indexed by shape file name.
#
# Class AuthorsList represents a list of authors. Two forms are captured: on list consists of tuples author,
# start-index and end-index; the other is by index (for quick lookup).
#
# Class TrackSection represents a track section, all the attributes used by ORTS (and MSTS) and some added attributes,
# such as imperial measures and the author.
#
# Class TrackSectionsList represents the list of track sections, indexed by the section index.
#
# Class TrackShape represents a track shape, all the attributes used by ORTS (and MSTS) and some added attributes,
# such as imperial measures and the author.
#
# Class TrackShapesList represents the list of track shapes, indexed by the shape index.
#
# Class ShapeFile represents an expanded view of a TrackShape, indexed by file name. When multiple shape indices
# reference the same shape file, a suffix is added to the filename used for indexing.
#
# Copyright (c) 2026 Roger Fischer. MIT License.
#

import pathlib
import math
import re
import sys

# Constants
MAX_INDEX = 40000
"""Largest index seen in tsection.dat version 60."""
FT_PER_M = 3.28084  # feet per meter

# track category and types
C_ROAD = 'Road' ; C_TRACK = 'Track' ; C_TUNNEL_SUFFIX = '-Tunnel' ; C_NOT_DEFINED = 'undefined'
T_TRACK = 'track' ; T_ROAD = 'road'
T_CURVED = 'curved' ; T_LEFT = 'left' ; T_RIGHT = 'right' ; T_CURVED_LEFT = 'curved-left' ; T_CURVED_RIGHT = 'curved-right'
T_STRAIGHT = 'straight' ; T_COMPOUND = 'compound'
T_JUNCTION = 'junction' ; T_JUNCTION_LEFT = 'junction-left' ; T_JUNCTION_RIGHT = 'junction-right' ; T_JUNCTION_3WAY = 'junction-3way'
T_JUNCTION_SLIP = 'junction-slip' ; T_JUNCTION_CURVED_LEFT = 'junction-curved-left' ; T_JUNCTION_CURVED_RIGHT = 'junction-curved-right'
T_CROSSING = 'crossing' ; T_TURNTABLE = 'turntable' ; T_NOT_DEFINED = 'undefined' ; T_INDETERMINATE = 'indeterminate'
V_MIXED = 'mixed'

########################################################################


class Warn :
    """Static class to output a warning messages."""
    CTX_ALL = 'All' ; CTX_FILE = 'Files' ; CTX_SHAPE = 'Shapes' ; CTX_SECTION = 'Sections' ; CTX_AUTHOR = 'Authors' ; CTX_TSECTION = 'TSection'
    context = 'Main' ; scope = [CTX_ALL] ; level = 9 ; detail = False

    @classmethod
    def set_context(cls, context: str) :
        cls.context = context
    # end function set_context

    @classmethod
    def set_scope_and_level(cls, scope: list[str], level: int, detail: bool = False) :
        cls.scope = scope
        cls.level = level
        cls.detail = detail
    # end function set_scope_and_level

    @classmethod
    def warn(cls, level: int, message: str, addl_txt: str = ''):
        if level <= cls.level and (Warn.CTX_ALL in cls.scope or cls.context in cls.scope) :
            msg = 'Warning - {}: {}'.format(cls.context, message)
            if cls.detail : msg += addl_txt
            print(msg, file=sys.stderr)
        return
    # end function warn

# end class Warn

########################################################################


class AuthorsList :
    """Represents the list of authors and their index ranges as defined in the comments section of some tsection.dat files."""
    NO_AUTHOR = '__undefined__' ; NOT_FOUND = '__not-found__'

    def __init__(self, size: int) :
        self._size = size + 1
        self.authors = []
        """List of authors, each author as a tuple of name, first-index, and last-index."""
        self.authors_by_idx = [AuthorsList.NO_AUTHOR] * self._size
        """List of authors, indexed by section or shape index."""
    # end constructor

    def _add_author_indices(self, first_idx: int, last_idx: int, author_name: str) :
        """Add an author to the index list. Returns the number of indices added."""
        for idx in range(first_idx, last_idx+1) :
            self.authors_by_idx[idx] = author_name
        return last_idx - first_idx + 1
    # end function add_author

    def parse_authors(self, keyword: str, text_block: str) -> (int,int,int):
        """Parse a block of text that may include a list of authors with start and end indices.
        Returns the number of characters processed, the number of authors parsed, and the number of warnings."""
        # eg: Shapes 39900-39999 are Okrasa Ghia's Narrow Gauge shapes

        num_chars = num_parsed = num_warn = 0
        regex = f'{keyword}\\s+(\\d+)(.*)$'  # eg. '^Sections\\s+(\\d+)(.*)$'
        matches = re.finditer(regex, text_block, flags=re.IGNORECASE | re.MULTILINE)
        # matches always evaluates to True; there is no easy way to check if it did not find any matches
        for match in matches:
            end_num = -1 ; author = AuthorsList.NOT_FOUND
            start_num = int(match.group(1))
            text = match.group(2).strip()
            if not text.startswith('-'):
                end_num = start_num
                author = match.group(2).strip()
            else:
                m2 = re.search('-\\s*(\\d+)\\s+(.*)', text, flags=re.IGNORECASE)
                if not m2 or m2.lastindex < 2:
                    Warn.warn(2, f'Warning: Unable to find end-number and author in "{text}"')
                    num_warn += 1
                else:
                    end_num = int(m2.group(1))
                    author = m2.group(2).strip()
            num_chars = match.end()
            self.authors.append([author, start_num, end_num])
            self._add_author_indices(start_num, end_num, author)
            num_parsed += 1
        # end for each match
        if num_parsed <= 0 :
            Warn.warn(1, 'Unable to find authors ("<n1>-<n2> <author>")')
            num_warn += 1
        return num_chars, num_parsed, num_warn
    # end function parse_authors

    def get_author(self, index: int) :
        """Get the author for an index."""
        return self.authors_by_idx[index] if index < len(self.authors_by_idx) else AuthorsList.NOT_FOUND
    # end function get_authors

    def get_counts(self) -> tuple[int, int]:
        """Get the total number of indices with a defined author and the number of unique authors."""
        defined_indices = sum(
            1 for author in self.authors_by_idx if author not in [AuthorsList.NO_AUTHOR, AuthorsList.NOT_FOUND])
        unique_authors = set(self.authors_by_idx)
        unique_authors.difference_update([AuthorsList.NO_AUTHOR, AuthorsList.NOT_FOUND])
        return defined_indices, len(unique_authors)
    # end function get_counts

    def get_counts_per_author(self) -> dict[str, int]:
        counts = {}
        for author in self.authors_by_idx:
            if author in [AuthorsList.NO_AUTHOR, AuthorsList.NOT_FOUND]: continue
            if author in counts:
                counts[author] += 1
            else:
                counts[author] = 1
        return counts
    # end function get_counts_per_author

# end class Authors

########################################################################


class TrackSection :
    """
    Represents a TrackSHape block, a section of track or road. Is either a straight or curved section.
    Added fields are section type, imperial measures, and calculated track length for curves.
    Values are strings, as they are intended to be exported to a spreadsheet.
    """

    def __init__(self, index=-1, gauge_m='', length_m='', radius_m='', angle_d='', skew_d='', author='') :
        """Create a TrackSection object, either undefined or with the specified values."""
        self.index = index
        self.gauge_m = reduce_precision(gauge_m)
        self.length_m = reduce_precision(length_m)
        self.radius_m = reduce_precision(radius_m)
        self.angle_d = reduce_precision(angle_d)
        self.skew_d = reduce_precision(skew_d)
        self.author = author
        self.type = T_NOT_DEFINED

        if index >= 0 :
            try :
                self.gauge_ft = reduce_precision(float(self.gauge_m) * FT_PER_M) if self.gauge_m != '' else ''
                self.length_ft = reduce_precision(float(self.length_m) * FT_PER_M) if self.length_m != '' else ''
                self.radius_ft = reduce_precision(float(self.radius_m) * FT_PER_M) if self.radius_m != '' else ''
                self.curve_degree = (reduce_precision(114.592 * math.asin(15.24/float(self.radius_m))) if float(self.radius_m) > 15.24 else '>90') if self.radius_m != '' else ''
                if self.angle_d != '' and self.radius_m != '' :
                    self.length_m = reduce_precision(math.fabs(float(self.radius_m) * math.radians(float(self.angle_d))))
                    self.length_ft = reduce_precision(float(self.length_m) * FT_PER_M)
                    if float(self.angle_d) < 0.0 : self.type = T_CURVED_LEFT
                    elif float(self.angle_d) > 0.0 : self.type = T_CURVED_RIGHT
                elif self.length_m != '' :
                    self.type = T_STRAIGHT
                else : self.type = T_INDETERMINATE
            except Exception as ex :  # only expect ValueError
                Warn.warn(2, f'Failed to create Track Section with index {index}, exception {type(ex).__name__}, args: {ex.args}')
    # end constructor

    def is_curve(self):
        return self.type in [T_CURVED_LEFT, T_CURVED_RIGHT]

    def is_straight(self):
        return self.type in [T_STRAIGHT]

    def format_row(self) :
        if self.index == -1 : return '-1,unused'
        return f'{self.index},{self.type},{self.length_m},{self.radius_m},{self.angle_d},{self.length_ft},{self.radius_ft},{self.curve_degree},{self.skew_d},{self.gauge_m},{self.gauge_ft},"{self.author}"'
    # end function format_row

    @classmethod
    def format_header(cls) :
        return 'SectionIdx,Type,"Length [m]","Radius [m]","Angle [°]","Length [ft]","Radius [ft]",CurveDegree,"Skew [°]","Gauge [m]","Gauge [ft]",Author'
    # end function format_header

# end class TrackSection

########################################################################


class TrackSectionsList :
    """Represents the TrackSections list in the tsection.dat file."""

    def __init__(self, size: int) :
        self._size = size + 1
        self.section_list = [TrackSection()] * self._size
        """List of track sections, indexed by the section index."""
        self.bad_indices: set[int] = set()
        """List of track section indices that have parsing issues."""

    def parse_sections(self, sections_text: str, authors: AuthorsList) -> [int, int, int, int]:
        """Parse the track sections block and create the list of track sections."""
        # eg: TrackSection ( 39843
        #      SectionSize ( 1.5 0 )
        #      SectionCurve ( 8000.0 5 )
        #     )

        offset = num_matches = num_warn = 0
        matches = re.finditer('^\\s*TrackSection\\s+\\(\\s*(\\d+)\\s*', sections_text, flags=re.IGNORECASE | re.MULTILINE)
        # matches always evaluates to True; there is no easy way to check if it did not find any matches
        for match in matches :
            num_matches += 1
            section_idx = int(match.group(1))
            offset = match.end()
            gauge_m = length_m = radius_m = angle_d = skew_d = ''
            size_found = curve_found = False
            for _ in range(6) :   # hard limit for safety
                next_text = sections_text[offset:offset+200]  # enough for largest TrackSection block in v60
                if next_text.lstrip()[0] == ')' :
                    break   # end of TrackSection block, go to next match
                m = re.search('\\s*([^ ()\t\n\r\f\v]+)\\s+\\(', next_text[:30])  # enough for largest token
                if not m or m.lastindex < 1 :
                    Warn.warn(3, f'Unable to find token after TrackSection for index {section_idx}', ' in string\n' + next_text)
                    num_warn += 1 ; self.bad_indices.add(section_idx)
                    break  # go to next match (TrackSection block)
                elif m.group(1).lower() == 'sectionsize' :
                    m2 = re.search('SectionSize\\s+\\(\\s*([^ ()\t\n\r\f\v]+)\\s+([^ ()\t\n\r\f\v]+)\\s*\\)', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 2 :
                        Warn.warn(3, f'Unable to find gauge and length in Track Section with index {section_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(section_idx)
                        offset += skip_to_end_of_block(sections_text, offset, 50)
                    else :
                        size_found = True
                        gauge_m = m2.group(1)
                        length_m = m2.group(2)
                        offset += m2.end()
                elif m.group(1).lower() == 'sectioncurve' :
                    m2 = re.search('SectionCurve\\s+\\(\\s*([^ ()\t\n\r\f\v]+)\\s+([^ ()\t\n\r\f\v]+)\\s*\\)', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 2 :
                        Warn.warn(3, f'Unable to find radius and angle in Track Section with index {section_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(section_idx)
                        offset += skip_to_end_of_block(sections_text, offset, 50)
                    else :
                        curve_found = True
                        radius_m = m2.group(1)
                        angle_d = m2.group(2)
                        offset += m2.end()
                elif m.group(1).lower() == 'sectionskew' :
                    m2 = re.search('SectionSkew\\s+\\(\\s*([^ ()\t\n\r\f\v]+)\\s*\\)', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 1 :
                        Warn.warn(3, f'Unable to find skew in Track Section with index {section_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(section_idx)
                        offset += skip_to_end_of_block(sections_text, offset, 50)
                    else :
                        skew_d = m2.group(1)
                        offset += m2.end()
                elif m.group(1).lower() == 'waterscoop':
                    # ignore
                    offset += m.end() ; offset += skip_to_end_of_block(sections_text, offset, 50)
                else :
                    Warn.warn(3, f'Unexpected token "{m.group(1)}" in Track Section with index {section_idx}', ' in string\n' + match.group() + next_text)
                    num_warn += 1 ; self.bad_indices.add(section_idx)
                    offset += m.end() ; offset += skip_to_end_of_block(sections_text, offset, 50)
            # end for each token in TrackSection block

            if not size_found and not curve_found :
                Warn.warn(2, f'Neither SectionSize nor SectionCurve found in Track Section with index {section_idx}')
                num_warn += 1 ; self.bad_indices.add(section_idx)
                continue  # ignore this TrackSection block

            author = authors.authors_by_idx[section_idx] if section_idx < self._size else ''
            track_section = TrackSection(section_idx, gauge_m, length_m, radius_m, angle_d, skew_d, author)
            self.section_list[section_idx] = track_section
        # end for each match (TrackSection block)

        if num_matches <= 0 :
            Warn.warn( 1, '*** No Track Sections found ***')
            num_warn += 1

        return offset, num_matches, num_warn, len(self.bad_indices)
    # end function parse_sections

    def get_counts(self) -> tuple[int, int, int, int] :
        """Count the track sections by type: all, straight, left, right."""
        num_straight = num_curved_left = num_curved_right = num_indeterminate = num_undefined = 0
        for ts in self.section_list :
            if ts is None or ts.index < 0 :  num_undefined += 1
            elif ts.type == T_STRAIGHT : num_straight += 1
            elif ts.type == T_CURVED_LEFT : num_curved_left += 1
            elif ts.type == T_CURVED_RIGHT : num_curved_right += 1
            elif ts.type == T_INDETERMINATE : num_indeterminate += 1
            else : num_undefined += 1
        num_all = num_straight + num_curved_left + num_curved_right
        return num_all, num_straight, num_curved_left, num_curved_right
    # end function get_counts

    def get_section(self, index) -> TrackSection :
        """Get a track section by index (string or integer).
        May return an undefined section (index is -1)."""
        section = TrackSection(-1) ; num_idx = -1
        if type(index) == int :
            num_idx = index
        else :
            try :
                num_idx = int(index.strip())
            except Exception : pass
        if 0 <= num_idx < len(self.section_list) : section = self.section_list[num_idx]
        return section
    # end function get_section

# end class TrackSectionList

########################################################################


class ShapePath :
    """Represents a SectionIdx block, a path consisting of one or more track section references within a track shape.
        Values are strings, as they are intended to be exported to a spreadsheet."""

    def __init__(self, initial_angle_d='', section_refs='') :
        self.initial_angle_d = initial_angle_d
        """The angle from the X axis at which the path starts, in string form. Negative is left, positive is right."""
        self.section_refs = section_refs
        """The list of section indices referenced, in string form, space separated."""
        self.type = T_NOT_DEFINED  # will be set later, as more context is required
        """The type of the path. Curved, unless all sections are straight."""
    # end constructor

    def set_type(self, shape_idx: int, main_path_idx: str, section_list: list[TrackSection]) -> int :
        """Set the type of the Track Shape, based on the referenced track sections.
        Returns the number of warnings reported."""
        num_warn = 0
        new_type = T_INDETERMINATE
        if self.section_refs != '' :
            ref_list = self.section_refs.split()
            if len(ref_list) == 1 :
                idx = int(ref_list[0])
                if section_list[idx].index < 0 :
                    Warn.warn(2, f'Undefined Section {idx} referenced from Shape {shape_idx}.')
                    num_warn += 1
                else :
                    new_type = section_list[idx].type
            else :
                num_refs = len(ref_list)
                num_straight = num_left = num_right = 0
                # idx in range(0, len(ref_list)) :
                for idx in ref_list :
                    if section_list[int(idx)].index < 0 :
                        Warn.warn(2, f'Undefined Section {idx} referenced from Shape {shape_idx}.')
                        num_warn += 1
                    elif section_list[int(idx)].type == T_STRAIGHT : num_straight += 1
                    elif section_list[int(idx)].type == T_CURVED_LEFT : num_left += 1
                    elif section_list[int(idx)].type == T_CURVED_RIGHT : num_right += 1
                if num_straight == num_refs : new_type = T_STRAIGHT
                elif num_left == num_refs : new_type = T_CURVED_LEFT
                elif num_right == num_refs : new_type = T_CURVED_RIGHT
                elif num_left == 0 : new_type = T_CURVED_RIGHT
                elif num_right == 0 : new_type = T_CURVED_LEFT
                else : new_type = T_COMPOUND
        self.type = new_type
        return num_warn
    # end function set_type

# end class ShapePath

########################################################################


class TrackShape :
    """
    Represents a TrackShape block, a placeable piece of track or road, as represented by a shape file.
    May have multiple paths (routes), and each path may consist of multiple track sections.
    Added fields are category (road, track), type, imperial units, author, etc.
    Values are strings, as they are intended to be exported to a spreadsheet.
    """

    def __init__(self, index=-1, filename='', num_paths='', path_list: list[ShapePath] = None, main_path_idx='', clearance_dist_m='', is_tunnel='',
                 is_road='', is_manual_junction='', is_crossover='', num_crossing_points='', author='', num_section_refs=0, num_unique_refs=0) :
        self.index = index
        self.filename = filename
        self.num_paths = num_paths
        self.path_list = path_list
        """The list of paths (SectionIdx blocks), as ShapePath (initial angle and string-list of referenced track sections."""
        self.main_path_idx = main_path_idx
        self.clearance_dist_m = reduce_precision(clearance_dist_m)
        self.is_tunnel = is_tunnel
        self.is_road = is_road
        self.is_manual_junction = is_manual_junction
        self.is_crossover = is_crossover
        self.num_crossing_points = num_crossing_points
        self.author = author
        self.num_section_refs = num_section_refs
        self.num_unique_refs = num_unique_refs
        self.category = C_NOT_DEFINED
        self.type = T_NOT_DEFINED

        if self.index >= 0 :
            try :
                self.category = C_ROAD if is_road else C_TRACK
                if self.is_tunnel : self.category += C_TUNNEL_SUFFIX
                self.clearance_dist_ft = reduce_precision(float(self.clearance_dist_m) * FT_PER_M) if self.clearance_dist_m != '' else ''
                if 'Turntable' in self.filename or 'trnsfertble' in self.filename : self.type = T_TURNTABLE
                elif 'Slip' in self.filename : self.type = T_JUNCTION_SLIP
                elif self.is_crossover or self.num_crossing_points != '' : self.type = T_CROSSING
                elif (num_paths != '' and int(num_paths) > 1) and (is_manual_junction or main_path_idx != '' or clearance_dist_m != '') : self.type = T_JUNCTION
                else : self.type = self.determine_if_straight_or_curved(self.path_list)
            except Exception as ex:  # only expect ValueError
                Warn.warn(2, f'Failed to create Track Shape with index {index}, exception {type(ex).__name__}, args: {ex.args}')
    # end constructor

    def determine_if_straight_or_curved(self, path_list: [ShapePath]) -> str :
        """Determine the Track Shape type, if it is straight or curved, based on the paths."""
        new_type = T_INDETERMINATE
        if path_list and len(path_list) > 0 :
            num_paths = len(path_list)
            num_straight = num_left = num_right = 0
            for path in path_list :
                if path.type == T_STRAIGHT : num_straight += 1
                elif path.type == T_CURVED_LEFT : num_left += 1
                elif path.type == T_CURVED_RIGHT : num_right +=1
            if num_straight == num_paths : new_type = T_STRAIGHT
            elif num_left == num_paths : new_type = T_CURVED_LEFT
            elif num_right == num_paths : new_type = T_CURVED_RIGHT
            elif num_left == 0 : new_type = T_CURVED_RIGHT
            elif num_right == 0 : new_type = T_CURVED_LEFT
            else : new_type = T_COMPOUND
        return new_type
    # end function determine_if_straight_or_curved

    def format_row(self) :
        if self.index == -1 : return '-1,unused'
        sections_str = ''
        for p in self.path_list : sections_str += f'{p.initial_angle_d} : {p.section_refs} ; '
        return f'{self.index},{self.category},{self.type},"{self.filename}",{self.num_paths},{self.main_path_idx},{self.clearance_dist_m},{self.clearance_dist_ft},' \
               f'{self.is_tunnel},{self.is_road},{self.is_manual_junction},{self.is_crossover},{self.num_crossing_points},"{self.author}",{self.num_section_refs},{self.num_unique_refs},"{sections_str}"'
    # end function format_row

    @classmethod
    def format_header(cls) :
        return 'ShapeIdx,Category,Type,FileName,NumPaths,MainRoute,"Clearance [m]","Clearance [ft]",Tunnel,Road,ManualJunction,Crossover,CrossingPoints,Author,NumSectionRefs,NumUniqueRefs,"Paths (angle : section-refs ; ...)"'
    # end function format_header

# end class TrackShape

########################################################################


class TrackShapesList :
    """Represents the TrackShapes list in the tsection.dat file."""

    def __init__(self, size: int) :
        self._size = size + 1
        self.shape_list = [TrackShape()] * self._size
        """List of track shapes, indexed by the shape index. Sparse, not all indices have a track shape defined."""
        self.bad_indices: set[int] = set()
        """List of unique track shape indices that have parsing problems."""
    # end constructor

    def parse_shapes(self, shapes_text: str, authors: AuthorsList, sections: TrackSectionsList) -> [int, int, int, int] :
        """Parse the track shapes block and create the list of track shapes."""
        # eg: TrackShape ( 0
        #      FileName ( A1t10mStrt.s )
        #      NumPaths ( 1 )
        #      SectionIdx ( 1 0 0 0 0 0 )
        #      ...
        #     )

        offset = num_matches = num_warn = 0
        matches = re.finditer('^\\s*TrackShape\\s+\\(\\s*(\\d+)\\s*', shapes_text, flags=re.IGNORECASE | re.MULTILINE)
        # matches always evaluates to True; there is no easy way to check if it did not find any matches
        for match in matches:
            num_matches += 1
            shape_idx = int(match.group(1))
            offset = match.end()
            path_list = []
            filename = num_paths = main_path_ref = clearance_dist_m = is_tunnel = is_road = is_manual_junction = is_crossover = num_crossing_points = ''
            num_section_refs = 0 ; unique_section_refs = set()
            for _ in range(50):  # hard limit for safety, seen turntables with up to 40 paths
                next_text = shapes_text[offset:offset+200]  # all tokens should be shorter than 200 chars
                if next_text.lstrip()[0] == ')':
                    break  # end of TrackShape block, go to next match
                m = re.search('\\s*([^ ()\t\n\r\f\v]+)\\s+\\(', next_text[:30])
                if not m or m.lastindex < 1:
                    Warn.warn(3, f'Unable to find token after Track Shape for index {shape_idx}', ' in string\n' + next_text)
                    num_warn += 1 ; self.bad_indices.add(shape_idx)
                    break  # go to next match (TrackShape block)
                elif m.group(1).lower() == 'filename':
                    m2 = re.search('FileName\\s+\\(\\s*([^ ()\t\n\r\f\v]+)\\s*\\)', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 1:
                        Warn.warn(3, f'Unable to find filename in Track Shape with index {shape_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(shape_idx)
                        offset += skip_to_end_of_block(shapes_text, offset, 50)
                    else:
                        filename = m2.group(1)
                        offset += m2.end()
                elif m.group(1).lower() == 'numpaths':
                    m2 = re.search('NumPaths\\s+\\(\\s*([^ ()\t\n\r\f\v]+)\\s*\\)', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 1:
                        Warn.warn(3, f'Unable to find number of paths in Track Shape with index {shape_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(shape_idx)
                        offset += skip_to_end_of_block(shapes_text, offset, 50)
                    else:
                        num_paths = m2.group(1)
                        offset += m2.end()
                elif m.group(1).lower() == 'sectionidx':  # this may occur multiple times, generally num_paths times
                    # SectionIdx ( num-sections X Y Z A section-idx ... )
                    m2 = re.search('SectionIdx\\s+\\(\\s*(\\d+)\\s+[^ )]+\\s+[^ )]+\\s+[^ )]+\\s+([^ )]+)\\s+([^()\t\n\r\f\v]+)\\s*\\)', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 3:
                        Warn.warn(3, f'Unable to find section indices in Track Shape with index {shape_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(shape_idx)
                        offset += skip_to_end_of_block(shapes_text, offset, 100)
                    else:
                        num_indices = int(m2.group(1))
                        initial_angle_d = m2.group(2).strip()
                        indices = m2.group(3).strip() ; num_values = len(indices.split())
                        if num_indices != num_values:
                            Warn.warn(3, f'Number of indexes ({num_indices} vs {num_values}) do not match in Track Shape with index {shape_idx}', ' in string\n' + next_text)
                            num_warn += 1 ; self.bad_indices.add(shape_idx)
                        num_section_refs += num_values
                        for idx in indices.split() : unique_section_refs.add(idx.strip())
                        shape_path = ShapePath(initial_angle_d, indices)
                        num_warn += shape_path.set_type(shape_idx, main_path_ref, sections.section_list)
                        path_list.append(shape_path)
                        offset += m2.end()
                elif m.group(1).lower() == 'mainroute':
                    m2 = re.search('MainRoute\\s+\\(\\s*([^ ()\t\n\r\f\v]+)\\s*\\)', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 1:
                        Warn.warn(3, f'Unable to find main route number in Track Shape with index {shape_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(shape_idx)
                        offset += skip_to_end_of_block(shapes_text, offset, 50)
                    else:
                        main_path_ref = m2.group(1)
                        offset += m2.end()
                elif m.group(1).lower() == 'clearancedist':
                    m2 = re.search('ClearanceDist\\s+\\(\\s*([^ ()\t\n\r\f\v]+)\\s*\\)', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 1:
                        Warn.warn(3, f'Unable to find clearance distance in Track Shape with index {shape_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(shape_idx)
                        offset += skip_to_end_of_block(shapes_text, offset, 50)
                    else:
                        clearance_dist_m = m2.group(1)
                        offset += m2.end()
                elif m.group(1).lower() == 'tunnelshape':
                    is_tunnel = 'y'
                    offset += m.end() ; offset += skip_to_end_of_block(shapes_text, offset, 20)
                elif m.group(1).lower() == 'roadshape':
                    is_road = 'y'
                    offset += m.end() ; offset += skip_to_end_of_block(shapes_text, offset, 20)
                elif m.group(1).lower() == 'manualjunctionshape':
                    is_manual_junction = 'y'
                    offset += m.end() ; offset += skip_to_end_of_block(shapes_text, offset, 20)
                elif m.group(1).lower() == 'crossovershape':
                    is_crossover = 'y'
                    offset += m.end() ; offset += skip_to_end_of_block(shapes_text, offset, 20)
                elif m.group(1).lower() == 'xoverpts':
                    m2 = re.search('XoverPts\\s+\\(\\s*([^ ()\t\n\r\f\v]+)\\s+', next_text, flags=re.IGNORECASE)
                    if not m2 or m2.lastindex < 1:
                        Warn.warn(3, f'Unable to find number of crossing points in Track Shape with index {shape_idx}', ' in string\n' + next_text)
                        num_warn += 1 ; self.bad_indices.add(shape_idx)
                        offset += skip_to_end_of_block(shapes_text, offset, 20)
                    else:
                        num_crossings = int(m2.group(1))
                        num_crossing_points = 'x' * num_crossings
                        offset += m2.end()
                        offset += skip_to_end_of_block(shapes_text, offset, 100)  # skips over enclosed XoverPt blocks
                else:
                    Warn.warn(3, f'Unexpected token "{m.group(1)}" in Track Shape with index {shape_idx}', ' in string\n' + match.group() + next_text)
                    num_warn += 1 ; self.bad_indices.add(shape_idx)
                    offset += skip_to_end_of_block(shapes_text, offset, 100)
            # end for each token in TrackShape block

            if filename == '' :
                Warn.warn(2, f'FileName not found in Track Shape with index {shape_idx}')
                num_warn += 1 ; self.bad_indices.add(shape_idx)
                continue  # ignore this TrackShape block
            if num_paths == '':
                Warn.warn(2, f'NumPaths not found in Track Shape with index {shape_idx}')
                num_warn += 1 ; self.bad_indices.add(shape_idx)
                # but continue to use block
            elif int(num_paths) != len(path_list) :
                Warn.warn(2, f'NumPaths "{num_paths}" does not match the number of section indices "{len(path_list)}" in Track Shape with index {shape_idx}')
                num_warn += 1 ; self.bad_indices.add(shape_idx)

            author = authors.authors_by_idx[shape_idx] if shape_idx < self._size else ''
            track_shape = TrackShape(shape_idx, filename, num_paths, path_list, main_path_ref, clearance_dist_m, is_tunnel, is_road,
                                     is_manual_junction, is_crossover, num_crossing_points, author, num_section_refs, len(unique_section_refs))
            self.shape_list[shape_idx] = track_shape
        # end for each match (TrackShape block)

        if num_matches <= 0 :
            Warn.warn( 1, '*** No Track Shapes found ***')
            num_warn += 1

        return offset, num_matches, num_warn, len(self.bad_indices)
    # end function parse_shapes

    def get_counts(self) -> tuple[int, int, int, int, int, int, int] :
        """Count the track shapes by type: all, roads, track, junction, crossing, turntables."""
        num_all = num_roads = num_tracks = num_straight = num_curved = num_junctions = num_crossings = num_turntables = num_indeterminate = num_undefined = 0
        for ts in self.shape_list :
            if ts is None or ts.index < 0 : num_undefined += 1 ; continue
            num_all += 1
            if ts.category.startswith(C_ROAD) : num_roads += 1 ; continue
            num_tracks += 1
            if ts.type.startswith(T_STRAIGHT) : num_straight += 1
            elif ts.type.startswith(T_CURVED) : num_curved += 1
            elif ts.type.startswith(T_CROSSING) : num_crossings += 1
            elif ts.type.startswith(T_JUNCTION) : num_junctions += 1
            elif ts.type == T_TURNTABLE : num_turntables += 1
            else : num_indeterminate += 1
        sum = num_roads + num_straight + num_curved + num_junctions + num_crossings + num_turntables + num_indeterminate
        return num_all, num_roads, num_straight, num_curved, num_junctions, num_crossings, num_turntables
    # end of function get_counts

    def get_shape(self, index) -> TrackShape :
        """Get a track shape by index (string or integer). May return an undefined shape (index is -1)."""
        shape = TrackShape(-1) ; num_idx = -1
        if type(index) == int :
            num_idx = index
        else :
            try :
                num_idx = int(index.strip())
            except Exception : pass
        if 0 <= num_idx < len(self.shape_list) : shape = self.shape_list[num_idx]
        return shape
    # end function get_section

# end class TrackShapesList

########################################################################


class ExpandedPath :
    """Represents an expanded path withing a track shape. Has the track section references resolved and their details added.
    Values are strings, as they are intended to be exported to a spreadsheet."""

    def __init__(self, path_type=T_INDETERMINATE, gauge_m='', initial_angle_d='', length_m=0.0, radius_m_str='', angle_d_str='', cumulative_angle_d='', end_angle_d='') :
        self.type = path_type
        self.gauge_m = gauge_m
        self.initial_angle_d = adjust_for_reverse_direction(initial_angle_d)
        """The angle the path starts at."""
        self.length_m = reduce_precision(length_m)
        """The length along the track, summed from each section."""
        self.radius_m_str = radius_m_str
        """The radius from each curved section, as a space-separated string."""
        self.angle_d_str = angle_d_str
        """The angle from each curved section, as a space-separated string."""
        self.cumulative_angle_d = reduce_precision(cumulative_angle_d)
        """The accumulated angle of each section."""
        self.end_angle_d = reduce_precision(end_angle_d)
        """The angle at the end of the section. The cumulative angle added to the initial angle."""
        self.radius_m = ''
        """The radius in meters when all sections have the same radius. Otherwise 'mixed'."""
        self.radius_ft = ''
        """The radius in feet when all sections have the same radius. Otherwise 'mixed'."""
        self.angle_d = ''
        """The angle in degrees when all sections have the same angle. Otherwise 'mixed'."""

        self.length_ft = reduce_precision(float(self.length_m) * FT_PER_M)
        if self.radius_m_str != '' :
            self.radius_m = is_all_same(self.radius_m_str)
            if self.radius_m != V_MIXED : self.radius_ft = reduce_precision(float(self.radius_m) * FT_PER_M)
        if self.angle_d_str != '' : self.angle_d = is_all_same(self.angle_d_str)
    # end constructor

    def format_row(self) :
        """Format a track path row. End with a coma, as more paths may be appended to the row"""
        return f'"{self.type}",{self.initial_angle_d},{self.length_m},{self.length_ft},{self.radius_m}, {self.radius_ft},{self.end_angle_d},"{self.radius_m_str}","{self.angle_d_str}",'
    # end function format_row

    @classmethod
    def format_header(cls, prefix='') -> str :
        """Format a track path header. Add trailing comma, as more paths may be appended."""
        return f'{prefix}PathType,"InitialAngle [°]","Length [m]","Length [ft]","Radius [m]","Radius [ft]","EndAngle [°]","Radi [m]","Angles [°]",'
    # end function format_header

# end class ExpandedPath

########################################################################


class ShapeFile :
    """Represents a Shape File and its associated track shape and section data.
    Fields are in string form, intended for a CSV file."""

    def __init__(self, filename: str, shape_index: int, category=C_NOT_DEFINED, shape_type=T_NOT_DEFINED, num_paths='', main_path_idx='',
                 num_crossing_points='', num_sections=0, shape_author='', path_list: list[ExpandedPath] = None) :
        self.filename = filename
        self.shape_index = shape_index
        self.category = category
        self.shape_type = shape_type
        self.subtype = ''  # will be determined later
        self.gauge_m = path_list[0].gauge_m if path_list and len(path_list) > 0 else ''
        self.num_paths = num_paths
        self.main_path_idx = main_path_idx
        self.num_crossing_points = num_crossing_points
        self.num_sections = num_sections
        self.shape_author = shape_author
        self.path_list = path_list if path_list else []
        """The list of expanded paths (SectionIdx block), of type ExpandedPath."""

        # some shapes are incorrectly identified as junctions
        if self.shape_type == T_JUNCTION and self.has_only_straight() : self.shape_type = T_STRAIGHT

        if self.shape_type == T_STRAIGHT :
            self.subtype = f'{self.path_list[0].length_m} m / {self.path_list[0].length_ft} ft length'

        elif self.shape_type in [T_CURVED_LEFT, T_CURVED_RIGHT] :
            if self.path_list[0].radius_m not in ['', V_MIXED] :
                self.subtype = f'{self.path_list[0].radius_m} m / {self.path_list[0].radius_ft} ft radius'

        elif self.shape_type == T_JUNCTION :
            if self.is_3_way():
                self.shape_type = T_JUNCTION_3WAY
            else :
                if self.main_path_idx != '' and T_CURVED in self.path_list[int(self.main_path_idx)].type:
                    self.shape_type += '-' + T_CURVED
                self.shape_type += self.find_dominant_direction()
                (radius_m, radius_ft, curve_degree)  = self.find_smallest_radius()
                if radius_m != '' :
                    self.subtype = f'{radius_m} m / {radius_ft} ft radius | {curve_degree} degree'

        elif self.shape_type == T_JUNCTION_SLIP :
            angle = self.find_crossing_angle()
            if angle != '' : self.subtype = angle + ' angle'
            if angle != '' : self.subtype = angle + ' angle'

        elif self.shape_type == T_CROSSING :
            angle = self.find_crossing_angle()
            if angle != '' : self.subtype = angle + ' angle'
            if angle != '' : self.subtype = angle + ' angle'

        elif self.shape_type == T_TURNTABLE :
            if self.num_paths != '' : self.subtype = f'{self.num_paths} tracks'

    # end constructor

    def has_only_straight(self) -> bool :
        """Check if all paths are straight."""
        for path in self.path_list :
            if path.type != T_STRAIGHT : return False
        return True

    def is_3_way(self) -> bool :
        if int(self.num_paths) != 3 : return False
        dirs = set()
        for path in self.path_list : dirs.add(path.type)
        if len(dirs) != 3 : return False
        return True

    def find_dominant_direction(self) -> str :
        """Find the dominant direction of a shape. Looks at the type of the paths, and at the end angles.
        Returns a direction suffix."""
        direction = ''
        num_right = num_left = 0
        for idx in range(0, len(self.path_list)) :
            if self.main_path_idx != '' and idx == int(self.main_path_idx) : continue  # skip main path
            path = self.path_list[idx]
            if T_LEFT in path.type : num_left += 1
            elif T_RIGHT in path.type : num_right += 1
        if num_right > num_left : direction = '-' + T_RIGHT
        elif num_left > num_right : direction = '-' + T_LEFT
        return direction

    def find_crossing_angle(self) -> str :
        """Find the angle for a crossing. Returns the initial angle most used in the paths and not 0, rounded to an integer."""
        angle = '' ; angle_dict = {}
        for path in self.path_list :
            angle_int = int(float(path.initial_angle_d))
            if angle_int == 0 : continue  # ignore straight path
            if angle_int in angle_dict : angle_dict[str(angle_int)] += 1
            else : angle_dict[str(angle_int)] = 1
        if len(angle_dict) > 0 :
            dominant_angle = max(angle_dict, key=angle_dict.get)
            angle = str(abs(int(dominant_angle)))
        return angle

    def find_smallest_radius(self) -> [str, str, str]:
        """Find the smallest radius and return a tuple with the radius in meters, radius in feet and curve degree."""
        radius_m_str = radius_ft_str = curve_degree_str = ''
        radius_m = 999999  # unrealistic large value
        for path in self.path_list :
            for r in path.radius_m_str.split() :
                radius = int(float(r))
                if radius < radius_m : radius_m = radius
        if 0 < radius_m < 999999 :
            radius_m_str = str(radius_m)
            radius_ft_str = str(int( radius_m * FT_PER_M))
            if radius_m > 15 : curve_degree_str = str(int(114.592 * math.asin(15.24/radius_m)))
        return radius_m_str, radius_ft_str, curve_degree_str

    def format_row(self) :
        text = f'"{self.filename}","{self.shape_index}",{self.category},{self.shape_type},"{self.subtype}",{self.gauge_m},{self.num_paths},{self.main_path_idx},{self.num_crossing_points},{self.num_sections},"{self.shape_author}",'
        if self.main_path_idx != '' : text += self.path_list[int(self.main_path_idx)].format_row()
        for idx in range(0, min(len(self.path_list), 10)) :
            if self.main_path_idx == '' or idx != int(self.main_path_idx) :
                text += self.path_list[idx].format_row()
        if len(self.path_list) >= 10 : text += '...'
        return text

    @classmethod
    def format_header(cls) :
        return 'FileName,ShapeIdx,Category,Type,SubType,"Gauge [m]",NumPaths,MainPath,CrossingPoints,NumSections,Author,' + ExpandedPath.format_header('Main') \
            + ExpandedPath.format_header() + ExpandedPath.format_header() + ExpandedPath.format_header() + ExpandedPath.format_header() + '...'

# end class ShapeFile

########################################################################


class TSectionDatFile :
    """
    Represents the tsection.dat file. Besides the TrackSections and TrackShapes lists, also includes TrackSection authors and TrackShape authors.
    """

    def __init__(self, file_path: pathlib.Path):
        self.file_path = file_path
        """The path of the tsection.dat file."""
        self.section_authors = AuthorsList(MAX_INDEX)
        """List of section authors."""
        self.track_sections = TrackSectionsList(MAX_INDEX)
        """list of track sections, indexed by section index."""
        self.shape_authors = AuthorsList(MAX_INDEX)
        """List of shape authors."""
        self.track_shapes = TrackShapesList(MAX_INDEX)
        """List of track shapes, indexed by shape index."""
        self.shape_file_dict: dict[str, ShapeFile] = {}
        """List of shape files, indexed by the filename."""
        self._file_text = ''
        """The full text of the tsection.dat file."""

        # read the file, which is either utf-16 or utf8
        file_bytes = self.file_path.read_bytes()
        enc = 'utf-8' if 0 < file_bytes[0] < 128 else "utf-16"
        self._file_text = file_bytes.decode(encoding=enc, errors='replace')
    # end constructor

    def parse_file(self) -> int :
        """Parse the tsection.dat file. Build the TrackSectionsList and TrackShapesList.
        Return the number of warnings."""
        tot_warn = 0

        # skip some of the preamble
        full_text = self._file_text
        offset = 2000  # end of preamble in earliest tsection.dat

        Warn.set_context(Warn.CTX_SECTION)

        # parse the section authors, eg "Sections     0-  332  original MS/KUJU sections"
        section_authors_text = full_text[offset:offset+16000]  # well past the author section in version 60
        (num_chars, num_parsed, num_warn) = self.section_authors.parse_authors('Sections', section_authors_text)
        offset += num_chars ; tot_warn += num_warn
        print(f'Info: {num_parsed} section author definitions found, {num_warn} warnings.', file=sys.stderr)
        (num_indices, num_authors) = self.section_authors.get_counts()
        print(f'Info: {num_indices} section indices have authors; {num_authors} unique section authors.', file=sys.stderr)

        # parse the track sections
        (num_chars, num_parsed, num_warn, num_bad) = self.track_sections.parse_sections(full_text[offset:], self.section_authors)
        offset += num_chars ; tot_warn += num_warn
        print(f'Info: {num_parsed} Track Section definitions found, {num_warn} warnings, {num_bad} bad blocks.', file=sys.stderr)
        (num_track_sections, num_straight, num_curved_left, num_curved_right) = self.track_sections.get_counts()
        print(f'Info: {"Total": >12} {T_STRAIGHT: >12} {T_CURVED_LEFT: >12} {T_CURVED_RIGHT: >12}', file=sys.stderr)
        print(f'Info: {num_track_sections: >12} {num_straight: >12} {num_curved_left: >12} {num_curved_right: >12}', file=sys.stderr)

        Warn.set_context(Warn.CTX_SHAPE)

        # parse the shape authors, eg "Shapes     0-  332  original MS/KUJU sections"
        shape_authors_text = full_text[offset:offset+16000]  # well past the author section in version 60
        (num_chars, num_parsed, num_warn) = self.shape_authors.parse_authors('Shapes', shape_authors_text)
        offset += num_chars ; tot_warn += num_warn
        print(f'Info: {num_parsed} shape author definitions found, {num_warn} warnings.', file=sys.stderr)
        (num_indices, num_authors) = self.shape_authors.get_counts()
        print(f'Info: {num_indices} shape indices have authors; {num_authors} unique shape authors.', file=sys.stderr)

        # parse the track shapes
        (num_chars, num_parsed, num_warn, num_bad) = self.track_shapes.parse_shapes(full_text[offset:], self.shape_authors, self.track_sections)
        offset += num_chars ; tot_warn += num_warn
        print(f'Info: {num_parsed} Track Shape definitions found, {num_warn} warnings, {num_bad} bad blocks.', file=sys.stderr)
        (num_track_shapes, num_roads, num_straight, num_curved, num_junctions, num_crossings, num_turntables) = self.track_shapes.get_counts()
        print(f'Info: {"Total": >12} {C_ROAD: >12} {T_STRAIGHT: >12} {T_CURVED: >12} {T_JUNCTION: >12} {T_CROSSING: >12} {T_TURNTABLE: >12}', file=sys.stderr)
        print(f'Info: {num_track_shapes: >12} {num_roads: >12} {num_straight: >12} {num_curved: >12} {num_junctions: >12} {num_crossings: >12} {num_turntables: >12}', file=sys.stderr)

        return tot_warn
    # end function parse_file

    def build_shape_file_list(self) -> tuple[int, int] :
        """Build the shape file list, by combining track shapes and track sections.
        The list (dictionary) is indexed by file name. Returns the number of files and number of warnings."""
        num_files = num_warn = 0

        for shape in self.track_shapes.shape_list :
            if shape.index <= 0 : continue  # undefined shape index
            (new_warn, path_list) = self.build_path_data(shape)
            num_warn += new_warn

            shape_file = ShapeFile(shape.filename, shape.index, shape.category, shape.type, shape.num_paths, shape.main_path_idx, shape.num_crossing_points, shape.num_section_refs, shape.author, path_list)
            if shape.filename in self.shape_file_dict :
                found = self.shape_file_dict[shape.filename]
                Warn.warn(2, f'filename {shape.filename} with index {shape.index} already in shape file list with index {found.shape_index}.')
                num_warn += 1
                # add with a suffix
                new_name = shape.filename + ' 2'
                if new_name in self.shape_file_dict : new_name = shape.filename + ' 3'
                self.shape_file_dict[new_name] = shape_file
            else :
                self.shape_file_dict[shape.filename] = shape_file
            num_files += 1
        # end for each shape

        return num_files, num_warn
    # end build_shape_file_list

    def build_path_data(self, shape: TrackShape) -> tuple[int, list[ExpandedPath]] :
        """For each path in the Track Shape, collect the Track Section data.
        Returns a list of PathData."""
        path_list = [] ; gauge_m = '' ; num_warn = 0
        for path in shape.path_list :  # for each path
            path_type = T_INDETERMINATE ; length_m = 0.0 ; cumulative_angle_d = 0.0 ; has_curved = False ; radius_m_str = '' ; angle_d_str = ''
            idx_list = path.section_refs.split()
            for idx in idx_list :  # for each section reference in the path
                section = self.track_sections.get_section(idx)
                if section.index < 0 :
                    Warn.warn(2, f'TrackSection with index "{idx}" for TrackShape with index {shape.index} and filename {shape.filename} not found.')
                    num_warn += 1
                else :
                    if gauge_m == '' and section.gauge_m != '' and float(section.gauge_m) > 0 : gauge_m = section.gauge_m
                    length_m += float(section.length_m)
                    if section.is_curve() :
                        has_curved = True
                        if radius_m_str == '' : radius_m_str = reduce_precision(section.radius_m)
                        else : radius_m_str += ' ' + reduce_precision(section.radius_m)
                        if angle_d_str == '' : angle_d_str = reduce_precision(section.angle_d)
                        else : angle_d_str += ' ' + reduce_precision(section.angle_d)
                        cumulative_angle_d += float(section.angle_d)
            # end for each section ref

            if not has_curved :  path_type = T_STRAIGHT
            elif cumulative_angle_d < 0.0 : path_type = T_CURVED_LEFT
            elif cumulative_angle_d > 0.0 : path_type = T_CURVED_RIGHT
            else : path_type = T_COMPOUND
            end_angle_d = reduce_precision(float(path.initial_angle_d) + cumulative_angle_d) if path.initial_angle_d != '' else ''

            track_path = ExpandedPath(path_type, gauge_m, path.initial_angle_d, length_m, radius_m_str, angle_d_str, reduce_precision(cumulative_angle_d), end_angle_d)
            path_list.append(track_path)
        # end for each path

        return num_warn, path_list
    # end function build_path_data

# end class TSectionDatFile

########################################################################


def str_float_to_int_str(val: str) -> str :
    """Truncate a string representation of a float to an integer."""
    return str(int(float(val)))


def reduce_precision(val) -> str :
    """Reduce the precision of a float to 3 digits and return as a string."""
    if type(val) is str and val == '' : return ''
    if type(val) is not float : val = float(val)
    if val > 99.9 : result = str(int(val))
    elif val > 9.99 : result = '{:.1f}'.format(val)
    elif val > 0.999 : result = '{:.2f}'.format(val)
    else : result = '{:.3f}'.format(val)
    return result


def is_all_same(numbers_str: str) -> str :
    """Check if the space-separated numbers in a string are the same, and if so return that number.
    Otherwise, return mixed."""
    found = ''
    for num in numbers_str.split() :
        if found and num != found : return V_MIXED
        found = num
    return found


def adjust_for_reverse_direction(angle_d: str) -> str :
    """If the track is defined in the reverse direction (angle over +/- 90 degree), return the forward angle."""
    if angle_d == '' : return angle_d
    v_float = float(angle_d)
    if v_float > 90.0 : v_float = 180 - v_float
    elif v_float < -90.0 : v_float = 180 + v_float
    return reduce_precision(v_float)


def skip_to_end_of_block(block_text: str, start_pos: int, limit: int) -> int:
    """Skip to the end of the block. Handles nested sub-blocks.
    start_pos is where to start searching for the end of the block.
    limit is the maximum number of characters to search across."""
    char_cnt = 1 ; sub_block_cnt = 0
    for i in range(start_pos, start_pos+limit) :
        if block_text[i] == ')' and sub_block_cnt == 0 : break
        elif block_text[i] == ')' : sub_block_cnt -= 1
        elif block_text[i] == '(' : sub_block_cnt += 1
        char_cnt += 1
    return char_cnt + 1
# end function skip_to_end_of_block


if __name__ == "__main__" :
    import argparse

    parser = argparse.ArgumentParser(description='''Parse the specified tsection.dat file.''')
    parser.add_argument('tsection_file_path', type=pathlib.Path, help='The path to the tsection.dat file.')
    parser.add_argument('-da', '--dump_all', action='store_true', help='Dump everything.')
    parser.add_argument('-d1a', '--dump_section_authors', action='store_true', help='Dump the list of section authors.')
    parser.add_argument('-d1', '--dump_sections', action='store_true', help='Dump the list of track section.')
    parser.add_argument('-d2a', '--dump_shape_authors', action='store_true', help='Dump the list of shape authors.')
    parser.add_argument('-d2', '--dump_shapes', action='store_true', help='Dump the list of track shapes.')
    parser.add_argument('-d3', '--dump_files', action='store_true', help='Dump the list of track shapes files (track shapes ordered by file and augmented with track section data).')
    parser.add_argument('-wa', '--warn_all', action='store_true', help='Output all types of warnings.')
    parser.add_argument('-w1', '--warn_sections', action='store_true', help='Output warnings on sections.')
    parser.add_argument('-w2', '--warn_shapes', action='store_true', help='Output warnings on shapes.')
    parser.add_argument('-w3', '--warn_files', action='store_true', help='Output warnings on files.')
    parser.add_argument('-wl', '--warn_level',type=int, default=0, help='Suppress warnings above this level.')
    parser.add_argument('-wd', '--warn_detail', action='store_true', help='Include additional details in warnings.')
    parser.add_argument('-w', '--warn', action='store_true', help='Enable all warning categories and levels, but not the additional details.')

    args = parser.parse_args()
    tsection_file_path = args.tsection_file_path
    dump_all = args.dump_all
    dump_section_authors = args.dump_section_authors ; dump_sections = args.dump_sections; dump_files = args.dump_files
    dump_shape_authors = args.dump_shape_authors ; dump_shapes = args.dump_shapes
    warn_scope = [] ; warn_level = 0 ; warn_detail = False
    if args.warn : warn_scope = [Warn.CTX_ALL] ; warn_level = 9 ; warn_detail = False
    if args.warn_all : warn_scope = [Warn.CTX_ALL]
    if args.warn_sections : warn_scope.append(Warn.CTX_SECTION)
    if args.warn_shapes : warn_scope.append(Warn.CTX_SHAPE)
    if args.warn_files : warn_scope.append(Warn.CTX_FILE)
    if args.warn_level : warn_level = args.warn_level
    if args.warn_detail : warn_detail = True

    Warn.set_scope_and_level(warn_scope, warn_level, warn_detail)

    if not tsection_file_path.is_file() :
        print( f'Error: Track Sections file "{tsection_file_path}" does not exist.', file=sys.stderr)
        sys.exit(1)

    Warn.set_context(Warn.CTX_TSECTION)

    tsection_dat = TSectionDatFile(tsection_file_path)
    tsection_dat.parse_file()

    Warn.set_context(Warn.CTX_FILE)

    (num_files, num_warn) = tsection_dat.build_shape_file_list()
    print(f'Info: {num_files} Shape File definitions found, {num_warn} warnings.', file=sys.stderr)

    print('\n\nIMPORTANT: *** When importing into Excel, ensure that the encoding is set to UTF-8. ***\n', file=sys.stderr)
    # dump section authors
    if dump_all or dump_section_authors :
        print('\nSection Authors (by number of sections descending)')
        section_authors = tsection_dat.section_authors.get_counts_per_author()
        num_idx = sorted(((v, k) for k, v in section_authors.items()), reverse=True)
        for (cnt , name) in num_idx :
            print(f'{cnt: >5d}\t{name}')
        sys.stdout.flush()

    # dump track sections
    if dump_all or dump_sections :
        print(TrackSection.format_header())
        for ts in tsection_dat.track_sections.section_list :
            if ts is not None and ts.index >= 0 : print(ts.format_row())
        sys.stdout.flush()

    # dump shape authors
    if dump_all or dump_shape_authors :
        print('\nShape Authors (by number of shapes descending)')
        shape_authors = tsection_dat.shape_authors.get_counts_per_author()
        num_idx = sorted(((v, k) for k, v in shape_authors.items()), reverse=True)
        for (cnt , name) in num_idx :
            print(f'{cnt: >5d}\t{name}')
        sys.stdout.flush()

    # dump track shapes
    if dump_all or dump_shapes :
        print(TrackShape.format_header())
        for ts in tsection_dat.track_shapes.shape_list :
            if ts is not None and ts.index >= 0 : print(ts.format_row())
        sys.stdout.flush()

    # dump shape files
    if dump_all or dump_files :
        print(ShapeFile.format_header())
        for filename in tsection_dat.shape_file_dict :
            print(tsection_dat.shape_file_dict[filename].format_row())
        sys.stdout.flush()

    exit(0)
# end of file orts_tsection_dat.py
