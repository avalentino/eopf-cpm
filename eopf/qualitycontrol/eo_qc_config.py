import glob
import json
import os
from collections import defaultdict, namedtuple
from collections.abc import MutableMapping
from typing import Iterator, Optional

from eopf.common import file_utils
from eopf.common.file_utils import AnyPath
from eopf.config.config import EOConfiguration
from eopf.exceptions import (
    EOQCConfigFactoryAlreadyDefaultConfiguration,
    EOQCConfigFactoryNoDefaultConfiguration,
)
from eopf.qualitycontrol.eo_qc import (
    EOQC,
    EOQCFormula,
    EOQCProcessingUnitRunner,
    EOQCValidRange,
)


EOQCConfig = namedtuple("EOQCConfig", ["identifier", "product_type", "version", "inspection_list"])


class EOQCConfigFactory:
    """Quality control configuration factory. It contain one or multiple quality control configuration.

    Attributes
    ----------
    _configs: list[EOQCConfig]
        The list of quality control configuration.
    """
    quality_type = defaultdict(
        lambda: EOQCProcessingUnitRunner,
        formulas=EOQCFormula,
        valid_ranges=EOQCValidRange,
    )

    def __init__(self, config_folder: Optional[AnyPath]) -> None:
        self._configs: dict[str, EOQCConfig] = {}
        self._inspections: dict[str, EOQC] = {}
        qc_base_folder = AnyPath.cast(glob.glob(f"{EOConfiguration().qualitycontrol__folder}")) if config_folder is None else config_folder
        self._qc_config_folder = qc_base_folder / "configs"
        if not self._qc_config_folder.exists() or not self._qc_config_folder.isdir():
            raise ValueError(f"No configs folder found under {qc_base_folder}")
        self._qc_inspection_folder = qc_base_folder / "inspections"
        if not self._qc_inspection_folder.exists() or not self._qc_inspection_folder.isdir():
            raise ValueError(f"No inspections folder found under {qc_base_folder}")


    def get_qc_configs(self, product_type: str) -> EOQCConfig:
        """Get all the quality control configuration for a specific product type.

        Parameters
        ----------
        product_type: str
            The product type.

        Returns
        -------
        list[EOQCConfig]
            The list of quality control configuration for the parameter product type.
        """
        if product_type in self._configs:
            return self._configs[product_type]
        else:
            return self._load_config(product_type)

    def _load_config(self,product_type: str) -> EOQCConfig:


    def get_config_by_id(self, identifier: str) -> EOQCConfig:
        """Get a quality control configuration with the id.

        Parameters
        ----------
        id: str
            The product id.

        Returns
        -------
        EOQCConfig
            The quality control configuration matching the id parameter.
        """
        return self._configs[identifier]
