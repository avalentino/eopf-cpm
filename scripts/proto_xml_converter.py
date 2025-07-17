#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
import json
import re
from pathlib import Path
from typing import Any, Optional, Union
from xml.etree.ElementTree import ElementTree

from eopf.common import xml_utils
from eopf.formatting import EOFormatterFactory
from eopf.logging import EOLogging

# main config
from eopf.store.mapping_factory import EOPFAbstractMappingFactory

source_product_name = (
    "S3A_OL_0_EFR____20210629T044945_20210629T045145_20210629T061945_0119_073_247______LN1_O_NR_002.SEN3/"
)
source_safe_folder = "absolute_path_to_the_product"
manifest_local_path = "xfdumanifest.xml"

# generated config
mapping_dict = EOPFAbstractMappingFactory().get_mapping(file_path=Path(source_product_name).name)
level = mapping_dict["recognition"]["product_type"]
destination_file = f"{level}_manifest.xml"


def set_xml_by_xpath(tree: Any, namespaces: dict[str, str], xpath: str, data: str) -> None:
    """Set data at xpath in a xml tree (according to namespaces)

    Parameters
    ----------
    tree: xml library ElementTree to modify
    namespaces
    xpath
    data
    """
    logger = EOLogging().get_logger("eopf.store")
    path_list = xpath.split("/@")
    for node in xml_utils.get_xpath_results(tree, path_list[0], namespaces=namespaces):
        # a/@b means attrib b of a. If there is no /@ it's not an attrib but the content (text) of the node.
        if len(path_list) == 1:
            node.text = data
        elif len(path_list) == 2:
            node.attrib[path_list[1]] = data
        else:
            # Not supposed to happen
            logger.info("FAIL", xpath, data)


def _to_str_path(attr_path_list: list[str]) -> str:
    return attr_path_list[0] + "[" + "][".join(attr_path_list[1:]) + "]"


def to_jinja_pattern(attr_path_list: list[str], pattern_type: Optional[str] = "") -> str:
    """Generate a jinja pattern string according to attr_path_list and pattern_type.

    Parameters
    ----------
    attr_path_list
    pattern_type

    Returns
    -------

    """
    logger = EOLogging().get_logger("eopf.store")
    jinja_attr_path = _to_str_path(attr_path_list)
    if pattern_type in [None, "", "to_int", "to_float"]:
        return "{{ " + jinja_attr_path + " }}"
    if pattern_type in ["to_geoJson"]:
        return "{% for coord in " + jinja_attr_path + " %}{{ coord [1] }} {{ coord [0] }} {% endfor %}"
    if pattern_type in ["to_ISO8601"]:
        return "{{ " + jinja_attr_path + "[:-1].replace('-','').replace(':','') }}"
    if pattern_type in ["is_optional"]:
        logger.info("MISS", jinja_attr_path, pattern_type)
        # A sign the mapping should have multiple pattern?
        logger.info("    suggestion : If the xpath is present add :")
        logger.info("    {{ " + jinja_attr_path + " }}")
        return ""
    if pattern_type in ["to_bbox", "to_imageSize"]:
        logger.info("SKIP", jinja_attr_path, pattern_type)
        return ""
    if pattern_type in ["Text"]:
        logger.info("SKIP", jinja_attr_path, pattern_type)
        return ""
    logger.info("UNKN", jinja_attr_path, pattern_type)
    return ""


def _convert_tree_to_template_impl(
    tree: ElementTree,
    attr_path_list: list[str],
    attributes_mapping: Any,
    namespaces: dict[str, str],
    format_factory: EOFormatterFactory,
) -> None:
    logger = EOLogging().get_logger("eopf.store")
    if isinstance(attributes_mapping, dict):
        for key, attr_mapping in attributes_mapping.items():
            _convert_tree_to_template_impl(
                tree,
                attr_path_list + [f"'{key}'"],
                attr_mapping,
                namespaces,
                format_factory,
            )
    elif isinstance(attributes_mapping, list):
        for index, attr_mapping in enumerate(attributes_mapping):
            _convert_tree_to_template_impl(
                tree,
                attr_path_list + [f"{index}"],
                attr_mapping,
                namespaces,
                format_factory,
            )
    else:
        pattern_type, _, xpath = format_factory.get_formatter(attributes_mapping)
        if xpath.startswith("concat"):  # not recognised by the formater factory.
            logger.info(
                f"MISS {attr_path_list} concat",
            )  # size of each part of the concat is unknown -> can't (auto?) slipt
            jinja_attr_path = _to_str_path(attr_path_list)
            logger.info(
                "    suggestion : if all concatened size is predictable replace the concat parts by something like:",
            )
            logger.info("    1) {{ " + jinja_attr_path + "[:-1] }}  2) {{ " + jinja_attr_path + "[-1] }}")
            return
        pattern = to_jinja_pattern(attr_path_list, pattern_type)
        if pattern:
            set_xml_by_xpath(tree, namespaces, xpath, pattern)


def convert_tree_to_template(
    tree: ElementTree,
    parsed_mapping: dict[str, Any],
    source_path: str,
    format_factory: EOFormatterFactory,
) -> None:
    """Modify a filled xml tree to a template  xml tree correponding to a mapping.

    Parameters
    ----------
    tree
    parsed_mapping
    source_path
    format_factory

    Returns
    -------

    """
    for mapping in parsed_mapping["data_mapping"]:
        if mapping["item_format"] != "xmlmetadata":
            continue
        source_path_split = mapping["source_path"].split(":")
        pattern = re.compile(source_path_split[0].lstrip("/"))
        if not pattern.match(source_path):
            continue
        namespaces = parsed_mapping[mapping["accessor_config"]["namespaces"]]
        attributes_mapping = parsed_mapping[mapping["accessor_config"]["mapping"]]
        local_name = ""

        if len(source_path_split) >= 2:
            local_name = source_path_split[-1]
        if local_name in ["", "/"]:
            local_name = "PRODUCT"
        _convert_tree_to_template_impl(tree, [local_name], attributes_mapping, namespaces, format_factory)


def convert_mapping_to_template(
    safe_file: str,
    manifest_source_path: str,
    mapping: Union[str, dict[str, Any]],
    destination_file: str,
    format_factory: Optional[EOFormatterFactory] = None,
) -> None:
    """Generate and write a template  xml tree correponding to a mapping from an existing filled xml file.

    Parameters
    ----------
    tree
    parsed_mapping
    source_path
    format_factory

    Returns
    -------

    """
    if format_factory is None:
        format_factory = EOFormatterFactory()
    mapping_dict: dict[str, Any]
    if isinstance(mapping, dict):
        mapping_dict = mapping
    else:
        with open(mapping, "r") as f_mapping:
            mapping_dict = json.load(f_mapping)
    source_safe_folder = Path(safe_file)
    manifest_file = str(source_safe_folder / manifest_source_path)
    tree = xml_utils.parse_xml(manifest_file)
    convert_tree_to_template(tree, mapping_dict, manifest_source_path, format_factory)
    with open(destination_file, "wb") as f:
        tree.write(f, encoding="utf-8")


convert_mapping_to_template(source_safe_folder, manifest_local_path, mapping_dict, destination_file)

# concat : {{ PRODUCT.properties.platform[:-1] }} {{ PRODUCT.properties.platform[-1] }}
