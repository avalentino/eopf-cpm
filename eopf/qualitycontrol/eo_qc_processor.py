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

"""
eo_qc_processor.py

Utilities for running EO quality-control inspections on DataTree products.

This module provides the `EOQCProcessor`, which resolves the appropriate
quality-control configuration for a product, executes all configured
inspections, builds a QC report, optionally stores it in product attributes,
and optionally writes it to disk as JSON.
"""

import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence, Union

from xarray import Dataset, DataTree

from eopf import EOLogging
from eopf.common import date_utils
from eopf.common.constants import EOCONTAINER_CATEGORY, EOPRODUCT_CATEGORY
from eopf.exceptions import InvalidProductError
from eopf.qualitycontrol.eo_qc import EOQCCheckResult
from eopf.qualitycontrol.eo_qc_config import EOQCConfig, EOQCConfigRepository


class EOQCProcessor:
    """
    Run configured EO quality-control inspections on DataTree objects.

    The processor resolves the appropriate `EOQCConfig` for each product,
    executes all configured inspections, builds a QC report, and can:

    - store the report in the product `quality` node attributes
    - write the report to a JSON file on disk

    Parameters
    ----------
    config_folders : sequence of Path or str, optional
        Configuration folders scanned for checklist and inspection JSON files.
        If omitted, the default folder configured through
        `qualitycontrol__folder` is used.
    parameters : dict[str, Any], optional
        Placeholder replacement values used when resolving inspection
        definitions.
    update_attrs : bool, default=True
        Whether to store the generated QC report in the product's
        `quality` node attributes.
    report_folder : Path or str, optional
        Folder where JSON QC reports are written. If omitted, no report
        files are written.

    Attributes
    ----------
    _qc_config_repository : EOQCConfigRepository
        Repository used to resolve checklist configurations.
    """

    def __init__(
        self,
        config_folders: Optional[Sequence[Union[Path, str]]] = None,
        parameters: Optional[dict[str, Any]] = None,
        update_attrs: bool = True,
        report_folder: Optional[Union[Path, str]] = None,
    ) -> None:
        """
        Initialize the QC processor.

        Parameters
        ----------
        config_folders : sequence of Path or str, optional
            Configuration folders scanned for checklist and inspection JSON
            files. If omitted, the default configured folder is used.
            If an empty sequence is provided, no folders are registered
            initially.
        parameters : dict[str, Any], optional
            Placeholder replacement values used when resolving inspection
            definitions.
        update_attrs : bool, default=True
            Whether to store the generated QC report in the product `quality`
            node attributes.
        report_folder : Path or str, optional
            Folder where JSON QC reports are written. If omitted, reports are
            not written to disk.

        Raises
        ------
        ValueError
            If both `update_attrs` is False and `report_folder` is None.
        """
        self._logger = EOLogging().get_logger("eopf.quality_control")
        self._qc_config_repository: EOQCConfigRepository = EOQCConfigRepository(config_folders)
        self._qc_parameters: Optional[dict[str, Any]] = parameters
        self._update_attrs: bool = update_attrs
        self._write_report: bool = report_folder is not None
        if not self._write_report and not self._update_attrs:
            raise ValueError("Neither update_attr nor write_report are activated, doing nothing !!!")
        self._report_folder: Optional[Path] = Path(report_folder) if report_folder is not None else None
        if self._write_report:
            if self._report_folder is None:
                raise ValueError("Can't write report no path given")

    @property
    def qc_config_repository(self) -> EOQCConfigRepository:
        """
        Return the EOQC configuration repository used by the processor.
        Returns
        -------
        The repository instance
        """
        return self._qc_config_repository

    def __repr__(self) -> str:
        """

        Returns
        -------
        str repr
        """
        return f"[{id(self)}]{str(self)}"

    def check(self, eo_object: DataTree, sub_path: str = "") -> DataTree:
        """
        Run quality-control checks on a DataTree product or container.

        Parameters
        ----------
        eo_object : DataTree
            Product or container to analyse.
        sub_path : str, default=""
            Internal path prefix used when writing nested reports.

        Returns
        -------
        DataTree
            The input object, optionally updated with QC report attributes.
        """
        self._logger.debug(f"Checking {eo_object.name}")
        self._logger.debug(f"In prod quality : {eo_object}")
        eo_name = eo_object.name if eo_object.name is not None else "unnamed"
        self._run_checks_on_object(eo_object)
        sub_path = sub_path + "_" if len(sub_path) != 0 else ""
        if eo_object.cpm.product_kind == EOCONTAINER_CATEGORY:
            for v in eo_object.children.values():
                if v.cpm.product_kind == EOPRODUCT_CATEGORY:
                    self._run_checks_on_object(v, sub_path + eo_name + "_")
                elif v.cpm.product_kind == EOCONTAINER_CATEGORY:
                    self.check(v, sub_path + eo_name + "_")
        self._logger.debug(f"Out prod quality : {eo_object}")
        return eo_object

    def _run_checks_on_object(self, eo_object: DataTree, sub_path: str = "") -> DataTree:
        """
        Run all configured inspections on a single EO product object.

        Parameters
        ----------
        eo_object : DataTree
            Product to analyse.
        sub_path : str, default=""
            Path prefix used when writing report files for nested products.

        Returns
        -------
        DataTree
            The analysed product, optionally updated with QC report attributes.

        Raises
        ------
        InvalidProductError
            If required product metadata is missing.
        """
        product_type = eo_object.cpm.product_type
        if not product_type:
            raise InvalidProductError(f"Missing product type in {sub_path}__{eo_object.name}")
        processing_version = eo_object.cpm.processing_version
        if not processing_version:
            raise InvalidProductError(f"Missing version in {sub_path}__{eo_object.name}")
        qc_config: EOQCConfig = self._qc_config_repository.get_config(
            product_type,
            processing_version,
            self._qc_parameters,
        )

        # Dict of qc_id:qc_results
        qc_results_dict = {}
        qc_global_status = True
        # Run check(s) of the configuration
        for qc_id, qc in qc_config.inspection_map.items():
            start_time = time.time()
            self._logger.debug(f"Running inspection : {qc_id}")
            try:
                qc_result: EOQCCheckResult = qc.check(eo_object)
                qc_results_dict[qc_id] = qc_result
                qc_global_status = qc_global_status and qc_result.status
            except Exception as e:
                self._logger.exception(f"An error occurred in {qc_id} : {e}")
                raise
            elapsed_time = time.time() - start_time
            self._logger.debug(f"Duration for {qc_id}: {elapsed_time:.2f} seconds")
        self._logger.debug(f"{eo_object.name} has EOQC status : {qc_global_status}")
        # Gen report content
        report: Mapping[str, Any] = self._build_report(eo_object, qc_results_dict, qc_global_status, qc_config)
        # If true it update the quality attribute of the product.
        if self._update_attrs:
            self._write_report_to_attrs(eo_object, report)
        # If the it write the quality control report in a .json file.
        if self._write_report:
            if self._report_folder is not None:
                self._write_report_to_file(
                    eo_object.name if eo_object.name is not None else "unnamed",
                    report,
                    sub_path=sub_path,
                )
            else:
                raise ValueError("Can't write report no path given")
        return eo_object

    @staticmethod
    def _write_report_to_attrs(eo_object: DataTree, report: Mapping[str, Any]) -> None:
        """
        Store the QC report in the product `quality` node attributes.

        Container objects are ignored because QC reports are not stored there.
        """
        if eo_object.cpm.product_kind == EOCONTAINER_CATEGORY:
            # Don't add the report in container as the PSFD spec doesn't allow it
            return
        if "quality" not in eo_object:
            eo_object["quality"] = Dataset()
        # Alway overwrite existing qc
        eo_object["quality"].attrs["qc"] = report

    def _write_report_to_file(self, product_name: str, report: Mapping[str, Any], sub_path: str = "") -> None:
        """

        This method write the quality control report in json in given location.

        Parameters
        ----------
        report(Mapping[str, Any]): report dict to write to file
        product_name (str) : Product name


        Returns
        -------
        bool
            Has the quality control report been successfully written, true is ok, false if not.
        """
        if self._report_folder is None:
            raise ValueError("Can't write report no path given")

        report_path = self._report_folder / f"QC_report_{sub_path}{product_name}.json"

        try:
            self._logger.debug(f"Writing report to {report_path}")
            with report_path.open("w") as outfile:
                json.dump(report, outfile, indent=4)
        except IOError as e:
            self._logger.error(f"An error is occurred while trying to write the QC Report : {e}")
            raise e

    def _build_report(
        self,
        eo_object: DataTree,
        qc_results_dict: dict[str, EOQCCheckResult],
        qc_global_status: bool,
        qc_config: EOQCConfig,
    ) -> Mapping[str, Any]:
        """
        Generate the quality report

        Parameters
        ----------
        eo_object : analysed eo_object
        qc_results_dict :  dict of results
        qc_global_status : global status
        qc_config : The config used

        Returns
        -------
        the report dict
        """
        report: dict[str, Any] = {
            "product_name": eo_object.name,
            "product_type": eo_object.cpm.product_type,
            "processing_version": eo_object.cpm.processing_version,
            "qc_config_version": qc_config.version,
            "qc_config_identifier": qc_config.identifier,
            "inspection_date": date_utils.get_utc_str_now(),
            "global_status": "PASSED" if qc_global_status else "FAILED",
            "inspections": {},
        }

        try:
            report.update(
                {
                    "start_datetime": eo_object.attrs["stac_discovery"]["properties"]["start_datetime"],
                    "end_datetime": eo_object.attrs["stac_discovery"]["properties"]["end_datetime"],
                    "relative_orbit": eo_object.attrs["stac_discovery"]["properties"]["sat:relative_orbit"],
                    "absolute_orbit": eo_object.attrs["stac_discovery"]["properties"]["sat:absolute_orbit"],
                },
            )
        except KeyError as e:
            self._logger.error(f"Missing attributes in product : {e}")
            raise InvalidProductError(f"Missing attributes in product {e}") from e

        for qc_id, qc_result in qc_results_dict.items():
            report["inspections"][qc_id] = asdict(qc_result)

        return report
