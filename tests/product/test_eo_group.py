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
import copy

import dask.array as da
import numpy as np
import pytest
import xarray

from eopf import EOGroup, EOVariable
from eopf.exceptions.errors import EOGroupInvalidRequestError


def group() -> EOGroup:
    group: EOGroup = EOGroup("test")
    group["var"] = EOVariable("var", data=da.random.random((1000, 1000), chunks=(100, 100)))
    group["measurements/group1"] = EOGroup(
        "measurements/group1",
        dims=("c1", "c2", "group2"),
    )
    group["group0"] = EOGroup("group0")
    group.measurements["group1"]["variable_a"] = EOVariable("variable_a")

    group["measurements/group1/group2/variable_b"] = EOVariable(
        "group2/variable_b",
        data=da.random.random((1000, 1000), chunks=(100, 100)),
    )
    group["measurements/group1"]["group2/variable_c"] = EOVariable(
        "variable_c",
        np.array([[1, 2, 3], [4, 5, 6]]),
        dims=("c1", "c2"),
    )
    group.measurements.group1.group2.assign_dims(["c1"])

    group.measurements["group3/variable_e"] = EOVariable(
        "group3/variable_e",
        attrs={"long_name": "some long name"},
    )
    group.measurements["group3/sgroup3/variable_f"] = EOVariable("group3/sgroup3/variable_f")

    group["measurements/group1/group2/variable_d"] = EOVariable(
        "measurements/group1/group2/variable_d",
        [[1, 2, 3, 4], [5, 7, 4, 8]],
    )

    group["measurements"]["group1"]["group2b"] = EOGroup()
    group.measurements["group1"]["group2b/group3"] = EOGroup(
        "group3",
    )
    group["measurements/group1/group2b/group3b"] = EOGroup()

    group.attrs["stac_discovery"] = {
        "properties": {
            "start_datetime": "2021-01-01T01:01:01",
            "end_datetime": "2021-01-01T01:01:01",
            "platform": "S2B",
            "sat:relative_orbit": 128,
            "product:timeline": "NR",
        },
    }
    return group


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_to_product(group):
    with pytest.raises(NotImplementedError):
        measurements = group["measurements"]
        measurements.to_product()


@pytest.mark.unit
def test_group_bad_parent():
    # try to set a variable as parent
    with pytest.raises(TypeError):
        _ = EOGroup("", parent=EOVariable())


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_bad_attr(group):
    with pytest.raises(AttributeError):
        group.__getattr__("short_names")

    assert group.__getattr__("_short_names") is None


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_is_not_root(group):
    assert not group.is_root


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_bad_subgroup_add(group):
    with pytest.raises(EOGroupInvalidRequestError):
        group._add_local_group("", EOGroup(""))
    with pytest.raises(EOGroupInvalidRequestError):
        group._recognize_child_group(EOGroup(""))


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_bad_subvar_add(group):
    with pytest.raises(EOGroupInvalidRequestError):
        group._add_local_variable("", EOVariable(""))
    with pytest.raises(EOGroupInvalidRequestError):
        group._recognize_child_variable(EOVariable(""))


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_does_not_contain_root_paths(group):
    # Contains with absolute path is not possible on group as it is not root
    assert ("/truc/machin" in group) is False


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_compute(group):
    assert isinstance(group["measurements/group1/group2/variable_b"].data.data, da.core.Array)
    group.compute()
    group.tree()
    assert isinstance(group["measurements/group1/group2/variable_b"].data.data, np.ndarray)


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_persist(group):
    assert isinstance(group["measurements/group1/group2/variable_b"].data.data, da.core.Array)
    print(group["measurements/group1/group2/variable_b"].data)
    print("-----------------------------------------")
    group.persist()
    print(group["measurements/group1/group2/variable_b"].data)
    assert isinstance(group["measurements/group1/group2/variable_b"].data.data, da.core.Array)


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_data(group):
    ds = group.data
    assert isinstance(ds, xarray.core.dataset.Dataset)
    print(ds)
    assert len(ds) == 1


@pytest.mark.unit
@pytest.mark.parametrize("group", [group(), copy.deepcopy(group())])
def test_group_relative_path(group):
    assert group["measurements"].relative_path == ["test"]


@pytest.mark.unit
@pytest.mark.parametrize("group", [group()])
def test_group_equal(group):
    assert group == group


@pytest.mark.unit
@pytest.mark.parametrize("group", [group()])
def test_group_datasize(group):
    assert group.datasize == 16000136
