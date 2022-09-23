import numpy as np
import pytest
from numpy import dtype

from eopf.product import EOVariable
from eopf.product.utils import apply_mask_and_scale, mask_scaled, unscale_and_fill
from tests.utils import assert_eoobject_equal, assert_eovariable_equal


@pytest.mark.unit
@pytest.mark.parametrize(
    "base, expected_scaled, expected_unscaled",
    [
        (
            EOVariable(data=np.array([[1, 2], [3, 4]]), attrs={"scale_factor": 0.5, "add_offset": 1}),
            EOVariable(
                data=np.array([[1.5, 2], [2.5, 3]]),
                attrs={
                    "_io_config": {
                        "target_dtype": dtype("int64"),
                        "masked_and_scaled": True,
                        "scale_factor": 0.5,
                        "add_offset": 1,
                    },
                },
            ),
            EOVariable(
                data=np.array([[0, 2], [4, 6]]),
                attrs={"scale_factor": 0.5, "add_offset": 1, "_io_config": {"masked_and_scaled": False}},
            ),
        ),
        (
            EOVariable(
                data=np.array([[1.0, 2], [3.0, 4]]),
                attrs={"_io_config": {"target_dtype": dtype("int64"), "masked_and_scaled": True, "scale_factor": 0.5}},
            ),
            EOVariable(
                data=np.array([[1.0, 2], [3.0, 4]]),
                attrs={"_io_config": {"target_dtype": dtype("int64"), "masked_and_scaled": True, "scale_factor": 0.5}},
            ),
            EOVariable(
                data=np.array([[2, 4], [6, 8]]),
                attrs={"scale_factor": 0.5, "_io_config": {"target_dtype": dtype("int64"), "masked_and_scaled": False}},
            ),
        ),
        (
            EOVariable(
                data=np.array([[1.0, 2], [3.0, 4]]),
                attrs={"_io_config": {"masked_and_scaled": False, "scale_factor": 0.5}},
            ),
            EOVariable(
                data=np.array([[0.5, 1], [1.5, 2]]),
                attrs={
                    "_io_config": {"target_dtype": dtype("float64"), "masked_and_scaled": True, "scale_factor": 0.5},
                },
            ),
            EOVariable(
                data=np.array([[1, 2], [3, 4]]),
                attrs={"scale_factor": 0.5, "_io_config": {"masked_and_scaled": False}},
            ),
        ),
    ],
)
def test_scale_unscale(base, expected_scaled, expected_unscaled):
    scaled = apply_mask_and_scale(base)
    unscaled = unscale_and_fill(base)
    assert_eoobject_equal(scaled, expected_scaled, True)
    assert_eovariable_equal(scaled, expected_scaled)
    assert_eoobject_equal(unscaled, expected_unscaled, True)
    assert_eovariable_equal(unscaled, expected_unscaled)


@pytest.mark.unit
@pytest.mark.parametrize(
    "base, modif, expected",
    [
        (
            EOVariable(data=np.array([[1, 2], [3, 4]]), attrs={"scale_factor": 0.5, "add_offset": 1, "valid_min": -1}),
            {},
            EOVariable(
                data=np.array([[1.5, 2], [2.5, 3]]),
                attrs={
                    "_io_config": {
                        "target_dtype": dtype("int64"),
                        "masked_and_scaled": True,
                        "valid_min": -1,
                        "scale_factor": 0.5,
                        "add_offset": 1,
                    },
                },
            ),
        ),
        (
            EOVariable(data=np.array([[1, 2], [3, 4]]), attrs={"scale_factor": 0.5, "add_offset": 1, "valid_min": -1}),
            {"valid_min": 3},
            EOVariable(
                data=np.array([[np.NaN, np.NaN], [2.5, 3]]),
                attrs={
                    "_io_config": {
                        "target_dtype": dtype("int64"),
                        "masked_and_scaled": True,
                        "valid_min": 3,
                        "scale_factor": 0.5,
                        "add_offset": 1,
                    },
                },
            ),
        ),
        (
            EOVariable(data=np.array([[1, 2], [3, 4]]), attrs={"scale_factor": 1}),
            {"scale_factor": 0.5, "_io_config": {"masked_and_scaled": False}},
            EOVariable(
                data=np.array([[0.5, 1], [1.5, 2]]),
                attrs={"_io_config": {"target_dtype": dtype("int64"), "masked_and_scaled": True, "scale_factor": 0.5}},
            ),
        ),
    ],
)
def test_double_scale(base, modif, expected):
    scaled = apply_mask_and_scale(base)
    scaled.attrs.update(modif)
    scaled_double = mask_scaled(scaled)
    assert_eoobject_equal(scaled_double, expected, True)
    assert_eovariable_equal(scaled_double, expected)
