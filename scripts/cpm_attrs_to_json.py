#!/usr/bin/env python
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
EOSafeStore attributes metadata to json
=======================================

usage:

s3cmd get --recursive --continue s3://cpm-input/cpm /data/cpm-input/
git checkout --track origin/main
./scripts/cpm_attrs_to_json.py
git checkout --track origin/feat/my_feature_name
./scripts/cpm_attrs_to_json.py
diff -U2 tmp/main tmp/feat
"""

import json
import pathlib
import sys

import eopf.store.datatree_safe
from eopf.common.file_utils import make_absolute_path
import numpy as np


# https://stackoverflow.com/a/49677241
class NumpyEncoder(json.JSONEncoder):
    """Special json encoder for numpy types"""

    def default(self, obj):  # pylint: disable=arguments-renamed
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return json.JSONEncoder.default(self, obj)


def valid(path: pathlib.Path) -> bool:
    """validate path, skip zip archives and treat command line arguments as filters, if any"""
    return path.suffix != ".zip" and (len(args) < 1 or any(part in str(path) for part in args))


DIR_MAIN_JSON = pathlib.Path("tmp/main")
DIR_FEAT_JSON = pathlib.Path("tmp/feat")
DIR_CPM_INPUT = pathlib.Path("/data/cpm-input/cpm")
args = sys.argv[1:]

with open(".git/HEAD", encoding="utf-8") as fp:
    current_branch = fp.read()

if current_branch.strip().split("/")[-1] == "main":
    destination = DIR_MAIN_JSON
else:
    destination = DIR_FEAT_JSON

if not destination.exists():
    destination.mkdir(parents=True, exist_ok=True)

for path in DIR_CPM_INPUT.glob("s*/S*.S*"):  # s0[1-3]/S[1-3]*.S{AFE,EN3}
    if not valid(path):
        continue  # skip zip archives
    print(f"Loading '{path}' EOSafeStore attributes metadata")
    eops = eopf.store.datatree_safe.EODataTreeSafeReader(
        str(make_absolute_path(path)),
    ).load(metadata_only=True)
    file = destination.joinpath(f"{path.stem}.json")
    with open(file, "tw", encoding="utf-8") as fp:
        # indent + sort_keys allow to compare files
        json.dump(eops.attrs, fp, indent=1, sort_keys=True, cls=NumpyEncoder)

print("Done, you can now compare with: diff -U2 tmp/main tmp/feat")
