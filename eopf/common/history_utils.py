from typing import Dict, Any, Optional, List
from datetime import datetime, timezone

from eopf import EOProduct, EOContainer, __version__
from eopf.config import EOConfiguration
from eopf.common.constants import (
    PROCESSING_HISTORY_UNKNOWN_MARKER, 
    PROCESSING_HISTORY_ATTR, 
    PROCESSING_HISTORY_PROCESSOR_FIELD, 
    PROCESSING_HISTORY_VERSION_FIELD, 
    PROCESSING_HISTORY_FACILITY_FIELD, 
    PROCESSING_HISTORY_TIME_FIELD, 
    PROCESSING_HISTORY_ADFS_FIELD, 
    PROCESSING_HISTORY_INPUTS_FIELD, 
    PROCESSING_HISTORY_OUTPUTS_FIELD,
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

def init_processing_history_entry() -> Dict[str, Any]:
    history_entry: Dict[str, Any] = dict()

    history_entry[PROCESSING_HISTORY_PROCESSOR_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER
    history_entry[PROCESSING_HISTORY_VERSION_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER
    history_entry[PROCESSING_HISTORY_FACILITY_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER
    history_entry[PROCESSING_HISTORY_TIME_FIELD] = PROCESSING_HISTORY_UNKNOWN_MARKER
    history_entry[PROCESSING_HISTORY_ADFS_FIELD] = list()
    history_entry[PROCESSING_HISTORY_INPUTS_FIELD] = list()
    history_entry[PROCESSING_HISTORY_OUTPUTS_FIELD] = list()

    return history_entry


def _add_new_entry_to_eop_history(eop: EOProduct, entry: Dict[str, Any]) -> None:
    if not PROCESSING_HISTORY_ATTR in eop.attrs.keys():
        eop.attrs[PROCESSING_HISTORY_ATTR] = dict()
    nb_levels = len(eop.attrs[PROCESSING_HISTORY_ATTR].keys())
    if nb_levels == 0:
        eop.attrs[PROCESSING_HISTORY_ATTR][PROCESSING_HISTORY_UNKNOWN_MARKER] = list()

    # determine the highest (most recent/latest) level
    # it should always be the last key added to the dictionary
    levels = [k for k in eop.attrs[PROCESSING_HISTORY_ATTR].keys()]
    highest_level = levels[-1]
    eop.attrs[PROCESSING_HISTORY_ATTR][highest_level].append(entry)


def add_new_entry_to_history(root_eoobj: EOProduct|EOContainer, entry: Dict[str, Any]) -> None:
    if isinstance(root_eoobj, EOProduct):
        _add_new_entry_to_eop_history(root_eoobj, entry)
    elif isinstance(root_eoobj, EOContainer):
        for child_eoobj in root_eoobj:
            add_new_entry_to_history(root_eoobj[child_eoobj], entry)
    else:
        pass


def get_last_entry_from_history(eop: EOProduct) -> Optional[Dict[str, Any]]:
    if not PROCESSING_HISTORY_ATTR in eop.attrs.keys():
        return None
    levels = [k for k in eop.attrs[PROCESSING_HISTORY_ATTR].keys()]
    highest_level = levels[-1]
    return eop.attrs[PROCESSING_HISTORY_ATTR][highest_level][-1]


def add_eopf_cpm_entry_to_history(
        root_eoobj: EOProduct|EOContainer,
        inputs: List[str],
        outputs: List[str],
) -> None:
    cpm_history_entry = init_processing_history_entry()
    cpm_history_entry[PROCESSING_HISTORY_INPUTS_FIELD] = outputs
    cpm_history_entry[PROCESSING_HISTORY_VERSION_FIELD] = __version__
    cpm_history_entry[PROCESSING_HISTORY_FACILITY_FIELD] =  EOConfiguration().get("general__facility")
    cpm_history_entry[PROCESSING_HISTORY_PROCESSOR_FIELD] = EOConfiguration().get("general__title")
    utc_now = datetime.now().replace(tzinfo=timezone.utc)
    cpm_history_entry[PROCESSING_HISTORY_TIME_FIELD] =  utc_now.strftime("%Y-%m-%dT%H:%M:%S.%f")
    cpm_history_entry[PROCESSING_HISTORY_INPUTS_FIELD] = inputs
    cpm_history_entry[PROCESSING_HISTORY_OUTPUTS_FIELD] = outputs
    add_new_entry_to_history(root_eoobj, cpm_history_entry)

