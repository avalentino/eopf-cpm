import json
from dataclasses import asdict
from datetime import datetime
from typing import Any, Optional, Union

from eopf import EOGroup, EOLogging
from eopf.common.file_utils import AnyPath
from eopf.exceptions import InvalidProductError
from eopf.product.eo_product import EOProduct
from eopf.qualitycontrol.eo_qc import EOQCCheckResult
from eopf.qualitycontrol.eo_qc_config import EOQCConfig, EOQCConfigBuilder


class EOQCProcessor:
    """Class that orchestrate the checks on products

    Parameters
    ----------
    identifier: str
        The identifier.
    config_folder:  Optional[Union[AnyPath, str]] = "default"


    Attributes
    ----------
    qc_config: EOQCConfig
        The quality control configuration who will be executed.
    """

    def __init__(
        self,
        identifier: Optional[str] = None,
        config_folder: Optional[Union[AnyPath, str]] = "default",
        parameters: Optional[dict[str, Any]] = None,
        update_attrs: bool = True,
        report_path: Optional[Union[AnyPath, str]] = None,
        config_path: Optional[Union[AnyPath, str]] = None,
        additional_config_folders: Optional[list[Union[AnyPath, str]]] = None,
    ) -> None:
        self._identifier = identifier or str(id(self))
        self._logger = EOLogging().get_logger("eopf.quality_control")
        self._qc_config_factory: EOQCConfigBuilder = EOQCConfigBuilder(config_folder)
        if additional_config_folders is not None:
            for p in additional_config_folders:
                self._qc_config_factory.add_config_folder(p)
        self._qc_parameters: Optional[dict[str, Any]] = parameters
        self._update_attrs: bool = update_attrs
        self._write_report: bool = report_path is not None
        self._report_path: Optional[AnyPath] = AnyPath.cast(report_path) if report_path is not None else None
        if self._write_report:
            if self._report_path is None:
                raise ValueError("Can't write report no path given")
        self._fixed_qc_config: Optional[EOQCConfig] = None
        if config_path is not None:
            self._fixed_qc_config = self._qc_config_factory.load_config(config_path, self._qc_parameters)

    @property
    def identifier(self) -> Any:
        """Identifier of the processing step"""
        return self._identifier

    @property
    def qc_config_factory(self) -> EOQCConfigBuilder:
        return self._qc_config_factory

    def __str__(self) -> str:
        return f"{self.__class__.__name__}<{self.identifier}>"

    def __repr__(self) -> str:
        return f"[{id(self)}]{str(self)}"

    def check(self, eoproduct: EOProduct) -> EOProduct:
        """Execute all checks of the .

        Parameters
        ----------
        eoproduct: EOProduct
            EOProduct to check

        Returns
        -------
        EOProduct
            The controlled products. If update_attrs then the reports will be in the attrs
        """
        if not eoproduct.product_type:
            raise InvalidProductError(f"Missing product type in product {eoproduct.name}")
        qc_config = (
            self._fixed_qc_config
            if self._fixed_qc_config is not None
            else self._qc_config_factory.get_qc_config(eoproduct.product_type, self._qc_parameters)
        )

        # Dict of qc_id:qc_results
        qc_results_dict = {}
        # Run check(s) of the configuration
        for qc_id, qc in qc_config.inspection_dict.items():
            self._logger.debug(f"Running inspection {qc_id}")
            try:
                qc_result: EOQCCheckResult = qc.check(eoproduct)
                qc_results_dict[qc_id] = qc_result
            except Exception as e:
                self._logger.exception(f"An error occured in {qc_id} : {e}")
                raise e
        # If true it update the quality attribute of the product.
        if self._update_attrs:
            self._update_attributes(eoproduct, qc_results_dict)
        # If the it write the quality control report in a .json file.
        if self._write_report:
            if self._report_path is not None:
                self._write_report_to_file(eoproduct, qc_results_dict, qc_config)
            else:
                raise ValueError("Can't write report no path given")
        return eoproduct

    @staticmethod
    def _update_attributes(eoproduct: EOProduct, qc_results_dict: dict[str, EOQCCheckResult]) -> None:
        """This method update the EOProduct quality group attributes with the results of quality control.
        Parameters
        ----------
        eoproduct: EOProduct
            EOProduct to check

        """
        if "quality" not in eoproduct:
            eoproduct["quality"] = EOGroup("quality")
        if "qc" not in eoproduct.quality.attrs:
            eoproduct.quality.attrs["qc"] = {}
        for qc_id, qc_result in qc_results_dict.items():
            eoproduct.quality.attrs["qc"][qc_id] = asdict(qc_result)

    def _write_report_to_file(
        self,
        eoproduct: EOProduct,
        qc_results_dict: dict[str, EOQCCheckResult],
        qc_config: EOQCConfig,
    ) -> bool:
        """This method write the quality control report in json in given location.

        Parameters
        ----------
        eoproduct: EOProduct
            EOProduct to check

        Returns
        -------
        bool
            Has the quality control report been successfully written, true is ok, false if not.
        """
        if self._report_path is None:
            raise ValueError("Can't write report no path given")

        report_path = self._report_path / f"QC_report_{eoproduct.name}.json"
        report: dict[str, Any] = {
            "Product_name": eoproduct.name,
            "Product_type": eoproduct.product_type,
            "QC_config_version": qc_config.version,
        }
        try:
            report["Start_sensing_time"] = eoproduct.attrs["properties"]["start_datetime"]
            report["Stop_sensing_time"] = eoproduct.attrs["properties"]["end_datetime"]
        except KeyError as e:
            report["Start_sensing_time"] = ""
            report["Stop_sensing_time"] = ""
            self._logger.warning(
                f"start_datetime or end_datetime is missing in the global attributes of {eoproduct.name} due to: {e}",
            )

        try:
            report["Relative_orbit_number"] = eoproduct.attrs["properties"]["eopf:product"]["relative_orbit_number"]
        except KeyError as e:
            report["Relative_orbit_number"] = ""
            self._logger.warning(
                f"relative_orbit_number is missing in the global attributes of {eoproduct.name} due to {e}",
            )

        try:
            report["Absolute_orbit_number"] = eoproduct.attrs["absolute_orbit_number"]
        except KeyError as e:
            report["Absolute_orbit_number"] = ""
            self._logger.warning(
                f"absolute_orbit_number is missing in the global attributes of {eoproduct.name} due to: {e}",
            )

        report["Inspection_date"] = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        for qc_id, qc_result in qc_results_dict.items():
            report[qc_id] = asdict(qc_result)

        try:
            with report_path.open("w") as outfile:
                json.dump(report, outfile, indent=4)
                return True
        except IOError as e:
            self._logger.warning(f"An error is occured while trying to write the QC Report : {e}")
            raise e
