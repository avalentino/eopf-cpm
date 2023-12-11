import copy
import re
from pathlib import Path
from typing import Any, Dict, Optional

import pkg_resources

from eopf.common import file_utils
from eopf.config.config import EOConfiguration
from eopf.exceptions import (
    EOQCConfigFactoryNoDefaultConfiguration,
    MissingConfigurationParameterError,
)
from eopf.exceptions.errors import MappingMissingError, MissingArgumentError
from eopf.logging import EOLogging

EOConfiguration().register_requested_parameter("mapping_folder", param_is_optional=True)


class EOMappingFactory:
    FILENAME_RECO = "filename_pattern"
    TYPE_RECO = "product_type"
    RECO = "recognition"

    def __init__(self, default_mappings: bool = True) -> None:
        self.LOGGER = EOLogging().get_logger("eopf.mapping_factory")
        self.mapping_set: set[str] = set()
        if default_mappings:
            self.load_default_mapping()

    def load_default_mapping(self) -> None:
        try:
            path_directory = Path(EOConfiguration().mapping_folder)
            for mapping_path in path_directory.glob("*.json"):
                self.register_mapping(str(mapping_path))
        except (MissingConfigurationParameterError, EOQCConfigFactoryNoDefaultConfiguration):
            # mapping has not been provided in configuration
            pass

        for resource in pkg_resources.iter_entry_points("eopf.store.mapping_folder"):
            module, _, folder = resource.module_name.rpartition(".")
            path_directory = Path(pkg_resources.resource_filename(module, folder))
            for mapping_path in path_directory.glob("*.json"):
                self.register_mapping(str(mapping_path))

    def get_mapping(self, file_path: Optional[str] = None, product_type: Optional[str] = None) -> dict[str, Any]:
        if file_path:
            recognised = file_path
            reco = self.FILENAME_RECO
        elif product_type:
            recognised = product_type
            reco = self.TYPE_RECO
        else:
            raise MissingArgumentError("Must provide either file_path or product_type.")

        for json_mapping_path in self.mapping_set:
            json_mapping_data = file_utils.load_json_file(json_mapping_path)
            json_mapping_data = EOMappingFactory.unroll_mapping(json_mapping_data)
            if self.guess_can_read(json_mapping_data, recognised, reco):
                self.LOGGER.debug(f"Found {json_mapping_path} for file {file_path} and product type {product_type}")
                return json_mapping_data
        raise MappingMissingError(f"No registered mapping compatible with : {recognised}")

    def guess_can_read(self, json_mapping_data: dict[str, Any], recognised: str, recogniton_key: str) -> bool:
        pattern = json_mapping_data.get("recognition", {}).get(recogniton_key)
        if pattern:
            return re.match(pattern, recognised) is not None
        return False

    def register_mapping(self, store_class: str) -> None:
        self.mapping_set.add(store_class)

    @staticmethod
    def unroll_mapping(json_data_in: dict[str, Any]) -> dict[str, Any]:
        """

        :param json_data_in:
        :return:
        """
        json_data_out: dict[str, Any] = dict()
        for k in json_data_in:
            if k == "data_mapping":
                json_data_out["data_mapping"] = list()
                for idx in range(len(json_data_in[k])):
                    if "unroll_vars" in json_data_in[k][idx]:
                        tmp_json_list = [json_data_in[k][idx]]
                        for variable in json_data_in[k][idx]["unroll_vars"]:
                            tmp_json_list = EOMappingFactory.copy_replace_vars_list(
                                tmp_json_list,
                                variable,
                                json_data_in[k][idx]["unroll_vars"][variable],
                            )
                        json_data_out["data_mapping"] += tmp_json_list
                    else:
                        json_data_out["data_mapping"].append(json_data_in[k][idx])
            else:
                json_data_out[k] = json_data_in[k]
        return json_data_out

    @staticmethod
    def copy_replace_vars_list(
        json_data_list: list[Dict[Any, Any]],
        var_name: str,
        var_values: list[str],
    ) -> list[dict[str, Any]]:
        json_data_list_out = []
        for mapping in json_data_list:
            for value in var_values:
                tmp_mapping = EOMappingFactory.copy_replace_var(mapping, var_name, value)
                tmp_mapping.pop("unroll_vars", "")
                json_data_list_out.append(tmp_mapping)
        return json_data_list_out

    @staticmethod
    def copy_replace_var(json_data_in: dict[str, Any], var_name: str, var_value: str) -> dict[str, Any]:
        json_data_out = copy.deepcopy(json_data_in)
        if isinstance(json_data_out, dict):
            for k in json_data_out:
                if isinstance(json_data_out[k], str):
                    if k != "source_path":
                        json_data_out[k] = json_data_out[k].replace(var_name, var_value.lower())
                    else:
                        json_data_out[k] = json_data_out[k].replace(var_name, var_value)
                else:
                    json_data_out[k] = EOMappingFactory.copy_replace_var(json_data_out[k], var_name, var_value)
        elif isinstance(json_data_out, list):
            for idx in range(len(json_data_out)):
                if isinstance(json_data_out[idx], str):
                    json_data_out[idx] = json_data_out[idx].replace(var_name, var_value.lower())
                else:
                    json_data_out[idx] = EOMappingFactory.copy_replace_var(json_data_out[idx], var_name, var_value)
        return json_data_out
