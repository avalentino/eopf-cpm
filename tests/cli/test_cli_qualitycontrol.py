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
import os
import traceback

import pytest
from click.testing import CliRunner

from eopf import EODataTreeStore
from eopf.cli.cli_qualitycontrol_triggers import \
    EOCLIQualityControlCheckTrigger
from eopf.common.file_utils import AnyPath


@pytest.mark.unit
def test_cli_qualitycontrol(fake_template_product, OUTPUT_DIR):
    print(fake_template_product.attrs)
    output_sub_dir = os.path.join(OUTPUT_DIR, "cli_eoqc")
    AnyPath.cast(output_sub_dir).mkdir(exist_ok=True)
    zarr_store = EODataTreeStore(url=output_sub_dir).open(mode="w")
    zarr_store.write("", fake_template_product)
    zarr_store.close()
    input_path = AnyPath.cast(output_sub_dir).ls()[0]
    runner = CliRunner()
    AnyPath.cast(output_sub_dir).mkdir(exist_ok=True)
    r = runner.invoke(EOCLIQualityControlCheckTrigger(), args=" ".join([input_path.path]))
    if r.exception is not None:
        traceback.print_exception(type(r.exception), r.exception, r.exception.__traceback__)
    assert r.exception is None
    assert r.exit_code == 0
    AnyPath.cast(output_sub_dir).rm(recursive=True)
