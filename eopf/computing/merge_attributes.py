import numpy as np
from dateutil.parser import parse
from datetime import timezone, datetime
from typing import Any

from eopf import EOLogging
logger = EOLogging().get_logger("eopf.computing.merge")

FLAG_OPAQUE = 1
FLAG_CIRRUS = 2
FLAG_SNOW_ICE = 4


SPECIFIC_ATTRS = [
    "proj:bbox",
    "proj:transform",
    "bbox",
    "coordinates",
    "eopf:image_size",
    "history",
    "proj:wkt2"
]


def general_treatment(key: str, values_key: list) -> Any:
    """
    Get merged output from a list a values
    - if all values arer the same, return this
    - if values are numbers: mean of the values
    - if values are dates: mean of the date
    - if other: no merge

    @param key: name of the parameters
    @param values_key: list of all key values from inputs zarr to merge
    @return merged value | None
    """
    output_value = None

    # if only one value
    if len(values_key) == 1:
        output_value = values_key[0]

    # if list of list, check if they are the same
    elif isinstance(values_key[0], list):
        i = 0
        while i < len(values_key) and values_key[0] == values_key[1]:
            i=i+1
        if i == len(values_key) :
            output_value = values_key[0]
        else :
            logger.debug(f"   {key} can't be merged (list case)")

    else:

        # if all values are the same
        if len(list(set(values_key))) == 1 :
            output_value = values_key[0]

        # if all values are numbers
        elif isinstance(values_key[0], (int, float, complex)):
            output_value = type(values_key[0])(np.mean(np.array(values_key)))

        # if values are string, try date cast
        elif isinstance(values_key[0], str):
            try:
                values_key = [parse(value).timestamp() for value in values_key]
                output_value = datetime.utcfromtimestamp(np.mean(np.array(values_key))).isoformat()
                output_value = output_value + "Z"
            except ValueError:
                logger.debug(f"   {key} can't be merged (str case)")
        else:
            logger.debug(f"   {key} with no merging solution")
    return output_value


def specific_treatment_values(key, values_key) :
    """
    Get merged output from a list a values with a specific treatment
    - if key == bbox: recompute bbox from min/max of each bbox
    - if key == coordinates: union of all polygon
    - if other: no merge

    @param key: name of the parameters
    @param values_key: list of all key values from inputs zarr to merge
    @return merged value | None
    """
    output_value = None
    if "bbox" in key :
        values_key = np.array(values_key)
        x = values_key[:, [0, 2]].flatten()
        y = values_key[:, [1, 3]].flatten()

        # compute upper left and bottom right of all bbox
        output_value = ([min(x), min(y), max(x), max(y)])

    elif key == "coordinates" :
        if isinstance(values_key[0][0][0], list):
            output_value = [values for values in values_key]
        else :
            output_value = general_treatment(key, values_key)
    elif key == "proj:transform":
        output_value = values_key[0]
        output_value[2] = min([values[2] for values in values_key])
        output_value[5] = max([values[5] for values in values_key])
    else :
        logger.debug(f"   {key} computation is not taken into account")

    return output_value


def fun_combine_attrs(tiles_attrs, context):
    """
    Customized fonction to merge attributes

    @param tiles_attrs:
    @param context:
    @return merged dict
    """
    output = {}

    # if there is only one value to merge
    if len(tiles_attrs) == 1 :
        return tiles_attrs[0]

    for key in tiles_attrs[0]:

        # if param is a dict, recursive iteration over it
        if isinstance(tiles_attrs[0][key], dict) :
            output[key] = fun_combine_attrs([attr[key] for attr in tiles_attrs], context)

        else :
            # store all data in a array
            try :
                values_key = [tile_attrs[key] for tile_attrs in tiles_attrs]
            except :
                logger.debug (f"   {key} is not present everywhere")
                continue

            if len(values_key) == 1:
                output[key] = values_key[0]

            # if values are numeric or string
            elif not isinstance(values_key[0], list) :
                output[key] = general_treatment(key, values_key)

            # if values are another list
            else :

                # if key need a specific treatement
                if key in SPECIFIC_ATTRS:
                    output[key] = specific_treatment_values(key, values_key)

                # if values are list of numerical/string
                elif isinstance(values_key[0][0], (str, int, float, complex)):
                    i = 0
                    while i < len(values_key) and values_key[0] == values_key[i] :
                        i=i+1
                    if i ==  len(values_key) :
                        output[key] = values_key[0]
                    else :
                        output[key] = []
                        logger.debug(f"   {key} can't be merged (str list case)")

                # if values are list of dict
                elif isinstance(values_key[0][0], dict) :
                    output[key] = []
                    for b in range(len(values_key[0])) :
                        output[key].append(fun_combine_attrs([key_[b] for key_ in values_key], context))

                # if values are list of list
                elif isinstance(values_key[0][0], list):

                    i = 0
                    while i < len(values_key) and set(values_key[0]) == set(values_key[i]):
                        i = i + 1
                    if i == len(values_key):
                        output[key] = values_key[0]
                    else:
                        output[key] = []
                        logger.debug (f"   {key} can't be merged (str list case)")
                else:
                    logger.debug (f"   {key} error")

    return output
