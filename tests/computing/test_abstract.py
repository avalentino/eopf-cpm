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
from typing import Any, Optional, Type
from unittest import mock

import dask
import numpy as np
import pytest
from dask import array as da
from numpy.typing import DTypeLike
from pytest_lazyfixture import lazy_fixture
from xarray.core.datatree import DataTree

from eopf import EOContainer, EOGroup
from eopf.computing import EOProcessingStep, EOProcessingUnit
from eopf.computing.abstract import AuxiliaryDataFile, DataType
from eopf.computing.breakpoint import eopf_breakpoint_decorator
from eopf.exceptions.errors import CriticalException, ExceptionWithExitCode
from eopf.product import EOProduct
from eopf.product.conveniences import init_product
from eopf.product.eo_variable import EOVariable

from ..utils import assert_is_subeocontainer


class TestAbstractProcessStep(EOProcessingStep):
    __test__ = False

    def apply(
        self,
        *inputs: np.ndarray[Any, np.dtype[Any]],
        dtype: DTypeLike = float,
        **kwargs: Any,
    ) -> np.ndarray[Any, np.dtype[Any]]: ...


class TestAbstractProcessingUnit(EOProcessingUnit):
    __test__ = False

    def run(self, inputs: dict[str, EOProduct | DataTree], **kwargs: Any) -> dict[str, EOProduct | DataTree]: ...


class TestAbstractProcessor(EOProcessingUnit):
    __test__ = False

    @eopf_breakpoint_decorator(identifier="test_abstract_processor")
    def run(
        self,
        inputs: dict[str, DataType],
        adfs: Optional[dict[str, AuxiliaryDataFile]] = None,
        **kwargs: Any,
    ) -> dict[str, DataType]:  # pragma: no cover
        output_product = init_product("")
        output_product.product_type = "FAKEONE"
        output_product.attrs["stac_discovery"]["datatake_type"] = "INS-NOBS"
        output_product.attrs["stac_discovery"]["properties"].update(
            {
                "product:type": "FAKEONE",
                "processing:version": "04.00",
                "start_datetime": "2021-01-01T01:01:01",
                "end_datetime": "2021-01-01T01:01:01",
                "platform": "S2B",
                "sat:relative_orbit": 128,
                "product:timeliness_category": "NR",
                "product:timeliness": "PT3H",
                "sat:absolute_orbit": 32936,
            },
        )
        for group in output_product.MANDATORY_FIELD:
            output_product[group] = EOGroup(group)
            output_product[group]["image/b01"] = EOVariable(
                data=dask.array.random.randint(
                    0,
                    100,
                    size=(50, 50),
                ),
            )
            output_product[group]["image/b01"].attrs["long_name"] = "truc"
            output_product[group]["image/b01"].attrs["short_name"] = "truc"
            output_product[group]["image/b01"].attrs["dtype"] = "uint16"

        multi1 = init_product("multi1")
        multi1.product_type = "FAKEONE"
        multi1.attrs["stac_discovery"]["datatake_type"] = "INS-NOBS"
        multi1.attrs["stac_discovery"]["properties"].update(
            {
                "product:type": "FAKEONE",
                "processing:version": "04.00",
                "start_datetime": "2021-01-01T01:01:01",
                "end_datetime": "2021-01-01T01:01:01",
                "platform": "S2B",
                "sat:relative_orbit": 128,
                "product:timeliness_category": "NR",
                "product:timeliness": "PT3H",
                "sat:absolute_orbit": 32936,
            },
        )
        for group in multi1.MANDATORY_FIELD:
            multi1[group] = EOGroup(group)
            multi1[group]["image/b01"] = EOVariable(
                data=dask.array.random.randint(
                    0,
                    100,
                    size=(50, 50),
                ),
            )
            multi1[group]["image/b01"].attrs["long_name"] = "truc"
            multi1[group]["image/b01"].attrs["short_name"] = "truc"
            multi1[group]["image/b01"].attrs["dtype"] = "uint16"

        multi2 = init_product("multi2")
        multi2.product_type = "FAKEONE"
        multi2.attrs["stac_discovery"]["datatake_type"] = "INS-NOBS"
        multi2.attrs["stac_discovery"]["properties"].update(
            {
                "product:type": "FAKEONE",
                "processing:version": "04.00",
                "start_datetime": "2021-01-01T01:01:01",
                "end_datetime": "2021-01-01T01:01:01",
                "platform": "S2B",
                "sat:relative_orbit": 128,
                "product:timeliness_category": "NR",
                "product:timeliness": "PT3H",
                "sat:absolute_orbit": 32936,
            },
        )
        for group in multi2.MANDATORY_FIELD:
            multi2[group] = EOGroup(group)
            multi2[group]["image/b01"] = EOVariable(
                data=dask.array.random.randint(
                    0,
                    100,
                    size=(50, 50),
                ),
            )
            multi2[group]["image/b01"].attrs["long_name"] = "truc"
            multi2[group]["image/b01"].attrs["short_name"] = "truc"
            multi2[group]["image/b01"].attrs["dtype"] = "uint16"

        for i in inputs:
            if isinstance(inputs[i], (EOProduct, EOContainer)):
                return {"out": output_product, "multi1": multi1, "multi2": multi2}
            else:
                output_product["measurements/image"] = da.zeros_like((100, 100))
                return {
                    "out": output_product.to_datatree(),
                    "multi1": multi1.to_datatree(),
                    "multi2": multi2.to_datatree(),
                }

    def get_mandatory_input_list(self, **kwargs: Any) -> list[str]:
        return []


class TestAbstractContainerProcessor(EOProcessingUnit):
    __test__ = False

    @eopf_breakpoint_decorator(identifier="test_abstract_container_processor")
    def run(
        self,
        inputs: dict[str, DataType],
        adfs: Optional[dict[str, AuxiliaryDataFile]] = None,
        **kwargs: Any,
    ) -> dict[str, DataType]:  # pragma: no cover
        output_product = init_product("product_name")
        output_product.product_type = "FAKEONE"
        output_product.attrs["stac_discovery"]["datatake_type"] = "INS-NOBS"
        output_product.attrs["stac_discovery"]["properties"].update(
            {
                "product:type": "FAKEONE",
                "processing:version": "04.00",
                "start_datetime": "2021-01-01T01:01:01",
                "end_datetime": "2021-01-01T01:01:01",
                "platform": "S2B",
                "sat:relative_orbit": 128,
                "product:timeliness_category": "NR",
                "product:timeliness": "PT3H",
                "sat:absolute_orbit": 32936,
            },
        )
        for group in output_product.MANDATORY_FIELD:
            output_product[group] = EOGroup(group)
            output_product[group]["image/b01"] = EOVariable(
                data=dask.array.random.randint(
                    0,
                    100,
                    size=(50, 50),
                ),
            )
            output_product[group]["image/b01"].attrs["long_name"] = "truc"
            output_product[group]["image/b01"].attrs["short_name"] = "truc"
            output_product[group]["image/b01"].attrs["dtype"] = "uint16"
        return {"out": EOContainer.create_from_products("test", [output_product])}

    def get_mandatory_input_list(self, **kwargs: Any) -> list[str]:
        return []


class TestAbstractBlockProcessingStep(EOProcessingStep):
    __test__ = False

    def apply(self, *inputs: np.ndarray[Any, np.dtype[Any]], **kwargs: Any) -> np.ndarray[Any, np.dtype[Any]]: ...


class TestAbstractOverlapProcessingStep(EOProcessingStep):
    __test__ = False

    def apply(self, *inputs: np.ndarray[Any, np.dtype[Any]], **kwargs: Any) -> np.ndarray[Any, np.dtype[Any]]: ...


class TestAbstractErrorProcessor(EOProcessingUnit):
    __test__ = False

    def run(
        self,
        inputs: dict[str, DataType],
        adfs: Optional[dict[str, AuxiliaryDataFile]] = None,
        **kwargs: Any,
    ) -> dict[str, DataType]:  # pragma: no cover
        raise ExceptionWithExitCode("test", exit_code=kwargs.get("exit_code", 30))


class TestAbstractCriticalErrorProcessor(EOProcessingUnit):
    __test__ = False

    def run(
        self,
        inputs: dict[str, DataType],
        adfs: Optional[dict[str, AuxiliaryDataFile]] = None,
        **kwargs: Any,
    ) -> dict[str, DataType]:  # pragma: no cover
        raise CriticalException("test", exit_code=50)


@pytest.fixture
def variable_paths():
    return [
        "measurements/images/oa10_radiance",
        "measurements/images/oa4_radiance",
        "measurements/images/oa1_radiance",
        "measurements/images/oa2_reflectance",
        "condition/missing_value",
        "condition/radiometry/mm",
    ]


@pytest.fixture
def fake_product(variable_paths):
    product = EOProduct("fake_quality_product")
    for path in variable_paths:
        product[path] = EOVariable(path, data=np.array([15]))
    return product


@pytest.fixture
def output_expected_product(variable_paths):
    product = EOProduct("expected_product")
    product["/measurements/variable"] = EOVariable("variable", np.array([15]) * len(variable_paths))
    return product


@pytest.fixture
def valide_output_expected_product(variable_paths):
    product = init_product("expected_product")
    product.product_type = "FAKEONE"
    product["/measurements/variable"] = EOVariable("variable", np.array([15]) * len(variable_paths))
    product.attrs["stac_discovery"]["properties"].update(
        {
            "product:type": "FAKEONE",
            "processing:version": "04.00",
            "start_datetime": "2021-01-01T01:01:01",
            "end_datetime": "2021-01-01T01:01:01",
            "platform": "S2B",
            "sat:relative_orbit": 128,
            "product:timeliness_category": "NR",
            "product:timeliness": "PT3H",
            "sat:absolute_orbit": 32936,
        },
    )
    for group in product.MANDATORY_FIELD:
        product[group] = EOGroup(group)
        product[group]["image/b01"] = EOVariable(
            data=dask.array.random.randint(
                0,
                100,
                size=(50, 50),
            ),
        )
        product[group]["image/b01"].attrs["long_name"] = "truc"
        product[group]["image/b01"].attrs["short_name"] = "truc"
        product[group]["image/b01"].attrs["dtype"] = "uint16"
    return product


@pytest.mark.unit
@pytest.mark.parametrize(
    "dasks_arrays, processing_step_type, kwargs, expected_id",
    [
        (
            [da.asarray(np.array([1])) for _ in range(10)],
            TestAbstractProcessStep,
            {},
            "identifier",
        ),
        (
            [da.asarray(np.array([1])) for _ in range(10)],
            TestAbstractBlockProcessingStep,
            {},
            "identifier",
        ),
        (
            [da.asarray(np.array([1])) for _ in range(10)],
            TestAbstractOverlapProcessingStep,
            {},
            "identifier",
        ),
    ],
)
def test_abstract_processing_step(
    dasks_arrays: da.Array,
    processing_step_type: Type[EOProcessingStep],
    kwargs,
    expected_id,
):
    processing_step = processing_step_type("identifier")
    assert processing_step.identifier == expected_id
    with mock.patch(f"{processing_step.__class__.__module__}.{processing_step.__class__.__name__}.apply") as mock_apply:
        processing_step.apply(*dasks_arrays, **kwargs)
    mock_apply.assert_called_once_with(*dasks_arrays, **kwargs)
    assert all(isinstance(i, da.Array) for i in mock_apply.call_args.args)
    assert kwargs == mock_apply.call_args.kwargs


@pytest.mark.unit
@pytest.mark.parametrize(
    "dasks_arrays, processing_step_type, kwargs, expected_id",
    [
        (
            [da.asarray(np.array([1])) for _ in range(10)],
            TestAbstractBlockProcessingStep,
            {},
            "identifier",
        ),
        (
            [da.asarray(np.array([1])) for _ in range(10)],
            TestAbstractOverlapProcessingStep,
            {},
            "identifier",
        ),
    ],
)
def test_maps_processing_step(
    dasks_arrays: da.Array,
    processing_step_type: Type[EOProcessingStep],
    kwargs,
    expected_id,
):
    processing_step = processing_step_type("identifier")
    assert processing_step.identifier == expected_id
    with mock.patch(f"{processing_step.__class__.__module__}.{processing_step.__class__.__name__}.apply") as mock_func:
        mock_func.side_effect = lambda *x: sum(x)
        ret_val = da.map_blocks(
            processing_step.apply,
            *dasks_arrays,
            dtype=float,
            meta=np.array((), dtype=float),
            **kwargs,
        ).compute()
    assert isinstance(ret_val, np.ndarray)
    assert all(isinstance(i, np.ndarray) for i in mock_func.call_args.args)
    assert kwargs == mock_func.call_args.kwargs


@pytest.mark.unit
@pytest.mark.parametrize(
    "product, kwargs, processing_unit_type, expected_id",
    [
        (
            lazy_fixture("fake_quality_product"),
            {
                "variables_paths": [
                    "measurements/images/oa10_radiance",
                    "measurements/images/oa4_radiance",
                    "measurements/images/oa1_radiance",
                    "measurements/images/oa2_reflectance",
                    "condition/missing_value",
                    "condition/radiometry/mm",
                ],
                "dest_path": "/measurements/variable",
            },
            TestAbstractProcessingUnit,
            "identifier",
        ),
    ],
)
def test_abstract_processing_unit(product, kwargs, processing_unit_type: Type[EOProcessingUnit], expected_id):
    processing_unit = processing_unit_type("identifier")
    assert str(processing_unit) == f"{processing_unit.__class__.__name__}<{processing_unit.identifier}>"
    assert (
        repr(processing_unit)
        == f"[{id(processing_unit)}]{processing_unit.__class__.__name__}<{processing_unit.identifier}>"
    )
    assert processing_unit.identifier == expected_id
    with mock.patch(f"{processing_unit.__class__.__module__}.{processing_unit.__class__.__name__}.run") as mock_run:
        processing_unit.run({"in": product}, **kwargs)
    mock_run.assert_called_once_with({"in": product}, **kwargs)
    assert all(
        (isinstance(p, dict) and all((isinstance(i, EOProduct) for i in p.values()))) for p in mock_run.call_args.args
    )
    assert kwargs == mock_run.call_args.kwargs


@pytest.mark.unit
@pytest.mark.parametrize(
    "product, kwargs, processing_unit_type, expected_product, expected_id",
    [
        (
            lazy_fixture("fake_quality_product"),
            {
                "variables_paths": [
                    "measurements/images/oa10_radiance",
                    "measurements/images/oa4_radiance",
                    "measurements/images/oa1_radiance",
                    "measurements/images/oa2_reflectance",
                    "condition/missing_value",
                    "condition/radiometry/mm",
                ],
                "dest_path": "/measurements/variable",
            },
            TestAbstractProcessor,
            lazy_fixture("valide_output_expected_product"),
            "identifier",
        ),
    ],
)
def test_abstract_processor(
    product,
    kwargs,
    processing_unit_type: Type[EOProcessingUnit],
    expected_product,
    expected_id,
):
    processing_unit = processing_unit_type("identifier")
    print(str(processing_unit))
    print(f"{processing_unit.__class__.__name__}<{processing_unit.identifier}>")
    assert str(processing_unit) == f"{processing_unit.__class__.__name__}<{processing_unit.identifier}>"
    assert (
        repr(processing_unit)
        == f"[{id(processing_unit)}]{processing_unit.__class__.__name__}<{processing_unit.identifier}>"
    )

    assert processing_unit.identifier == expected_id
    with (
        mock.patch(
            f"{processing_unit.__class__.__module__}.{processing_unit.__class__.__name__}.run",
            return_value={"out": expected_product},
        ) as mock_run,
    ):
        p = processing_unit.run_validating({"in": product}, **kwargs)
    mock_run.assert_called_once_with({"in": product}, **kwargs)
    print(mock_run.call_args.args)
    assert all(
        (isinstance(p, dict) and all((isinstance(i, EOProduct) for i in p.values()))) for p in mock_run.call_args.args
    )
    assert kwargs == mock_run.call_args.kwargs
    all(assert_is_subeocontainer(i, expected_product) for i in p.values())
    all(assert_is_subeocontainer(expected_product, i) for i in p.values())


@pytest.mark.unit
def test_tasktable_description():
    modes = TestAbstractProcessor.get_available_modes()
    assert len(modes) != 0
    default = TestAbstractProcessor.get_default_mode()
    tasktable = TestAbstractProcessor.get_tasktable_description(default)
    assert len(tasktable) != 0
