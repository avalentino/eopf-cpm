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
import gc
from time import sleep
from typing import Any, Optional, Type, cast
from unittest import mock

import dask
import numpy as np
import pytest
from dask import array as da
from dask_image.ndfilters import gaussian_filter, sobel
from dask_image.ndinterp import rotate
from dask_image.ndmorph import binary_opening
from numpy.fft import fft2
from numpy.typing import DTypeLike
from pytest_lazyfixture import lazy_fixture
from scipy.ndimage import median_filter
from xarray.core.datatree import DataTree

from eopf import EOConfiguration, EOContainer, EOGroup, EOLogging
from eopf.common import history_utils
from eopf.common.file_utils import AnyPath
from eopf.computing import EOProcessingStep, EOProcessingUnit
from eopf.computing.abstract import (
    AuxiliaryDataFile,
    DataType,
    MappingAuxiliary,
    MappingDataType,
)
from eopf.computing.breakpoint import eopf_breakpoint_decorator
from eopf.exceptions.errors import CriticalException, ExceptionWithExitCode
from eopf.product import EOProduct
from eopf.product.conveniences import init_product
from eopf.product.eo_validation import ValidationMode
from eopf.product.eo_variable import EOVariable

from ..data_retrieval import S3_CONFIG_REAL, S3_TEST_DATA_PATH, S3_TEST_DATA_PROTOCOL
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
    PROCESSOR_NAME = "TestAbstractProcessor"

    @eopf_breakpoint_decorator(identifier="test_abstract_processor")
    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[dict[str, AuxiliaryDataFile]] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:  # pragma: no cover
        shouldbehere = EOConfiguration()["shouldbehere"]
        if not shouldbehere:
            raise KeyError("Conf shouldbehere is not here")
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

        # output_product["measurements/image/x"] = EOVariable(
        #     name="x",
        #     data=da.arange(0, kwargs.get("size_x", 500), chunks=kwargs.get("chunk_x", 125)),
        #     dims=("x",),
        # )
        # output_product["measurements/image/x"].attrs["long_name"] = "truc"
        # output_product["measurements/image/x"].attrs["short_name"] = "truc"
        # output_product["measurements/image/x"].attrs["dtype"] = "uint16"
        # output_product["measurements/image/y"] = EOVariable(
        #     name="y",
        #     data=da.arange(0, kwargs.get("size_y", 500), chunks=kwargs.get("chunk_y", 125)),
        #     dims=("y",),
        # )
        # output_product["measurements/image/y"].attrs["long_name"] = "truc"
        # output_product["measurements/image/y"].attrs["short_name"] = "truc"
        # output_product["measurements/image/y"].attrs["dtype"] = "uint16"
        for n in range(kwargs.get("nb_var", 12)):
            output_product[f"measurements/image/b{n}"] = EOVariable(
                name=f"b{n}",
                data=da.random.randint(
                    kwargs.get("min_value", 0),
                    kwargs.get("max_value", 100),
                    size=(kwargs.get("size_x", 500), kwargs.get("size_y", 500)),
                    chunks=(kwargs.get("chunk_x", 125), kwargs.get("chunk_y", 125)),
                ),
                dims=("x", "y"),
            ).assign_coords(
                x=da.arange(0, kwargs.get("size_x", 500), chunks=kwargs.get("chunk_x", 125)),
                y=da.arange(0, kwargs.get("size_y", 500), chunks=kwargs.get("chunk_y", 125)),
            )
            output_product[f"measurements/image/b{n}"].attrs["long_name"] = "truc"
            output_product[f"measurements/image/b{n}"].attrs["short_name"] = "truc"
            output_product[f"measurements/image/b{n}"].attrs["dtype"] = "uint16"

        multi1 = init_product("multi1")
        multi1.product_type = "FAKEONE"
        multi1.attrs["stac_discovery"]["datatake_type"] = "INS-NOBS"
        multi1.attrs["stac_discovery"]["properties"].update(
            {
                "product:type": "FAKEONE",
                "processing:version": "04.00",
                "start_datetime": "2021-01-01T01:01:02",
                "end_datetime": "2021-01-01T01:01:01",
                "platform": "S2B",
                "sat:relative_orbit": 128,
                "product:timeliness_category": "NR",
                "product:timeliness": "PT3H",
                "sat:absolute_orbit": 32936,
            },
        )

        for n in range(kwargs.get("nb_var_1", 1)):
            multi1[f"measurements/image/b{n}"] = EOVariable(
                name=f"b{n}",
                data=da.random.randint(
                    kwargs.get("min_value", 0),
                    kwargs.get("max_value", 100),
                    size=(kwargs.get("size_x", 500), kwargs.get("size_y", 500)),
                    chunks=(kwargs.get("chunk_x", 125), kwargs.get("chunk_y", 125)),
                ),
                dims=("x", "y"),
            ).assign_coords(
                x=da.arange(0, kwargs.get("size_x", 500), chunks=kwargs.get("chunk_x", 125)),
                y=da.arange(0, kwargs.get("size_y", 500), chunks=kwargs.get("chunk_y", 125)),
            )
            multi1[f"measurements/image/b{n}"].attrs["long_name"] = "truc"
            multi1[f"measurements/image/b{n}"].attrs["short_name"] = "truc"
            multi1[f"measurements/image/b{n}"].attrs["dtype"] = "uint16"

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

        for n in range(kwargs.get("nb_var_1", 1)):
            multi2[f"measurements/image/b{n}"] = EOVariable(
                name=f"b{n}",
                data=da.random.randint(
                    kwargs.get("min_value", 0),
                    kwargs.get("max_value", 100),
                    size=(kwargs.get("size_x", 500), kwargs.get("size_y", 500)),
                    chunks=(kwargs.get("chunk_x", 125), kwargs.get("chunk_y", 125)),
                ),
                dims=("x", "y"),
            ).assign_coords(
                x=da.arange(0, kwargs.get("size_x", 500), chunks=kwargs.get("chunk_x", 125)),
                y=da.arange(0, kwargs.get("size_y", 500), chunks=kwargs.get("chunk_y", 125)),
            )
            multi2[f"measurements/image/b{n}"].attrs["long_name"] = "truc"
            multi2[f"measurements/image/b{n}"].attrs["short_name"] = "truc"
            multi2[f"measurements/image/b{n}"].attrs["dtype"] = "uint16"

        if len(inputs) == 0:
            return {"out": output_product, "multi1": multi1, "multi2": multi2}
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
        return {}

    @classmethod
    def get_mandatory_input_list(cls, mode: Optional[str] = None, **kwargs: Any) -> list[str]:
        return []


class TestHeavyProcessingProcessor(EOProcessingUnit):
    __test__ = False

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> dict[str, DataType]:  # pragma: no cover
        input = cast(EOProduct, inputs["in"])
        output = init_product("output")
        for va in cast(EOGroup, input["measurements/image"]).variables:

            if not va[0].startswith("b"):
                continue
            smoothed = gaussian_filter(va[1].data.data.astype(np.float32), sigma=1)

            # Step 2: Mask Computation (Thresholding)
            def compute_mask(block, threshold=75):
                """Creates a binary mask where pixel intensity > threshold"""
                return (block > threshold).astype(np.uint8) * 255  # Convert to binary mask (0 or 255)

            mask = smoothed.map_blocks(compute_mask, dtype=np.uint8)

            # Step 3: Binary Opening on the Mask (Morphological Operation)
            # Binary opening is applied to remove small white noise
            opened_mask = binary_opening(mask, structure=np.ones((3, 3)))

            # Step 4: Affine Transformation using dask-image (Rotation and Scaling)
            def affine_transform_block(block, angle=30, scale=1.2):
                """Applies affine transformation (rotation + scaling)."""
                return rotate(block, angle=angle, reshape=False, mode="nearest")

            transformed_smoothed = affine_transform_block(smoothed)

            # Step 5: Edge Detection using dask-image (Sobel Filter)
            edges = sobel(transformed_smoothed)

            # Step 6: Fourier Transform (FFT)
            def compute_fft(block):
                return np.abs(fft2(block))  # Compute magnitude spectrum

            fft_magnitude = transformed_smoothed.map_blocks(compute_fft, dtype=np.float32)

            # Step 7: Denoising with Median Filter
            def median_denoise(block):
                return median_filter(block, size=3)

            denoised = transformed_smoothed.map_blocks(median_denoise, dtype=np.float32)

            # Normalize function
            def normalize(block):
                return ((block - block.min()) / (block.max() - block.min()) * 255).astype(np.uint8)

            # Normalize all processed outputs

            edges = edges.map_blocks(normalize, dtype=np.uint8)
            # fft_magnitude = fft_magnitude.map_blocks(normalize, dtype=np.uint8)
            denoised = denoised.map_blocks(normalize, dtype=np.uint8)
            print(va[1].data.coords)
            output[f"measurements/image/edges/{va[0]}"] = EOVariable(
                f"edges_{va[0]}",
                data=edges,
                dims=("x", "y"),
            ).assign_coords(va[1].data.coords)
            output[f"measurements/image/edges/{va[0]}"].attrs["long_name"] = "truc"
            output[f"measurements/image/edges/{va[0]}"].attrs["short_name"] = "truc"
            output[f"measurements/image/edges/{va[0]}"].attrs["dtype"] = "uint16"
            output[f"measurements/image/fft/{va[0]}"] = EOVariable(
                f"fft_{va[0]}",
                data=fft_magnitude,
                dims=("x", "y"),
            ).assign_coords(va[1].data.coords)
            output[f"measurements/image/fft/{va[0]}"].attrs["long_name"] = "truc"
            output[f"measurements/image/fft/{va[0]}"].attrs["short_name"] = "truc"
            output[f"measurements/image/fft/{va[0]}"].attrs["dtype"] = "uint16"
            output[f"measurements/image/denoised/{va[0]}"] = EOVariable(
                f"{va[0]}",
                data=denoised,
                dims=("x", "y"),
            ).assign_coords(va[1].data.coords)
            output[f"measurements/image/denoised/{va[0]}"].attrs["long_name"] = "truc"
            output[f"measurements/image/denoised/{va[0]}"].attrs["short_name"] = "truc"
            output[f"measurements/image/denoised/{va[0]}"].attrs["dtype"] = "uint16"
            output[f"conditions/mask/{va[0]}"] = EOVariable(
                f"mask_{va[0]}",
                data=opened_mask,
                dims=("x", "y"),
            ).assign_coords(va[1].data.coords)
            output[f"conditions/mask/{va[0]}"].attrs["long_name"] = "truc"
            output[f"conditions/mask/{va[0]}"].attrs["short_name"] = "truc"
            output[f"conditions/mask/{va[0]}"].attrs["dtype"] = "uint16"

            gc.collect()
            output.attrs = input.attrs

        return {"out": output}

    @classmethod
    def get_mandatory_input_list(cls, mode: Optional[str] = None, **kwargs: Any) -> list[str]:
        return ["in"]


class TestSleepProcessingProcessor(EOProcessingUnit):
    __test__ = False

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:  # pragma: no cover
        logger = EOLogging().get_logger("eopf.testsleeppro")
        logger.info("Start sleep")
        sleep(kwargs.get("time", 120))
        logger.info("End sleep")
        sleep(12)
        return inputs

    @classmethod
    def get_mandatory_input_list(cls, mode: Optional[str] = None, **kwargs: Any) -> list[str]:
        return ["in"]


class TestAbstractContainerProcessor(EOProcessingUnit):
    __test__ = False

    @eopf_breakpoint_decorator(identifier="test_abstract_container_processor")
    def run(
        self,
        inputs: dict[str, DataType],
        adfs: Optional[dict[str, AuxiliaryDataFile]] = None,
        mode: Optional[str] = None,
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
        return {"out": EOContainer.create_from_products("test", [output_product], container_type="FAKEONEC")}

    @classmethod
    def get_mandatory_input_list(cls, mode: Optional[str] = None, **kwargs: Any) -> list[str]:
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
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:  # pragma: no cover
        raise ExceptionWithExitCode("test", exit_code=kwargs.get("exit_code", 30))


class TestAbstractCriticalErrorProcessor(EOProcessingUnit):
    __test__ = False

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:  # pragma: no cover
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
    mock_run.assert_called_once_with({"in": product}, mode="default", **kwargs)
    print(mock_run.call_args.args)
    assert all(
        (isinstance(p, dict) and all((isinstance(i, EOProduct) for i in p.values()))) for p in mock_run.call_args.args
    )
    kwargs.update({"mode": "default"})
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


class TestHistoryProcessor(EOProcessingUnit):
    __test__ = False
    PROCESSOR_NAME = "TestHistoryProcessor"
    PROCESSOR_VERSION = "1.2"
    PROCESSOR_LEVEL = "Level-2 Product"

    def __init__(self, identifier: Any = "") -> None:
        super().__init__(identifier)
        self._update_history = True
        self._additional_history = {"eopf_asgard_version": "2.1.0"}

    def run(
        self,
        inputs: MappingDataType,
        adfs: Optional[MappingAuxiliary] = None,
        mode: Optional[str] = None,
        **kwargs: Any,
    ) -> MappingDataType:  # pragma: no cover
        output = copy.deepcopy(inputs["in"])
        output.attrs["stac_discovery"]["properties"]["created"] = "2025-06-14T13:57:37Z"
        output.attrs["stac_discovery"]["id"] = output.get_default_file_name_no_extension()
        output.product_type = "L2FAKEY"
        output.name = output.get_default_file_name_no_extension()
        return {"out": output}


@pytest.mark.unit
@pytest.mark.parametrize(
    "product, kwargs, processing_unit_type",
    [
        (
            lazy_fixture("fake_quality_product"),
            {"band": "b10"},
            TestHistoryProcessor,
        ),
    ],
)
def test_processor_history(product, kwargs, processing_unit_type: Type[EOProcessingUnit]):
    EOConfiguration()["processing_facility"] = "Aperture Science"

    results = processing_unit_type().run_validating(
        inputs={"in": product},
        adfs={"dem": AuxiliaryDataFile(name="DEM", path=AnyPath("truc"))},
        validation_mode=ValidationMode.NONE,
        **kwargs,
    )

    del EOConfiguration()["processing_facility"]

    assert "processing_history" in cast(EOProduct, results["out"]).attrs
    assert processing_unit_type.PROCESSOR_LEVEL in cast(EOProduct, results["out"]).attrs["processing_history"]
    history = history_utils.get_history(cast(EOProduct, results["out"]), level_id=-1, entry_id=-1)
    assert history is not None
    history_entry = next(iter(history.values()))
    print(history_entry)
    assert history_utils.check_history_entry(history_entry)[0]
    assert history_entry["facility"] == "Aperture Science"
    assert len(history_entry["adfs"]) != 0
    assert "mode" in history_entry["execution_parameters"]
    # Added by the _additional_history
    assert "eopf_asgard_version" in history_entry
    print(history_entry["execution_parameters"])
    assert kwargs.keys() <= history_entry["execution_parameters"].keys()


@pytest.mark.unit
def test_adf_construct_from_str():
    adf = AuxiliaryDataFile(name="ADF", path="truc", store_params={"machin": "42"})
    assert isinstance(adf.path, AnyPath)
    assert isinstance(adf.name, str)
    assert adf.path.path == "truc"
    assert adf.store_params == {"machin": "42"}


@pytest.mark.unit
@pytest.mark.real_s3
@pytest.mark.parametrize(
    "url, result",
    [
        (f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zip", True),
        (f"zip::{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test_not_found.zip", False),
        (f"{S3_TEST_DATA_PROTOCOL}://{S3_TEST_DATA_PATH}/olci_zarr_test.zarr", True),
    ],
    ids=["real_file", "fake_file", "real_dir"],
)
def test_adf_file_exists_s3(url, result):
    adf = AuxiliaryDataFile(name="ADF", path=url, store_params={"storage_options": {**dict(S3_CONFIG_REAL)}})
    print(EOConfiguration().secrets())
    assert adf.path.exists() == result
