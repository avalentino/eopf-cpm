from datetime import datetime, timezone
from re import match
from typing import Any, Dict, List, Optional, Tuple

from eopf import EOContainer, EOProduct, __version__
from eopf.common.constants import (
    PROCESSING_HISTORY_ADFS_FIELD,
    PROCESSING_HISTORY_ATTR,
    PROCESSING_HISTORY_EOPF_CPM_VERSION_FIELD,
    PROCESSING_HISTORY_FACILITY_FIELD,
    PROCESSING_HISTORY_INPUTS_FIELD,
    PROCESSING_HISTORY_MANDATORY_FIELDS,
    PROCESSING_HISTORY_OUTPUT_LEVEL_PATTERN,
    PROCESSING_HISTORY_OUTPUTS_FIELD,
    PROCESSING_HISTORY_PROCESSOR_FIELD,
    PROCESSING_HISTORY_TIME_FIELD,
    PROCESSING_HISTORY_TIME_FORMAT,
    PROCESSING_HISTORY_UNKNOWN_MARKER,
    PROCESSING_HISTORY_UNKNOWN_TIME_MARKER,
    PROCESSING_HISTORY_VERSION_FIELD,
)
from eopf.config import EOConfiguration
from eopf.exceptions.errors import (
    ProcessingHistoryError,
    ProcessingHistoryInvalidEntry,
    ProcessingHistoryInvalidLevel,
    ProcessingHistoryMissingLevels,
    ProcessingHistoryUnsortable,
)

EOConfiguration().register_requested_parameter(
    "general__facility",
    True,
    False,
    description="Organisation/Facility performing the conversion of legacy products",
)
EOConfiguration().register_requested_parameter(
    "general__title",
    True,
    False,
    description="Name of the Application",
)


def init_history_entry(
    add_adfs_field: bool = False,
    add_cpm_version_field: bool = False,
) -> Dict[str, Any]:
    """
    Initialise a processing history entry with the mandatory fields; see PROCESSING_HISTORY_MANDATORY_FIELDS
    At user request the PROCESSING_HISTORY_OPTIONAL_FIELDS can also be initialised

    Parameters
    ----------
    add_adfs_field: bool
        initialises the optional ADFS field
    add_adfs_field: bool
        initialises the optional CPM version field

    Returns
    -------
    Dict[str, Any]
    """

    entry: Dict[str, Any] = dict()

    entry[PROCESSING_HISTORY_PROCESSOR_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER
    entry[PROCESSING_HISTORY_VERSION_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER
    entry[PROCESSING_HISTORY_FACILITY_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER
    entry[PROCESSING_HISTORY_TIME_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER
    entry[PROCESSING_HISTORY_INPUTS_FIELD] = list()
    entry[PROCESSING_HISTORY_OUTPUTS_FIELD] = list()

    if add_adfs_field is True:
        entry[PROCESSING_HISTORY_ADFS_FIELD] = list()

    if add_cpm_version_field is True:
        entry[PROCESSING_HISTORY_EOPF_CPM_VERSION_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER

    return entry


def _extend_eop_history(
    eop: EOProduct,
    new_entry: Dict[str, Any],
    new_level: Optional[str],
) -> None:
    """
    Add processing history entry to EOProduct history in the highest processing level
    and after the latest entry

    Parameters
    ----------
    eop: EOProduct
        file system path to an existing product
    new_entry: Dict[str, Any]
        new processing history entry
    new_level: Optional[str]
        new processing history level

    Returns
    -------
    None
    """

    if PROCESSING_HISTORY_ATTR not in eop.attrs.keys():
        eop.attrs[PROCESSING_HISTORY_ATTR] = dict()

    existing_levels = [level for level in eop.attrs[PROCESSING_HISTORY_ATTR].keys()]
    if new_level in existing_levels:
        raise ProcessingHistoryError(f"Level {new_level} already exists in EOProduct Processing History {eop.name}")

    if new_level is None:
        if len(existing_levels) == 0:
            raise ProcessingHistoryMissingLevels(f"No level present and no new level defined for EOProduct {eop.name}")
        else:
            level_to_extend = existing_levels[-1]
    else:
        level_to_extend = new_level

    if len(existing_levels) == 0:
        # in case this is the first entry in the processing history
        last_entry_time = datetime.strptime(PROCESSING_HISTORY_UNKNOWN_TIME_MARKER, PROCESSING_HISTORY_TIME_FORMAT)
    else:
        existing_last_level = existing_levels[-1]
        last_entry = eop.attrs[PROCESSING_HISTORY_ATTR][existing_last_level][-1]
        last_entry_time = datetime.strptime(last_entry[PROCESSING_HISTORY_TIME_FIELD], PROCESSING_HISTORY_TIME_FORMAT)

    new_entry_time = datetime.strptime(new_entry[PROCESSING_HISTORY_TIME_FIELD], PROCESSING_HISTORY_TIME_FORMAT)

    if new_entry_time > last_entry_time:
        eop.attrs[PROCESSING_HISTORY_ATTR][level_to_extend].extend(new_entry)
    else:
        raise ProcessingHistoryError(
            f"New entry {new_entry_time} earlier than last entry {last_entry_time} in EOProduct {eop.name}",
        )


def check_history_entry(entry: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Perform validity checks on processing history entry and returns invalidity reason

    Parameters
    ----------
    entry: EOProduct
        Dict[str, Any]


    Returns
    -------
    Tuple[bool, str]
    """
    # check the type of values to be str or list
    for field, value in entry.items():
        if not isinstance(value, (str, list)):
            message = f"Field: {field}; the value must be either a list or a str"
            return False, message

    # check the existence of mandatory fields and their values
    for mandatory_field in PROCESSING_HISTORY_MANDATORY_FIELDS:
        if mandatory_field not in entry.keys():
            message = f"Missing mandatory field: {mandatory_field}"
            return False, message

    try:
        datetime.strptime(entry[PROCESSING_HISTORY_TIME_FIELD], PROCESSING_HISTORY_TIME_FORMAT)
    except Exception as err:
        message = f"{PROCESSING_HISTORY_TIME_FIELD} can not be converted to datetime due to: {err}"
        return False, message

    message = "Valid processing history entry"
    return True, message


def extend_history(
    root_eoobj: EOProduct | EOContainer,
    new_entry: Dict[str, Any],
    new_level: Optional[str] = None,
) -> None:
    """
    Add processing history entry to EOProduct history (recursively) in the highest processing level
    and after the latest entry

    Note
    This will add the new entry to all EOProducts under the EOContainer

    Parameters
    ----------
    root_eoobj: EOProduct | EOContainer
        root EOObject
    new_entry: Dict[str, Any]
        new processing history entry
    new_level: Optional[str]
        new level to be added

    Raises
    ------
    ProcessingHistoryInvalidEntry
    ProcessingHistoryInvalidLevel

    Returns
    -------
    None
    """
    # check new entry validity
    entry_is_valid, message = check_history_entry(new_entry)
    if entry_is_valid is False:
        raise ProcessingHistoryInvalidEntry(f"Invalid new entry due to: {message}")

    # check new level format
    if new_level is not None:
        m = match(new_level, PROCESSING_HISTORY_OUTPUT_LEVEL_PATTERN)
        if m is None:
            raise ProcessingHistoryInvalidLevel(
                f"New level: {new_level} does not match the format: {PROCESSING_HISTORY_OUTPUT_LEVEL_PATTERN}",
            )

    if isinstance(root_eoobj, EOProduct):
        _extend_eop_history(root_eoobj, new_entry, new_level)
    elif isinstance(root_eoobj, EOContainer):
        for child_eoobj in root_eoobj:
            extend_history(root_eoobj[child_eoobj], new_entry, new_level)
    else:
        # do not explore lower that EOProducts
        pass


def get_last_entry_from_history(eop: EOProduct) -> Optional[Dict[str, Any]]:
    """
    Retrieve the latest processing history from the highest level

    Parameters
    ----------
    eop: EOProduct

    Returns
    -------
    Optional[Dict[str, Any]]
    """

    if PROCESSING_HISTORY_ATTR not in eop.attrs.keys():
        return None
    levels = [k for k in eop.attrs[PROCESSING_HISTORY_ATTR].keys()]
    highest_level = levels[-1]
    return eop.attrs[PROCESSING_HISTORY_ATTR][highest_level][-1]


def add_eopf_cpm_entry_to_history(
    root_eoobj: EOProduct | EOContainer,
    inputs: List[str],
    outputs: List[str],
) -> None:
    """
    Add EOPF-CPM processing history entry to EOProduct history (recursively)
    in the highest processing level and after the latest entry

    Note
    This will add the new entry to all EOProducts under the EOContainer

    Parameters
    ----------
    root_eoobj: EOProduct | EOContainer
        root EOObject
    inputs: List[str]
        inputs used by EOPF-CPM
    outputs: List[str]
        outputs generated by EOPF-CPM

    Returns
    -------
    None
    """

    cpm_history_entry = init_history_entry()
    cpm_history_entry[PROCESSING_HISTORY_INPUTS_FIELD] = outputs
    cpm_history_entry[PROCESSING_HISTORY_VERSION_FIELD] = __version__
    cpm_history_entry[PROCESSING_HISTORY_FACILITY_FIELD] = EOConfiguration().get("general__facility")
    cpm_history_entry[PROCESSING_HISTORY_PROCESSOR_FIELD] = EOConfiguration().get("general__title")
    utc_now = datetime.now().replace(tzinfo=timezone.utc)
    cpm_history_entry[PROCESSING_HISTORY_TIME_FIELD] = utc_now.strftime(PROCESSING_HISTORY_TIME_FORMAT)
    cpm_history_entry[PROCESSING_HISTORY_INPUTS_FIELD] = inputs
    cpm_history_entry[PROCESSING_HISTORY_OUTPUTS_FIELD] = outputs
    extend_history(root_eoobj, cpm_history_entry)


def sort_processing_history(processing_history: Dict[str, List[Dict[str, str]]]) -> Dict[str, List[Dict[str, str]]]:
    """
    Sort a processing history based on the time of each entry
    Sort is carried in 2 steps: first we sort the processing history entries in each level
    second, we sort the levels


    Note
    This will add the new entry to all EOProducts under the EOContainer

    Parameters
    ----------
    processing_history: Dict[str, List[Dict[str, str]]]

    Note
    ----
    All the operations below are carried to obtain a sorted dictionary for processing history.
    We achieve this by relying on the preserving order of keys add in a Python dictionary, since version 3.7

    Raises
    ------
    ProcessingHistoryError

    Returns
    -------
    Dict[str, List[Dict[str, str]]]
    """

    # sort the entries in each level
    for level in sorted(processing_history.keys()):
        sorted_entries: list[Dict[str, str]] = sorted(
            processing_history[level],
            key=lambda entry: entry[PROCESSING_HISTORY_TIME_FIELD],
        )
        processing_history[level] = sorted_entries

    # sort the levels
    # buble sort algorithm should be optimum since I expect the levels to be sorted
    # as there should be not that many levels and the should require few swappings
    sorted_processing_history: Dict[str, List[Dict[str, str]]] = dict()
    levels_sorted = False
    levels = [level for level in processing_history.keys()]
    nb_levels = len(levels)
    max_cycles = 100
    cycle_index = 0
    while levels_sorted is False and cycle_index < max_cycles:
        cur_level_index = 1
        levels_sorted = True
        while cur_level_index < nb_levels:
            prev_level_index = cur_level_index - 1
            cur_level = levels[cur_level_index]
            prev_level = levels[prev_level_index]
            cur_level_start_time = datetime.strptime(
                processing_history[cur_level][0][PROCESSING_HISTORY_TIME_FIELD],
                PROCESSING_HISTORY_TIME_FORMAT,
            )
            prev_level_end_time = datetime.strptime(
                processing_history[prev_level][-1][PROCESSING_HISTORY_TIME_FIELD],
                PROCESSING_HISTORY_TIME_FORMAT,
            )
            # a time frame for a level should not overlap other level time frames
            if cur_level_start_time < prev_level_end_time:
                # swap level index
                levels_sorted = False
                levels[prev_level_index] = cur_level
                levels[cur_level_index] = prev_level

            cur_level_index += 1

        cycle_index += 1

    if cycle_index == max_cycles:
        raise ProcessingHistoryUnsortable(
            "Can not sort the provied processing history, probably there is a time frame overlap between levels",
        )

    for level in levels:
        sorted_processing_history[level] = processing_history[level]

    return sorted_processing_history
