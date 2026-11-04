"""Sentinel-1 product-specific SAFE preprocessing and metadata helpers."""

import copy
import datetime
import glob
import itertools
import logging
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, Iterable, List, Optional, TextIO, Tuple

import numpy as np
import pandas as pd
import xarray as xr
import xmlschema
from defusedxml.ElementTree import fromstring, tostring
from pydantic import alias_generators
from xarray import DataArray, DataTree

from eopf.common.constants import EOCONTAINER_CATEGORY
from eopf.common.file_utils import AnyPath
from eopf.common.temp_utils import EOLocalTemporaryFolder
from eopf.store.mapping_manager import EOPFMappingManager, EOPreprocess
from eopf.store.safe_reader_helpers import EODataTreeSafeFinalize

# mypy: disable-error-code="union-attr"

ANNOTATION_SCHEMA = "support/s1-level-1-product.xsd"
NO_POL_CONDITIONS_GROUPS = ["attitude", "orbit"]
CAMEL_CASE_EXCEPTIONS = {
    "t_0": "t0",
}
DEPRECATED_ATTRS = [
    "general_annotation/attitude_list",
    "general_annotation/product_information/pass",
    "general_annotation/product_information/radar_frequency",
    "general_annotation/product_information/timeliness_category",
    "general_annotation/orbit_list",
    "image_annotation/image_information/azimuth_pixel_spacing",
    "image_annotation/image_information/range_pixel_spacing",
    "processing_information/azimuth_processing",
    "processing_information/processor_scaling_factor",
    "processing_information/range_processing",
    "processing_information/input_dimensions",
    "projection",
    "range_sampling_rate",
    "timeliness_category",
]
PRODUCT_POL_INDEX = {
    "S01SS.SLC": -1,
    "S01SS.GRD": -1,
    "S01SS.OCN": -1,
    "S01SIWSLC": -2,
    "S01SIWGRD": -1,
    "S01SIWOCN": -2,
    "S01SEWSLC": -2,
    "S01SEWGRD": -1,
    "S01SEWOCN": -2,
    "S01SWVSLC": -3,
    "S01SWVOCN": -1,
}


def to_snake_recursive(
    struct: dict[str, Any] | list[Any],
) -> dict[str, Any] | list[Any]:
    """Recursively convert mapping keys to snake_case."""
    if isinstance(struct, dict):
        struct = {alias_generators.to_snake(k): to_snake_recursive(v) for k, v in struct.items()}
    elif isinstance(struct, list):
        struct = [to_snake_recursive(v) for v in struct]
    return struct


def sanitize_dollar_values(values: Any) -> Any:
    """Convert xmlschema dollar-text values to numeric lists when needed."""
    fixed = values
    if isinstance(values, str):
        fixed = [i.item() for i in map(np.float64, values.split(" "))]
    return fixed


def fix_lists(struct: dict[str, Any] | list[Any]) -> dict[str, Any] | list[Any]:
    """Normalize xmlschema list and text-value conventions."""
    fixed = {}
    if isinstance(struct, dict):
        for k, v in struct.items():
            if k == "@count":
                continue
            if k[-5:] == "_list":
                try:
                    fixed[k] = fix_lists(struct[k][k[:-5]])
                except Exception:
                    fixed[k] = fix_lists(fix_lists(struct[k]))
            elif k == "$":
                fixed = sanitize_dollar_values(v)
            elif k in CAMEL_CASE_EXCEPTIONS:
                fixed[CAMEL_CASE_EXCEPTIONS[k]] = v
            else:
                fixed[k] = fix_lists(struct[k])
    elif isinstance(struct, list):
        fixed = [fix_lists(v) for v in struct]  # type: ignore
    else:
        fixed = struct
    return fixed


def clean_leaves(d: Dict[Any, Any] | list[Any]) -> Dict[str, Any] | list[Any]:
    if not isinstance(d, (dict, list)):
        return d
    if isinstance(d, list):
        cleaned_list = []
        for item in d:
            cleaned_item = clean_leaves(item)
            # Only keep if it is not None AND not an empty collection
            if isinstance(cleaned_item, (dict, list)) and not cleaned_item:
                continue
            cleaned_list.append(cleaned_item)
        return cleaned_list
    # else It is a dict
    cleaned: dict[str, Any] = {}
    for k, v in d.items():
        v_clean = clean_leaves(v)
        # Check if it is an empty dict or empty list
        if isinstance(v_clean, (dict, list)) and not v_clean:
            continue
        cleaned[k] = v_clean
    return cleaned


def delete_deprecated_attrs_from_dict(d: dict[str, Any], path: str) -> None:
    keys = path.split("/")
    branches = keys[:-1]
    leaf = keys[-1]
    for k in branches:
        d = d.get(k, {})
    d.pop(leaf, None)


def delete_deprecated_attrs(d: dict[str, Any] | list[Any], path: str) -> None:
    if isinstance(d, list):
        if path in d:
            d.remove(path)
    elif isinstance(d, Dict):
        delete_deprecated_attrs_from_dict(d, path)
    for e in d.get("general_annotation", {}).get("downlink_information_list", []):
        e.get("downlink_values", {}).pop("data_take_id", None)


def sanitize_metadata_dict(image_information: dict[str, Any] | list[Any]) -> dict[str, Any] | list[Any]:
    """Normalize decoded annotation metadata keys and list structures."""
    image_information = to_snake_recursive(image_information)
    image_information = fix_lists(image_information)
    return image_information


def parse_tag(
    xml_fp: TextIO,
    schema_path: str,
    query: str,
    validation: str = "skip",
) -> dict[str, Any]:
    """Decode a selected XML tag using the Sentinel-1 annotation schema."""
    schema = xmlschema.XMLSchema(schema_path)
    if hasattr(xml_fp, "seek"):
        xml_fp.seek(0)
    xml_tree = ET.parse(xml_fp)
    tag_dict: Any = schema.decode(xml_tree, query, validation=validation)
    return tag_dict


def parse_annotations(safe_path: str) -> Dict[str, Any]:
    """Parse Sentinel-1 annotation XML files from a SAFE product."""
    schema = f"{safe_path}/{ANNOTATION_SCHEMA}"
    annotations = glob.glob(f"{safe_path}/annotation/*.xml")
    annotations_metadata = {}
    for annotation in annotations:
        with open(annotation, "r") as fp:
            quality_information = parse_tag(fp, schema, "qualityInformation")
            general_annotation = parse_tag(fp, schema, "generalAnnotation")
            image_information = parse_tag(fp, schema, "imageAnnotation")
            swath_merging = parse_tag(fp, schema, "swathMerging")
            swath_timing = parse_tag(fp, schema, "swathTiming")

        annotations_metadata.update(
            {
                annotation: {
                    "quality_information": sanitize_metadata_dict(quality_information),
                    "general_annotation": sanitize_metadata_dict(general_annotation),
                    "image_annotation": sanitize_metadata_dict(image_information),
                    "swath_merging": sanitize_metadata_dict(swath_merging),
                    "burst_timing": sanitize_metadata_dict(swath_timing),
                },
            },
        )
    return annotations_metadata


def reformat_other_metadata(other_metadata: Dict[str, Any], annotations_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Merge annotation metadata into the matching other_metadata entry."""
    image_number = other_metadata["image_number"]
    for a in annotations_metadata:
        if a.endswith(f"-{image_number}.xml"):
            for meta in annotations_metadata[a]:
                other_metadata[meta] = annotations_metadata[a][meta]
    return other_metadata


def build_coordinates(additional_info: Dict[str, Any], range_dim_name: str) -> Tuple[Any, Any]:
    """Build coordinates from metadata for Sentinel-1 products."""

    azimuth_time = pd.date_range(
        start=additional_info["product_first_line_utc_time"],
        end=additional_info["product_last_line_utc_time"],
        periods=additional_info["number_of_lines"],
    ).astype("<M8[ns]")
    if range_dim_name == "ground_range":
        range = np.linspace(
            0,
            additional_info["range_pixel_spacing"] * (additional_info["number_of_samples"] - 1),
            additional_info["number_of_samples"],
        )
    else:  # "range_dim_name == "slant_range_time""
        range = np.linspace(
            additional_info["image_slant_range_time"],
            additional_info["image_slant_range_time"]
            + (additional_info["number_of_samples"] - 1) / additional_info["range_sampling_rate"],
            additional_info["number_of_samples"],
        )
    return azimuth_time, range


def sanitize_quality_range_coord(
    var: DataArray,
    eoc: DataTree,
    range_dim: str,
    additional_info: Dict[Any, Any],
) -> None:
    """Convert quality variables from pixel to ground-range coordinates."""
    var_name = str(var.name)
    pixel_indexes = var.coords["pixel"].isel(azimuth_time=0).values
    if range_dim == "ground_range":
        range_values = np.array([n * additional_info["range_pixel_spacing"] for n in pixel_indexes])
        coords = {
            "ground_range": ("ground_range", range_values),
        }
    elif range_dim == "slant_range_time":
        range_values = np.array(
            [
                additional_info["image_slant_range_time"] + n / additional_info["range_sampling_rate"]
                for n in pixel_indexes
            ],
        )
        coords = {
            "slant_range_time": ("slant_range_time", range_values),
        }
    var = var.assign_coords(coords=coords)
    var = var.drop_vars(["line", "pixel"], errors="ignore")
    eoc[var_name] = DataArray(
        data=var,
        attrs=var.attrs,
    )


def prepare_noise_azimuth_subvars(var: DataArray) -> Any:
    fl = var.values.tolist()
    return fl[0] if isinstance(fl, list) else fl


def prepare_noise_azimuth(noise_azimuth_node: DataArray, product: DataTree, var: str) -> None:
    """Split noise azimuth lookup tables into per-swath nodes."""
    noise_azimuth = noise_azimuth_node.ds.compute()
    swaths = list(set(noise_azimuth.swath.values.tolist()))
    swaths.sort()
    azimuth_sub_sizes: List[Any] = []
    for sw in swaths:
        noise_azimuth_swath = noise_azimuth.sel(swath=sw)
        if noise_azimuth_swath.swath.size > 1:
            azimuth_sub_sizes.append(
                sum(
                    [
                        noise_azimuth_swath.line.isel(swath=isw)
                        .where(noise_azimuth_swath.line.isel(swath=isw) >= 0, drop=True)
                        .size
                        for isw in range(noise_azimuth_swath.swath.size)
                    ],
                ),
            )
        else:
            azimuth_sub_sizes.append(noise_azimuth_swath.line.where(noise_azimuth_swath.line >= 0, drop=True).size)
    max_length_azimuth = max(azimuth_sub_sizes)
    dtype = "int32"
    fill_value = -999
    noise_azimuth_lut = np.full((max_length_azimuth, len(swaths)), np.nan)
    first_azimuth_line = np.full(len(swaths), fill_value, dtype=dtype)
    last_azimuth_line = np.full(len(swaths), fill_value, dtype=dtype)
    first_range_sample = np.full(len(swaths), fill_value, dtype=dtype)
    last_range_sample = np.full(len(swaths), fill_value, dtype=dtype)
    for n, sw in enumerate(swaths):
        noise_azimuth_swath = noise_azimuth.sel(swath=sw)
        lines: List[Any] = []
        lut_index = 0
        for isw in range(noise_azimuth_swath.swath.size):
            if noise_azimuth_swath.swath.size > 1:
                sel = noise_azimuth_swath.isel(swath=isw)
            else:
                sel = noise_azimuth_swath
            sel_drop = sel.where(sel.line >= 0, drop=True)
            lines.extend(sel_drop.line.values)
            lut = sel_drop["noise_azimuth_lut"].values
            noise_azimuth_lut[lut_index : lut_index + lut.size, n] = lut
            lut_index += lut.size

        azimuth_time = np.full(max_length_azimuth, np.nan)
        first_azimuth_line[n] = prepare_noise_azimuth_subvars(noise_azimuth_swath["first_azimuth_line"])
        last_azimuth_line[n] = prepare_noise_azimuth_subvars(noise_azimuth_swath["last_azimuth_line"])
        first_range_sample[n] = prepare_noise_azimuth_subvars(noise_azimuth_swath["first_range_sample"])
        last_range_sample[n] = prepare_noise_azimuth_subvars(noise_azimuth_swath["last_range_sample"])
        azimuth_time[: len(lines)] = product.measurements[var].azimuth_time.isel(azimuth_time=lines)
        azimuth_time[len(lines) :] = [azimuth_time[len(lines) - 1]] * (max_length_azimuth - len(lines))
        noise_lut = {
            "noise_azimuth_lut": (
                ["azimuth_time", "swath"],
                noise_azimuth_lut,
                noise_azimuth["noise_azimuth_lut"].attrs,
            ),
        }
        dims = ["swath"]
        data_vars = {
            "first_azimuth_line": (dims, first_azimuth_line, noise_azimuth["first_azimuth_line"].attrs),
            "last_azimuth_line": (dims, last_azimuth_line, noise_azimuth["last_azimuth_line"].attrs),
            "first_range_sample": (dims, first_range_sample, noise_azimuth["first_range_sample"].attrs),
            "last_range_sample": (dims, last_range_sample, noise_azimuth["last_range_sample"].attrs),
        }
    noise_da = xr.Dataset(
        data_vars=noise_lut,
        coords={"azimuth_time": ("azimuth_time", azimuth_time.astype("datetime64[ns]")), "swath": ("swath", swaths)},
        attrs=noise_azimuth.attrs,
    )
    vars = xr.Dataset(data_vars=data_vars, coords={"swath": ("swath", swaths)}, attrs=noise_azimuth.attrs)
    product.quality["noise_azimuth"] = xr.merge([noise_da, vars])


def compute_gcp_azimuth_time(azimuth_time: Any, line: int) -> np.datetime64:
    """Compute the azimuth time associated with a GCP line index."""
    delta = azimuth_time.diff().mean()
    if line >= len(azimuth_time):
        azimuth_time_val = np.datetime64(azimuth_time[-1] + ((line - len(azimuth_time)) * delta), "ns")
    elif line < 0:
        azimuth_time_val = np.datetime64(azimuth_time[0] - (line * delta), "ns")
    else:  # 0 <= ggp["line"] < len(azimuth_time)
        azimuth_time_val = np.datetime64(azimuth_time[line], "ns")
    return azimuth_time_val


def compute_gcp_range_coord(additional_info: Dict[Any, Any], pixel: int, range_coord_name: str) -> Any:
    """Compute a GCP range coordinate for ground or slant range."""
    if "slant" in range_coord_name:
        range_coord_val = additional_info["image_slant_range_time"] + (pixel / additional_info["range_sampling_rate"])
    else:  # "ground" in range_coord_name
        range_coord_val = pixel * additional_info["range_pixel_spacing"]
    return range_coord_val


def build_gcp_variables(
    gcp: DataTree,
    azimuth_time: Any,
    range_coord_name: str,
    additional_info: Dict[Any, Any],
) -> Iterable[Tuple[str, DataArray]]:
    """
    Unstack dimensions in gcp group, in order to convert variables
    from 1D (grid_point) to 2D (azimuth_time, slant_range_time) for GRD.
    """

    geolocation_grid_points = _generate_geolocation_grid(gcp)

    azimuth_time_sel = []
    range_coord_sel = []
    line_set = set()
    pixel_set = set()

    for ggp in geolocation_grid_points:
        if ggp["line"] not in line_set:
            azimuth_time_sel.append(compute_gcp_azimuth_time(azimuth_time, ggp["line"]))
            line_set.add(ggp["line"])
        if ggp["pixel"] not in pixel_set:
            range_coord_sel.append(compute_gcp_range_coord(additional_info, ggp["pixel"], range_coord_name))
            pixel_set.add(ggp["pixel"])
    shape = (len(azimuth_time_sel), len(range_coord_sel))
    dims = ("azimuth_time", range_coord_name)
    data_vars = {
        "latitude": (dims, np.full(shape, np.nan), gcp.attrs),
        "longitude": (dims, np.full(shape, np.nan), gcp.attrs),
        "height": (dims, np.full(shape, np.nan), gcp.attrs),
        "incidence_angle": (dims, np.full(shape, np.nan), gcp.attrs),
        "elevation_angle": (dims, np.full(shape, np.nan), gcp.attrs),
        "azimuth_time_gcp": (dims, np.full(shape, np.nan), gcp.attrs),
        "slant_range_time_gcp": (dims, np.full(shape, np.nan), gcp.attrs),
    }
    line = sorted(line_set)
    pixel = sorted(pixel_set)
    for ggp in geolocation_grid_points:
        for var_name, var in data_vars.items():
            j = line.index(ggp["line"])
            i = pixel.index(ggp["pixel"])
            var[1][j, i] = ggp[var_name]
    for var_name, var in data_vars.items():  # cannot assign directly a Dataset to an EOGroup
        var1 = var[1].astype(ggp[var_name].dtype)
        eovar = DataArray(
            data=var1,
            dims=dims,
        )
        yield (
            var_name,
            DataArray(
                data=eovar.assign_coords(
                    {
                        "azimuth_time": [dt.astype("<M8[ns]") for dt in azimuth_time_sel],
                        range_coord_name: range_coord_sel,
                        "line": ("azimuth_time", line),
                        "pixel": (range_coord_name, pixel),
                    },
                ),
                attrs=gcp.attrs,
            ),
        )


def _generate_geolocation_grid(gcp: DataTree) -> List[Dict[str, Any]]:
    # source: https://github.com/bopen/xarray-sentinel, xarray_sentinel/sentinel1.py#L227
    geolocation_grid_points: List[Dict[str, Any]] = [{} for _ in range(gcp.sizes["grid_point"])]
    for coord_name, coord_values in gcp.coords.items():
        for idx, v in enumerate(coord_values.values):
            geolocation_grid_points[idx].update({str(coord_name): v})
    for var_name, var_values in gcp.data_vars.items():
        for idx, v in enumerate(var_values.values):
            geolocation_grid_points[idx].update({str(var_name): v})
    return geolocation_grid_points


def assign_degree_coord_to_doppler_centroid_vars(product: DataTree) -> None:
    """Assign degree coordinates to Doppler centroid polynomial variables."""
    for var in ("data_dc_polynomial", "geometry_dc_polynomial"):
        if var in product.conditions.doppler_centroid:
            data_var = product.conditions.doppler_centroid[var]
            product.conditions.doppler_centroid[var] = DataArray(
                data=data_var.assign_coords(
                    azimuth_time=("azimuth_time", data_var.azimuth_time.data),
                    degree=("degree", list(range(data_var.degree.size))[::-1]),
                ),
                attrs=data_var.attrs,
            )
            product.conditions.doppler_centroid[var].coords["azimuth_time"].attrs.update(
                data_var.azimuth_time.attrs,
            )
            product.conditions.doppler_centroid[var].coords["degree"].attrs.update(data_var.degree.attrs)


def assign_axis_coord_to_orbit_vars(product: DataTree) -> None:
    """Assign axis coordinates to orbit position and velocity variables."""
    for var in ("position", "velocity"):
        if var in product.conditions.orbit:
            data_var = product.conditions.orbit[var]
            product.conditions.orbit[var] = DataArray(
                data=data_var.assign_coords(
                    azimuth_time=("azimuth_time", data_var.azimuth_time.data),
                    axis=("axis", ["x", "y", "z"]),
                ),
                attrs=data_var.attrs,
            )
            product.conditions.orbit[var].coords["azimuth_time"].attrs.update(data_var.azimuth_time.attrs)


def assign_range_coord_to_antena_pattern_vars(product: DataTree) -> None:
    """Assign range-related coordinates to antenna pattern variables."""
    for var in ("slant_range_time_ap", "elevation_angle", "incidence_angle"):
        if var in product.conditions.antenna_pattern:
            data_var = product.conditions.antenna_pattern[var]
            updated = data_var.assign_coords(
                azimuth_time=("azimuth_time", data_var.azimuth_time.data),
                count=("count", list(range(data_var.sizes["count"]))),
            )

            updated.coords["count"].attrs.update(data_var.coords["count"].attrs)
            updated.coords["azimuth_time"].attrs.update(data_var.azimuth_time.attrs)

            product.conditions.antenna_pattern[var] = updated


def build_burst_polygon(burst_data: Dict[Any, Any]) -> Dict[Any, Any]:
    """Build a GeoJSON polygon from burst corner coordinates."""
    corners = burst_data["measurements"]["slc"].isel(polarization=0, azimuth_time=[0, -1], slant_range_time=[0, -1])
    gcp = burst_data["conditions"]["gcp"]
    latitude = gcp["latitude"].isel(polarization=0).interp_like(corners, kwargs={"fill_value": "extrapolate"}).values
    longitude = gcp["longitude"].isel(polarization=0).interp_like(corners, kwargs={"fill_value": "extrapolate"}).values
    geojson = {
        "coordinates": [
            [
                [longitude[0][0], latitude[0][0]],
                [longitude[0][1], latitude[0][1]],
                [longitude[1][1], latitude[1][1]],
                [longitude[1][0], latitude[1][0]],
                [longitude[0][0], latitude[0][0]],
            ],
        ],
        "type": "Polygon",
    }
    attrs = copy.deepcopy(burst_data["attributes"])
    attrs["stac_discovery"]["geometry"] = geojson
    return attrs


def refine_attrs(
    attrs: Dict[Any, Any],
    other_metadata: Dict[Any, Any],
    eop: DataTree,
    name: str,
    product: DataTree,
    annotations_metadata: Dict[Any, Any],
    processing_history: Dict[Any, Any],
) -> None:
    pols = eop.attrs["stac_discovery"]["properties"]["sar:polarizations"]
    for pol in pols:
        if f"_{pol}" in name:
            name_aggreg = name.replace(f"_{pol}", "")
            break
    # duplicate and merge attributes into subproducts
    full_other_metadata = eop.attrs["other_metadata"] | product.attrs.get("other_metadata", {})
    metadata = reformat_other_metadata(
        full_other_metadata,
        annotations_metadata,
    )
    for path in DEPRECATED_ATTRS:
        delete_deprecated_attrs(metadata, path)
    attrs.update(
        {
            name_aggreg: {
                "stac_discovery": eop.attrs["stac_discovery"] | product.attrs.get("stac_discovery", {}),
                "other_metadata": metadata,
                "processing_history": processing_history,
            },
        },
    )
    product.attrs.update(attrs[name_aggreg])
    name_aggreg_attrs: Dict[str, Any] = {}
    for pol in pols:
        name_aggreg_attrs.update({pol: metadata})
    other_metadata[name_aggreg] = name_aggreg_attrs


def _get_pol_index_in_name(prod_name: str) -> int:
    for prod, i in PRODUCT_POL_INDEX.items():
        if re.match(prod, prod_name) is not None:
            break
    else:
        raise ValueError(f"Not recognized product name: {prod_name}")
    return i


def group_products_for_swath(
    cntnrs: List[Tuple[str, Any]],
    pols: List[str],
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Any]:
    measurements = {}
    conditions = {}
    quality = {}
    sort_by_swath = sorted(cntnrs, key=lambda x: "_".join(x[0].rsplit("_", 2)[-1:]))
    for _, grouped_cntnr in itertools.groupby(
        sort_by_swath,
        key=lambda x: x[1].attrs["other_metadata"]["image_annotation"]["processing_information"][
            "swath_proc_params_list"
        ][0]["swath"],
    ):
        random_cntnrs = list(grouped_cntnr)
        prod_name = random_cntnrs[0][0]  # name from first container
        i = _get_pol_index_in_name(prod_name)
        # order data following pols order
        cntnrs = sorted(random_cntnrs, key=lambda x: pols.index(x[0].rsplit("_")[i]))
        for pol in pols:
            prod_name = prod_name.replace(f"_{pol}", "")  # remove pol from name
        measurements_prod: Dict[str, Any] = {prod_name: []}
        conditions_prod: Dict[str, Any] = {prod_name: {}}
        quality_prod: Dict[str, Any] = {prod_name: {}}
        for _, cntnr in cntnrs:
            measurements_prod[prod_name].append(cntnr.measurements)
            for group in cntnr.conditions:
                if group not in conditions_prod[prod_name]:
                    conditions_prod[prod_name][group] = [cntnr.conditions[group]]
                else:
                    conditions_prod[prod_name][group].append(cntnr.conditions[group])
            for group in cntnr.quality:
                if group not in quality_prod[prod_name]:
                    quality_prod[prod_name][group] = [cntnr.quality[group]]
                else:
                    quality_prod[prod_name][group].append(cntnr.quality[group])
        measurements.update(measurements_prod)
        conditions.update(conditions_prod)
        quality.update(quality_prod)
    return measurements, conditions, quality, pols


def concat_to_simple_group(
    data: Dict[Any, Any],
    new_dim: str,
    dim_labels: List[str],
) -> Dict[Any, Any]:  # group without groups inside
    group: Dict[Any, Any] = {}
    for prod_name, arrays in data.items():
        group[prod_name] = {}
        group_concat = xr.concat([a.to_dataset() for a in arrays], new_dim, join="outer")
        group_concat.coords[new_dim] = dim_labels
        for varname, v in group_concat.items():
            group[prod_name][varname] = v
    return group


def concat_to_complex_group(
    data: Dict[Any, Any],
    new_dim: str,
    dim_labels: List[str],
) -> Dict[Any, Any]:  # group with groups inside
    group: Dict[Any, Any] = {}
    for prod_name, groups in data.items():
        group[prod_name] = {}
        for g, arrays in groups.items():
            group_concat = xr.concat([a.to_dataset() for a in arrays], new_dim, join="outer")
            group_concat.coords[new_dim] = dim_labels
            group[prod_name][g] = group_concat
    return group


def prepare_pol_concat(eop: DataTree) -> Dict[str, Any]:
    cntnrs = list(eop.children.items())
    pols = eop.attrs["stac_discovery"]["properties"]["sar:polarizations"]
    measurements_swap, conditions_swap, quality_swap, pols = group_products_for_swath(cntnrs, pols)
    measurements = concat_to_simple_group(measurements_swap, "polarization", pols)
    conditions = concat_to_complex_group(conditions_swap, "polarization", pols)
    quality = concat_to_complex_group(quality_swap, "polarization", pols)
    container_data = {
        p: {"measurements": measurements[p], "conditions": conditions[p], "quality": quality[p]} for p in measurements
    }
    return container_data


def rebuild_container(
    product_name: str,
    measurements: Dict[str, Any],
    conditions: Dict[str, Any],
    quality: Dict[str, Any],
) -> DataTree:
    product = DataTree(name=product_name)
    for var_name, var in measurements.items():
        product[f"measurements/{var_name}"] = var
    for group_name, group in conditions.items():
        for var_name, var in group.items():
            if group_name in NO_POL_CONDITIONS_GROUPS and "polarization" in var.coords:
                var = var.isel(polarization=0, drop=True)
            product[f"conditions/{group_name}/{var_name}"] = var
    for group_name, group in quality.items():
        for var_name, var in group.items():
            if var.__class__.__name__ == "DataArray":
                product[f"quality/{group_name}/{var_name}"] = var
            else:
                for v_name, v in var.items():
                    product[f"quality/{group_name}/{v_name}"] = v
    return product


def empty_container(container: DataTree) -> None:
    container_keys = list(container.keys())
    for product_name in container_keys:
        del container[product_name]


def finalise_container(
    eop: DataTree,
    data: Dict[str, Any],
    product_attrs: Dict[str, Any],
    other_metadata: Dict[str, Any],
) -> DataTree:
    for product_burst_name, product_burst_data in data.items():
        subproduct = rebuild_container(
            product_burst_name,
            product_burst_data["measurements"],
            product_burst_data["conditions"],
            product_burst_data["quality"],
        )
        attrs = product_attrs[product_burst_name]
        product_burst_stac_properties = (
            eop.attrs["stac_discovery"]["properties"]
            | product_attrs[product_burst_name]["stac_discovery"]["properties"]
        )
        attrs["stac_discovery"]["properties"] = product_burst_stac_properties
        subproduct.attrs = attrs
        subproduct.attrs["other_metadata"] = other_metadata[product_burst_name]
        eop[product_burst_name] = subproduct
    return eop


def finalise_gcp_variables(
    product: DataTree,
    azimuth_time: Any,
    additional_info: Dict[str, Any],
    range_dim_name: str,
) -> None:
    for var_name, eovar in build_gcp_variables(
        product.conditions.gcp,
        azimuth_time,
        range_dim_name,
        additional_info,
    ):
        product.conditions.gcp[var_name] = eovar


class S01GRHSafeFinalize(EODataTreeSafeFinalize):
    """
    Finalize EOSafeStore import for Sentinel-1 GRD products.

    Example configuration::

        {
            "finalize_function": {
                "class": "S01GRHSafeFinalize"
            }
    """

    def __init__(self) -> None:
        self.var_name = "grd"
        self.range_dim_name = "ground_range"

    def finalize(
        self,
        eop: DataTree,
        url: AnyPath,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFMappingManager,
        **eop_kwargs: Any,
    ) -> DataTree:
        if not eop.cpm.product_kind == EOCONTAINER_CATEGORY:
            raise ValueError("Only container kind allowed")
        annotations_metadata = parse_annotations(url.fs_path)

        product_attrs: Dict[str, Any] = {}
        other_metadata: Dict[str, Any] = {}
        # procesing history should only be available at the product level
        processing_history = eop.attrs.pop("processing_history", dict())
        for name, product in eop.children.items():
            # refine metadata
            refine_attrs(product_attrs, other_metadata, eop, name, product, annotations_metadata, processing_history)

            # build coordinates
            additional_info = product.attrs.pop("additional_info")
            azimuth_time, range = build_coordinates(additional_info, self.range_dim_name)
            range_obj = {self.range_dim_name: (self.range_dim_name, range)}

            # measurements/<var_name>
            # There is no straightforward way to assign coordinates to existing variable,
            # so we have to recreate them. The DataArray.assign_coords shortcut does not
            # operate inplace.
            # https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/issues/619
            data = product.measurements[self.var_name].assign_coords(
                azimuth_time=("azimuth_time", azimuth_time),
                **range_obj,
            )
            chunk_sizes = {
                dim: chunk_size for dim, chunk_size in mapping.get("chunk_sizes", {}).items() if dim in data.coords
            }
            product.measurements[self.var_name] = DataArray(
                data=data.chunk(chunk_sizes),
                attrs=product.measurements[self.var_name].attrs,
            )

            quality = product.quality
            del product["quality"]
            product["quality"] = DataTree(name="quality")
            # quality/noise_azimuth
            if "noise_azimuth" in quality:
                prepare_noise_azimuth(quality["noise_azimuth"], product, self.var_name)
            # quality/noise_range
            if "noise_range" in quality:
                product.quality["noise_range"] = DataTree(name="noise_range")
                sanitize_quality_range_coord(
                    quality.noise_range["noise_range_lut"],
                    product.quality.noise_range,
                    self.range_dim_name,
                    additional_info,
                )
            # quality/calibration
            if "calibration" in quality:
                product.quality["calibration"] = DataTree(name="calibration")
                for var in quality.calibration:
                    sanitize_quality_range_coord(
                        quality.calibration[var],
                        product.quality.calibration,
                        self.range_dim_name,
                        additional_info,
                    )

            assign_degree_coord_to_doppler_centroid_vars(product)
            assign_axis_coord_to_orbit_vars(product)
            assign_range_coord_to_antena_pattern_vars(product)

            # gcp
            finalise_gcp_variables(product, azimuth_time, additional_info, self.range_dim_name)

        eop_data = prepare_pol_concat(eop)

        # empty the eocontainer
        empty_container(eop)

        # rebuild eocontainer
        other_metadata_clean = clean_leaves(other_metadata)

        if not isinstance(other_metadata_clean, dict):  # this check that fixes typing error
            raise TypeError("Expected cleaned metadata to be a dict")

        finalise_container(eop, eop_data, product_attrs, other_metadata_clean)
        return eop


class S01OCNSafeFinalize(EODataTreeSafeFinalize):
    """
    Finalize EOSafeStore import for Sentinel-1 OCN products.

    Example configuration::

        {
            "finalize_function": {
                "class": "S01OCNSafeFinalize"
            }
        }
    """

    def finalize(
        self,
        eop: DataTree,
        url: AnyPath,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFMappingManager,
        **eop_kwargs: Any,
    ) -> DataTree:
        if not eop.cpm.product_kind == EOCONTAINER_CATEGORY:
            raise ValueError("Only container kind allowed")
        # procesing history should only be available at the product level
        processing_history = eop.attrs.pop("processing_history", dict())
        # duplicate and merge attributes into subproducts
        for _, category in eop.children.items():
            for _, product in category.children.items():
                product_attrs = {
                    "stac_discovery": eop.attrs["stac_discovery"] | product.attrs.get("stac_discovery", {}),
                    "other_metadata": eop.attrs["other_metadata"] | product.attrs.get("other_metadata", {}),
                    "processing_history": processing_history,
                }
                product.attrs.update(product_attrs)
        return eop


class S01SLCSafeFinalize(S01GRHSafeFinalize):
    """
    Finalize EOSafeStore import for Sentinel-1 SLC products.

    Example configuration::

        {
            "finalize_function": {
                "class": "S01SLCSafeFinalize"
            }
        }
    """

    def __init__(self) -> None:
        self.var_name = "slc"
        self.range_dim_name = "slant_range_time"


class S01SXWSLCSafeFinalize(S01SLCSafeFinalize):
    """
    Finalize EOSafeStore import for Sentinel-1 SLC TOPSAR products.

    Example configuration::

        {
            "finalize_function": {
                "class": "S01SXWSLCSafeFinalize"
            }
        }
    """

    def finalize(
        self,
        eop: DataTree,
        url: AnyPath,
        mapping: Optional[dict[str, Any]],
        mapping_manager: EOPFMappingManager,
        **eop_kwargs: Any,
    ) -> DataTree:
        if not eop.cpm.product_kind == EOCONTAINER_CATEGORY:
            raise ValueError("Only container kind allowed")
        super().finalize(
            eop=eop,
            url=url,
            mapping=mapping,
            mapping_manager=mapping_manager,
            **eop_kwargs,
        )

        # Extract the container data
        container_data = S01SXWSLCSafeFinalize._extract_container_data(eop)

        # empty the eocontainer
        empty_container(eop)

        # rebuild eocontainer
        for product_burst_name, product_burst_data in container_data.items():
            subproduct = rebuild_container(
                product_burst_name,
                product_burst_data["measurements"],
                product_burst_data["conditions"],
                product_burst_data["quality"],
            )
            subproduct.attrs = build_burst_polygon(product_burst_data)
            min_date = subproduct.measurements.slc.azimuth_time.min()
            max_date = subproduct.measurements.slc.azimuth_time.max()
            subproduct.attrs["stac_discovery"]["properties"]["start_datetime"] = min_date.dt.strftime(
                "%Y-%m-%dT%H:%M:%S.%fZ"
            ).item()
            subproduct.attrs["stac_discovery"]["properties"]["end_datetime"] = max_date.dt.strftime(
                "%Y-%m-%dT%H:%M:%S.%fZ"
            ).item()
            middle_duration_ms = (max_date - min_date).item() / 2 / 1000
            subproduct.attrs["stac_discovery"]["properties"]["datetime"] = (
                datetime.datetime.strptime(
                    min_date.dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ").item(), "%Y-%m-%dT%H:%M:%S.%fZ"
                )
                + datetime.timedelta(microseconds=middle_duration_ms)
            ).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            burst_id = subproduct.attrs["stac_discovery"]["properties"]["sar:relative_burst"]
            for pol in subproduct.attrs["other_metadata"]:
                burst_list = subproduct.attrs["other_metadata"][pol]["burst_timing"].pop("burst_list")
                for n, burst in enumerate(burst_list):
                    if burst.get("burst_id", n) == int(burst_id):
                        burst.pop("byte_offset")
                        subproduct.attrs["other_metadata"][pol]["burst_timing"].update(**burst)
                        break
            eop[product_burst_name] = subproduct
        return eop

    @staticmethod
    def _extract_container_data(container: DataTree) -> Dict[str, Any]:
        """
        Extract the container data to further rebuild a new one
        Parameters
        ----------
        container

        Returns
        -------

        """
        logger = logging.getLogger("eopf.s01.safe_finalizer")
        container_data = {}
        pols = container.attrs["stac_discovery"]["properties"]["sar:polarizations"]
        for product_name, product in container.children.items():
            # split into bursts
            azimuth_time_interval = product.attrs["other_metadata"][pols[0]]["image_annotation"]["image_information"][
                "azimuth_time_interval"
            ]
            burst_info = product.attrs["other_metadata"][pols[0]].get("burst_timing")
            burst_list = burst_info["burst_list"]
            for burst_idx, b in enumerate(burst_list):
                burst_id = b.get("burst_id", burst_idx)
                first_azimuth_time_burst = b.get("azimuth_time")
                product_burst_name = f"{product_name}_{burst_id}"
                lines_per_burst = burst_info["lines_per_burst"]

                product_burst_attrs = copy.deepcopy(product.attrs)
                product_burst_stac_properties = (
                    container.attrs["stac_discovery"]["properties"]
                    | product_burst_attrs["stac_discovery"]["properties"]
                )
                product_burst_attrs["stac_discovery"]["properties"] = product_burst_stac_properties
                product_burst_attrs["stac_discovery"]["properties"]["sar:relative_burst"] = burst_id

                container_data[product_burst_name] = {
                    "attributes": product_burst_attrs,
                    "measurements": {},
                    "conditions": {},
                    "quality": {},
                }

                start_idx, end_idx = (
                    lines_per_burst * burst_idx,
                    lines_per_burst * (burst_idx + 1),
                )
                stop = datetime.datetime.strptime(
                    first_azimuth_time_burst,
                    "%Y-%m-%dT%H:%M:%S.%f",
                ) + datetime.timedelta(seconds=lines_per_burst * azimuth_time_interval)
                azimuth_time_burst = pd.date_range(
                    start=first_azimuth_time_burst,
                    end=stop.isoformat(),
                    periods=lines_per_burst,
                ).astype("<M8[ns]")

                for var_name, var in product.measurements.items():
                    splitted_data_var = var.isel(azimuth_time=slice(start_idx, end_idx))
                    splitted_data_var_retimed = splitted_data_var.assign_coords(
                        {"azimuth_time": azimuth_time_burst[: splitted_data_var.azimuth_time.size]}
                    )
                    container_data[product_burst_name]["measurements"][var_name] = splitted_data_var_retimed

                for group_name, group in product.conditions.items():
                    container_data[product_burst_name]["conditions"].update({group_name: {}})
                    for var_name, var in group.items():
                        container_data[product_burst_name]["conditions"][group_name][var_name] = var

                for group_name, group in product.quality.items():
                    container_data[product_burst_name]["quality"].update({group_name: {}})
                    for var_name, var in group.items():
                        try:
                            container_data[product_burst_name]["quality"][group_name][var_name] = var
                        except TypeError as err:
                            # TODO
                            logger.error(f"quality/{group_name}/{var_name}\n : {err}")

        return container_data


class S01SL0_SafePreprocess(EOPreprocess):
    """Preprocess Sentinel-1 level-0 SAFE manifest metadata."""

    def __init__(self) -> None:
        XML_NAMESPACES = {
            "sdf": "http://www.gael.fr/2004/12/drb/sdf",
            "xs": "http://www.w3.org/2001/XMLSchema",
            "safe": "http://www.esa.int/safe/sentinel/1.1",
            "s0": "http://www.esa.int/safe/sentinel-1.0",
            "s1": "http://www.esa.int/safe/sentinel-1.0/sentinel-1",
            "s1sar": "http://www.esa.int/safe/sentinel-1.0/sentinel-1/sar",
            "xfdu": "urn:ccsds:schema:xfdu:1",
            "gml": "http://www.opengis.net/gml",
            "sentinel1": "http://www.esa.int/safe/sentinel/sentinel-1/1.0",
            "xsi": "http://www.w3.org/2001/XMLSchema-instance",
        }
        # update namespaces
        self._ET = ET
        for ns, path in XML_NAMESPACES.items():
            self._ET.register_namespace(ns, path)

    def _merge_data(self, merged_root: ET.Element, source_root: ET.Element) -> None:
        """Duplicate the entire xmlData block for general product information.

        This function creates a complete copy of the xmlData block from the source
        manifest and appends it to the generalProductInformation metadataWrap.

        Args:
            merged_root: Root element of the merged manifest
            source_root: Root element of the source manifest

        Note:
            Modifies merged_root in place by adding complete xmlData blocks

        <xfdu:XFDU xmlns:xfdu="urn:ccsds:schema:xfdu:1">
        <metadataSection>
            <metadataObject ID="generalProductInformation" classification="DESCRIPTION" category="DMD">
                <metadataWrap mimeType="text/xml" vocabularyName="SAFE">
                    <xmlData>
        """

        for bloc_path, children_name in [
            (".//metadataObject[@ID='generalProductInformation']/metadataWrap", "xmlData"),
            (".//metadataObject[@ID='processing']/metadataWrap", "xmlData"),
            (".//metadataObject[@ID='measurementQualityInformation']/metadataWrap", "xmlData"),
            ("./dataObjectSection", "dataObject"),
        ]:
            # Find the metadataWrap for generalProductInformation in merged manifest
            merged_bloc = merged_root.find(bloc_path)
            # Find the xmlData in source manifest
            source_bloc_children = source_root.findall(f"{bloc_path}/{children_name}")

            if merged_bloc and source_bloc_children:
                for source_bloc_child in source_bloc_children:
                    merged_bloc.append(source_bloc_child)

    def _merge_manifests(self, manifests: List[ET.ElementTree]) -> ET.ElementTree:
        """Merge multiple Sentinel-1 IW manifest files into a single one.

        This function combines multiple Sentinel-1 IW (Interferometric Wide swath) manifest files,
        typically representing different polarizations (e.g., HH, HV, VH, VV), into a unified
        manifest by duplicating entire xmlData blocks for each polarization.

        The merging strategy:
        - Uses the first manifest as the base structure
        - Duplicates complete xmlData blocks from additional manifests
        - Combines data objects from all manifests into shared sections
        - Preserves original IDs by working with complete xmlData duplications

        Args:
            *manifests: Variable number of manifest files as ElementTree objects.
                       First manifest is used as base, others are merged into it.

        Returns:
            ET.ElementTree: Merged manifest file as ElementTree containing
                           all elements from all input manifests

        Raises:
            ValueError: If no manifests provided or manifests have incompatible structure
        """
        if not manifests:
            raise ValueError("At least one manifest must be provided")

        # if len(manifests) == 1:
        #     return manifests[0]

        # Create a deep copy of the first manifest as the base
        merged = self._ET.ElementTree(fromstring(tostring(manifests[0].getroot())))
        merged_root = merged.getroot()

        # Process each additional manifest
        for manifest in manifests[1:]:
            manifest_root = manifest.getroot()

            # Duplicate entire xmlData blocks for different metadata objects
            if merged_root is None or manifest_root is None:
                pass
            else:
                self._merge_data(merged_root, manifest_root)

        return merged

    def run(
        self,
        url: AnyPath,
        **kwargs: Any,
    ) -> AnyPath:
        """

        Parameters
        ----------
        url : AnyPath, path to the product on disc
        kwargs : other kwargs passed to the load call in eop_kwargs

        Returns
        -------
        None
        """
        logger = logging.getLogger("eopf.s01.l0.preprocessing")
        logger.info(f"Pre-processing START of S01 L0 product {url.fs_path}")

        # make sure we have the product locally
        if not url.islocal():
            # download the product locally if stored remote
            self._tmp_download_dir = url.get(recursive=True)
            logger.info(f"Downloaded {url.fs_path} to {self._tmp_download_dir.fs_path}")
        else:
            self._tmp_download_dir = url

        # copy the contents of the inputs in a temporary folder
        # manifest are not copied since they need to be merged
        manifest_paths: List[AnyPath] = []
        self._tmp_dir = EOLocalTemporaryFolder().get()
        subpath = self._tmp_dir / url.basename
        logger.info(f"Creating local copy of {url.fs_path} to {self._tmp_dir.fs_path}")
        if subpath.exists():
            return subpath

        subpath.mkdir()
        for elem_path in self._tmp_download_dir.glob("**/*"):
            # iterate over all downloaded products
            if elem_path.fs_path.endswith("manifest.safe"):
                # manifest will not be moved directly
                # they will be merged
                manifest_paths.append(elem_path)
            else:
                # not manifest elements will be moved
                elem_path._fs.copy(elem_path.fs_path, subpath.fs_path, recursive=True)

        logger.info("Manifest merging")
        # run the manifest merge
        # even if we have one manifest file, as the mapping xml paths use namespaces added by merge script
        # retrieve the contents of all manifests
        parsed_manifests: List[ET.ElementTree] = []
        for manifest_path in manifest_paths:
            with manifest_path.open(mode="r") as manifest_fobj:
                parsed_manifest = self._ET.parse(manifest_fobj)
                parsed_manifests.append(parsed_manifest)  # type: ignore

        # merge the manifests
        merged_manifest = self._merge_manifests(parsed_manifests)

        # write the merged manifest on disk
        merged_manifest_path = subpath / "manifest.safe"
        with merged_manifest_path.open(mode="wb") as manifest_fobj:
            merged_manifest.write(manifest_fobj)

        # return the new working directory
        logger.info(f"Pre-processing END of S01 L0 product {url.fs_path}")
        return subpath
