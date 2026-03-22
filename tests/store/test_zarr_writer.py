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
import uuid
from pathlib import Path
from typing import Any

import pytest

from eopf.common.file_utils import AnyPath
from eopf.store.xarray_zarr_reader import EOXarrayDataTreeZarrReader
from eopf.store.xarray_zarr_writer import EOXarrayDataTreeZarrWriter


@pytest.mark.unit
def test_zarr_write(OUTPUT_DIR, fake_quality_datatree):
    output_file = Path(OUTPUT_DIR) / "olci_zarr_test_output.zarr"

    EOXarrayDataTreeZarrWriter().write(dtree=fake_quality_datatree, filename_or_obj=output_file)


@pytest.mark.unit
@pytest.mark.real_s3
def test_zarr_write_s3(OUTPUT_DIR, fake_quality_datatree, s3_output_test_data, s3_output_config_real):
    protocol, base_path = s3_output_test_data
    output_file = f"{protocol}://{base_path}/{str(uuid.uuid4())}/olci_zarr_test_output.zarr"

    EOXarrayDataTreeZarrWriter().write(
        dtree=fake_quality_datatree,
        filename_or_obj=output_file,
        storage_options=s3_output_config_real,
    )

    AnyPath(output_file, **s3_output_config_real).rm(recursive=True)


@pytest.mark.real_s3
@pytest.mark.unit
def test_write_real_s3(
    dask_context,
    s3_test_data: tuple[str | None, str],
    s3_output_test_data: tuple[str | None, str],
    s3_config_real: dict[str, Any],
    s3_output_config_real: dict[str, Any],
) -> None:
    in_protocol, in_base_path = s3_test_data
    out_protocol, out_base_path = s3_output_test_data

    if in_protocol is None:
        raise RuntimeError("S3_TEST_DATA_FOLDER must include a protocol")
    if out_protocol is None:
        raise RuntimeError("S3_OUTPUT_TEST_DATA_FOLDER must include a protocol")

    w_path = f"{out_protocol}://{out_base_path}/{uuid.uuid4()}"
    out_path = AnyPath(w_path, **s3_output_config_real)

    try:
        in_path = f"{in_protocol}://{in_base_path}/olci_zarr_test.zarr"
        assert AnyPath(in_path, **s3_config_real).exists()

        eop = EOXarrayDataTreeZarrReader().open_datatree(
            in_path,
            storage_options=s3_config_real,
        )

        out_path.mkdir(exist_ok=True)
        out_filename = f"{w_path}/olci_zarr_test_cpy.zarr"

        EOXarrayDataTreeZarrWriter().write(
            eop,
            out_filename,
            storage_options=s3_output_config_real,
            encoding={},
        )

        assert (out_path / "olci_zarr_test_cpy.zarr").exists() is True
    finally:
        if out_path.exists():
            out_path.rm(recursive=True)
