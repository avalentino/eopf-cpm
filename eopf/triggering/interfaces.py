#
# Copyright 2026 CS - SOPRA STERIA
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
interfaces.py


dataclasses interfaces between parsers and runner

"""

import enum
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Self, Sequence

from eopf.common.functions_utils import AllowedMultiplicity


class PathType(enum.Enum):
    File = "file"
    Folder = "folder"
    Regex = "regex"


@dataclass
class EOBreakPointParserResult:
    """
    Breakpoints descriptions
    """

    ids: list[str]
    all: bool
    beakpoint_params: dict[str, Any] = field(default_factory=dict)
    folder: Optional[str] = None

    def make_absolute(self, reference: Optional[Path] = None) -> Self:
        from eopf.common.file_utils import (  # pylint: disable=import-outside-toplevel
            is_local_path,
            local_url_to_path,
            make_absolute_path,
        )

        if self.folder is not None and is_local_path(self.folder):
            self.folder = str(make_absolute_path(local_url_to_path(self.folder), reference))
        return self


@dataclass
class EOExternalModuleImportParserResult:
    """
    External module dataclass
    """

    name: str
    star_import: bool = False
    alias: Optional[str] = None
    folder: Optional[Path] = None

    def make_absolute(self, reference: Optional[Path] = None) -> Self:
        from eopf.common.file_utils import make_absolute_path  # pylint: disable=import-outside-toplevel

        if self.folder is not None:
            self.folder = make_absolute_path(self.folder, reference)
        return self


@dataclass
class EOOutputProductParserResult:
    """
    Output product dataclass
    """

    id: str
    path: str
    path_type: PathType
    apply_eoqc: bool
    engine: str | None = None
    writer_params: dict[str, Any] = field(default_factory=dict)
    reopen_params: dict[str, Any] | None = None

    def make_absolute(self, reference: Optional[Path] = None) -> Self:
        from eopf.common.file_utils import (  # pylint: disable=import-outside-toplevel
            is_local_path,
            local_url_to_path,
            make_absolute_path,
        )

        if self.path is not None and is_local_path(self.path):
            self.path = str(make_absolute_path(local_url_to_path(self.path), reference))
        return self


@dataclass
class EOInputProductParserResult:
    """
    Input product dataclass
    """

    id: str
    path: str
    path_type: PathType
    engine: str | None
    reader_params: dict[str, Any]
    regex: str | None = None
    multiplicity: AllowedMultiplicity | int | None = None

    def make_absolute(self, reference: Optional[Path] = None) -> Self:
        from eopf.common.file_utils import (  # pylint: disable=import-outside-toplevel
            is_local_path,
            local_url_to_path,
            make_absolute_path,
        )

        if self.path is not None and is_local_path(self.path):
            self.path = str(make_absolute_path(local_url_to_path(self.path), reference))
        return self


@dataclass
class EOADFStoreParserResult:
    """
    Adf description
    """

    id: str
    path: str
    adf_params: dict[str, Any]

    def make_absolute(self, reference: Optional[Path] = None) -> Self:
        from eopf.common.file_utils import (  # pylint: disable=import-outside-toplevel
            is_local_path,
            local_url_to_path,
            make_absolute_path,
        )

        if self.path is not None and is_local_path(self.path):
            self.path = str(make_absolute_path(local_url_to_path(self.path), reference))
        return self


@dataclass
class EOIOParserResult:
    """Resolved workflow input, output, and ADF store configuration."""

    output_products: dict[str, EOOutputProductParserResult]
    input_products: dict[str, EOInputProductParserResult]
    adfs: dict[str, EOADFStoreParserResult]

    def make_absolute(self, reference: Optional[Path] = None) -> Self:
        """Resolve all local paths against an optional reference path."""
        for output in self.output_products.values():
            output.make_absolute(reference)
        for input_ in self.input_products.values():
            input_.make_absolute(reference)
        for adf in self.adfs.values():
            adf.make_absolute(reference)
        return self


@dataclass
class EOQCTriggeringConf:
    """Quality-control configuration attached to a triggered workflow."""

    config_folders: Sequence[Path | str] | None = None
    parameters: dict[str, Any] | None = None
    update_attrs: bool = True
    report_folder: str | None = None

    def make_absolute(self, reference: Optional[Path] = None) -> Self:
        """Resolve local quality-control paths against an optional reference path."""
        from eopf.common.file_utils import (  # pylint: disable=import-outside-toplevel
            is_local_path,
            local_url_to_path,
            make_absolute_path,
        )

        if self.report_folder is not None and is_local_path(self.report_folder):
            self.report_folder = str(make_absolute_path(local_url_to_path(self.report_folder), reference))
        if self.config_folders is not None:
            resolver_config = []
            for f in self.config_folders:
                resolver_config.append(make_absolute_path(f, reference))
            self.config_folders = resolver_config
        return self
