import os
from typing import Any, Type
from unittest import mock

import numpy as np
import pytest
from dask import array as da
from numpy.typing import DTypeLike
from pytest_lazyfixture import lazy_fixture

from eopf.computing import EOProcessingStep, EOProcessingUnit
from eopf.config.conf import EOPFConfiguration
from eopf.product import EOProduct
from eopf.product.conveniences import init_product

from ..utils import assert_is_subeocontainer


@pytest.fixture
def FOLDER_WITH_CONFIGS(EMBEDED_TEST_DATA_FOLDER):
    return os.path.join(EMBEDED_TEST_DATA_FOLDER, "config")


class TestAbstractProcessStep(EOProcessingStep):
    __test__ = False

    def apply(
        self, *inputs: np.ndarray[Any, np.dtype[Any]], dtype: DTypeLike = float, **kwargs: Any
    ) -> np.ndarray[Any, np.dtype[Any]]:
        ...


class TestAbstractProcessingUnit(EOProcessingUnit):
    __test__ = False

    def run(self, product: EOProduct, **kwargs: Any) -> EOProduct:
        ...


class TestAbstractProcessor(EOProcessingUnit):
    __test__ = False

    def run(self, product: EOProduct, **kwargs: Any) -> EOProduct:
        ...


class TestAbstractBlockProcessingStep(EOProcessingStep):
    __test__ = False

    def apply(self, *inputs: np.ndarray[Any, np.dtype[Any]], **kwargs: Any) -> np.ndarray[Any, np.dtype[Any]]:
        ...


class TestAbstractOverlapProcessingStep(EOProcessingStep):
    __test__ = False

    def apply(self, *inputs: np.ndarray[Any, np.dtype[Any]], **kwargs: Any) -> np.ndarray[Any, np.dtype[Any]]:
        ...


@pytest.fixture(autouse=True)
def setup_and_cleanup_files(FOLDER_WITH_CONFIGS, EMBEDED_TEST_DATA_FOLDER):
    conf = EOPFConfiguration()
    conf.set_default_configuration_folder(FOLDER_WITH_CONFIGS)
    conf.register_requested_param("logging_folder", EMBEDED_TEST_DATA_FOLDER)
    yield
    conf.clear_loaded_configurations()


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
    product = EOProduct("fake_product")
    for path in variable_paths:
        product.add_variable(path, data=np.array([15]))
    return product


@pytest.fixture
def output_expected_product(variable_paths):
    product = EOProduct("expected_product")
    product.add_variable("/measurements/variable", np.array([15]) * len(variable_paths))
    return product


@pytest.fixture
def valide_output_expected_product(variable_paths):
    product = init_product("expected_product")
    product.add_variable("/measurements/variable", np.array([15]) * len(variable_paths))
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
            processing_step.apply, *dasks_arrays, dtype=float, meta=np.array((), dtype=float), **kwargs
        ).compute()
    assert isinstance(ret_val, np.ndarray)
    assert all(isinstance(i, np.ndarray) for i in mock_func.call_args.args)
    assert kwargs == mock_func.call_args.kwargs


@pytest.mark.unit
@pytest.mark.parametrize(
    "product, kwargs, processing_unit_type, expected_id",
    [
        (
            lazy_fixture("fake_product"),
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
        processing_unit.run(product, **kwargs)
    mock_run.assert_called_once_with(product, **kwargs)
    assert all(isinstance(p, EOProduct) for p in mock_run.call_args.args)
    assert kwargs == mock_run.call_args.kwargs


@pytest.mark.unit
@pytest.mark.parametrize(
    "product, kwargs, processing_unit_type, expected_product, expected_id",
    [
        (
            lazy_fixture("fake_product"),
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
            return_value=expected_product,
        ) as mock_run,
    ):
        p = processing_unit.run_validating(product, **kwargs)
    mock_run.assert_called_once_with(product, **kwargs)
    assert all(isinstance(p, EOProduct) for p in mock_run.call_args.args)
    assert kwargs == mock_run.call_args.kwargs

    assert_is_subeocontainer(p, expected_product)
    assert_is_subeocontainer(expected_product, p)
