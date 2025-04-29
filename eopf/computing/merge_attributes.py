from datetime import datetime
from typing import Any, Tuple

import numpy as np
from dateutil.parser import parse
from xarray import DataTree

from eopf import EOLogging

logger = EOLogging().get_logger("eopf.computing.merge")


SPECIFIC_ATTRS = ["proj:bbox", "proj:transform", "bbox", "coordinates", "eopf:image_size", "history", "proj:wkt2"]


def general_treatment(key: str, values_key: list[Any]) -> Any | None:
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
            i += 1
        if i == len(values_key):
            output_value = values_key[0]
        else:
            logger.debug(f"   {key} can't be merged (list case)")

    else:

        # if all values are the same
        if len(list(set(values_key))) == 1:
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


def specific_treatment_values(key: str, values_key: list[Any] | Any) -> list[Any] | Any:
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
    if "bbox" in key and isinstance(values_key[0][key], (int, float, complex)):
        values_key = np.array(values_key)
        x = values_key[:, [0, 2]].flatten()
        y = values_key[:, [1, 3]].flatten()

        # compute upper left and bottom right of all bbox
        output_value = [min(x), min(y), max(x), max(y)]

    elif key == "coordinates":
        if isinstance(values_key[0][0][0], list):
            output_value = [values for values in values_key]
        else:
            output_value = general_treatment(key, values_key)
    elif key == "proj:transform" and isinstance(values_key[0], list):
        output_value = values_key[0]
        output_value[2] = min([values[2] for values in values_key])
        output_value[5] = max([values[5] for values in values_key])
    else:
        logger.debug(f"   {key} computation is not taken into account")

    return output_value


def fun_combine_attrs(tiles_attrs: list[Any], context: dict[Any, Any] | None) -> list[Any] | Any | None:
    """
    Customized fonction to merge attributes

    @param tiles_attrs:
    @param context:
    @return merged dict
    """
    output = {}

    # if there is only one value to merge
    if len(tiles_attrs) == 1:
        return tiles_attrs[0]

    for key in tiles_attrs[0]:

        # if param is a dict, recursive iteration over it
        if isinstance(tiles_attrs[0][key], dict):
            output[key] = fun_combine_attrs([attr[key] for attr in tiles_attrs], context)

        else:
            # store all data in a array
            try:
                values_key = [tile_attrs[key] for tile_attrs in tiles_attrs]
            except Exception:
                logger.debug(f"   {key} is not present everywhere")
                continue

            if len(values_key) == 1:
                output[key] = values_key[0]

            # if values are numeric or string
            elif not isinstance(values_key[0], list):
                output[key] = general_treatment(key, values_key)

            # if values are another list
            else:

                # if key need a specific treatement
                if key in SPECIFIC_ATTRS:
                    output[key] = specific_treatment_values(key, values_key)

                # if values are list of numerical/string
                elif isinstance(values_key[0][0], (str, int, float, complex)):
                    i = 0
                    while i < len(values_key) and values_key[0] == values_key[i]:
                        i += 1
                    if i == len(values_key):
                        output[key] = values_key[0]
                    else:
                        output[key] = []
                        logger.debug(f"   {key} can't be merged (str list case)")

                # if values are list of dict
                elif isinstance(values_key[0][0], dict):
                    new_value = []
                    for b in range(len(values_key[0])):
                        new_value.append(fun_combine_attrs([key_[b] for key_ in values_key], context))
                    output[key] = new_value
                # if values are list of list
                elif isinstance(values_key[0][0], list):
                    i = 0
                    while i < len(values_key) and set(values_key[0]) == set(values_key[i]):
                        i = i + 1
                    if i == len(values_key):
                        output[key] = values_key[0]
                    else:
                        output[key] = []
                        logger.debug(f"   {key} can't be merged (str list case)")
                else:
                    logger.debug(f"   {key} error")

    return output


def compute_clouds_snow_cover(dt: DataTree) -> Tuple[float, float]:
    """
    Compute cloud and snow cover from l1c_classification mask

    @param dt: input datatree
    @return cloud cover (opaque + cirrus) (%), snow cover (%)
    """
    array = dt["/conditions/mask/l1c_classification/r60m"].data_vars["b00"]
    image_length = array.shape[0] * array.shape[1]

    unique, counts = np.unique(array, return_counts=True)
    count_flag = dict(zip(unique, counts))

    flags = array.attrs["flag_masks"]
    flag_meanings = array.attrs["flag_meanings"]

    FLAG_OPAQUE = flags[flag_meanings.index("OPAQUE")]
    FLAG_CIRRUS = flags[flag_meanings.index("CIRRUS")]
    FLAG_SNOW_ICE = flags[flag_meanings.index("SNOW_ICE")]

    count_opaque = count_flag[FLAG_OPAQUE] if FLAG_OPAQUE in count_flag else 0
    count_cirrus = count_flag[FLAG_CIRRUS] if FLAG_CIRRUS in count_flag else 0
    count_snow = count_flag[FLAG_SNOW_ICE] if FLAG_SNOW_ICE in count_flag else 0

    cloud_percentage = (count_opaque + count_cirrus) / image_length * 100
    snow_percentage = count_snow / image_length * 100

    return cloud_percentage, snow_percentage


def get_sun_angles(dt: DataTree) -> Tuple[float, float]:
    """
    Compute azimuth and zenith angles mean

    @param dt: input datatree
    @return zenith and azimuth angles (degrees)
    """
    sun_angles_data = dt["/conditions/geometry"].data_vars["sun_angles"]
    type_angles = sun_angles_data.angle
    dict_angles = {}

    for a, angle in enumerate(type_angles):
        dict_angles[angle.values.tolist()] = np.mean(sun_angles_data[a].values)
    return dict_angles["zenith"], dict_angles["azimuth"]


def get_image_size_info(dt: DataTree) -> list[Any]:
    """
    Compute output image size by resolution

    @param dt: input datatree
    @return dict with angles values (degrees)
    """
    image_size = []
    b02 = dt["/measurements/reflectance/r10m/b02"]
    image_size.append(
        {
            "columns": len(b02.x),
            "name": "bands 02, 03, 04, 08",
            "rows": len(b02.y),
            "start_offset": int(b02.x.values[0]),
            "track_offset": int(b02.y.values[0]),
        },
    )

    b05 = dt["/measurements/reflectance/r20m/b05"]
    image_size.append(
        {
            "columns": len(b05.x),
            "name": "bands 05, 06, 07, 8A, 11, 12",
            "rows": len(b02.y),
            "start_offset": int(b05.x.values[0]),
            "track_offset": int(b05.y.values[0]),
        },
    )

    b01 = dt["/measurements/reflectance/r60m/b01"]
    image_size.append(
        {
            "columns": len(b01.x),
            "name": "bands 01, 09, 10",
            "rows": len(b02.y),
            "start_offset": int(b01.x.values[0]),
            "track_offset": int(b01.y.values[0]),
        },
    )
    return image_size


def update_attrib(dt: DataTree) -> DataTree:
    """
    Update attribute with merged data

    @param ds: DataTree
    @return new DataTree with updated attributes
    """

    # general information
    dt.attrs["stac_discovery"]["id"] = ""  # todo

    # angles azimuth/zenith
    zenith_angle, azimuth_angle = get_sun_angles(dt)
    dt.attrs["other_metadata"]["mean_sun_azimuth_angle_in_deg_for_all_bands_all_detectors"] = azimuth_angle
    dt.attrs["other_metadata"]["mean_sun_zenith_angle_in_deg_for_all_bands_all_detectors"] = zenith_angle

    # cloud and snow cover
    cloud_percentage, snow_percentage = compute_clouds_snow_cover(dt)
    dt.attrs["stac_discovery"]["properties"]["eo:cloud_cover"] = cloud_percentage
    dt.attrs["stac_discovery"]["properties"]["eo:snow_cover"] = snow_percentage

    # image size / resolution
    dict_image_size = get_image_size_info(dt)
    dt.attrs["stac_discovery"]["properties"]["eopf:image_size"] = dict_image_size

    return dt
