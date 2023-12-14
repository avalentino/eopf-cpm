import numpy as np
import numpy.ma
import pytest
from numpy import dtype

from eopf.product import EOVariable
from eopf.product.utils import apply_mask_and_scale, mask_scaled, unscale_and_fill
from tests.utils import assert_eoobject_equal, assert_eovariable_equal


@pytest.mark.unit
def test_mask():
    from eopf.product.eo_variable import EOVariable
    from eopf.product.utils import mask_eovar

    data = np.array([1, 2, 3, 4])
    in_eov = EOVariable(data)
    out_eov = mask_eovar(data, mask_apply=False)
    assert_eoobject_equal(in_eov, out_eov)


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
        (
            EOVariable(
                data=np.array([1, 2], dtype=dtype("int32")),
                attrs={
                    "_io_config": {
                        "scale_factor": 0.5,
                        "_FillValue": 32,
                        "masked_and_scaled": False,
                        "target_dtype": dtype("float64"),
                    },
                },
            ),
            EOVariable(
                data=np.array([0.5, 1]),
                attrs={
                    "_io_config": {"target_dtype": dtype("float64"), "masked_and_scaled": True, "scale_factor": 0.5},
                },
            ),
            EOVariable(
                data=np.array([1, 2]),
                attrs={"scale_factor": 0.5, "_io_config": {"masked_and_scaled": False}},
            ),
        ),
    ],
)
def test_scale_unscale(base, expected_scaled, expected_unscaled):
    print(f"Base: {base.attrs} {base.data.compute()} {base.data.compute().dtype}")
    for x in base.data.compute():
        print(x)
    scaled = apply_mask_and_scale(base)
    print(f"Scaled: {scaled.attrs} {scaled.data.compute()} {scaled.data.compute().dtype}")
    unscaled = unscale_and_fill(base)
    print(f"Unscaled: {unscaled.attrs} {unscaled.data.compute()} {unscaled.data.compute().dtype}")
    assert_eoobject_equal(scaled, expected_scaled, True)
    assert_eovariable_equal(scaled, expected_scaled)
    assert_eoobject_equal(unscaled, expected_unscaled, True)
    assert_eovariable_equal(unscaled, expected_unscaled)


@pytest.mark.unit
@pytest.mark.parametrize(
    "base, modif, expected",
    [
        (
            EOVariable(
                data=np.array([[1, 2], [3, 4]]),
                attrs={"scale_factor": 0.5, "add_offset": 1, "valid_min": -1, "_FillValue": 66},
            ),
            {},
            EOVariable(
                data=np.array([[1.5, 2], [2.5, 3]]),
                attrs={
                    "_io_config": {
                        "target_dtype": "int64",
                        "masked_and_scaled": True,
                        "valid_min": -1,
                        "_FillValue": 66,
                        "scale_factor": 0.5,
                        "add_offset": 1,
                    },
                },
            ),
        ),
        (
            EOVariable(
                data=np.array([[1.0, 2.0], [3.0, 4.0]]),
                attrs={"scale_factor": 0.5, "add_offset": 1, "valid_min": -1, "_FillValue": 66.5},
            ),
            {"valid_min": 3},
            EOVariable(
                data=np.array([[66, 66], [2.5, 3]]),
                attrs={
                    "_io_config": {
                        "target_dtype": "int64",
                        "masked_and_scaled": True,
                        "valid_min": 3,
                        "_FillValue": np.nan,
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
                attrs={"_io_config": {"target_dtype": "int64", "masked_and_scaled": True, "scale_factor": 0.5}},
            ),
        ),
    ],
)
def test_double_scale(base, modif, expected):
    print(f"Base: {base.attrs} {base.data.compute()} {base.data.compute().dtype}")
    scaled = apply_mask_and_scale(base)
    print(f"Scaled: {scaled.attrs} {scaled.data.compute()} {scaled.data.compute().dtype}")
    scaled.attrs.update(modif)
    scaled_double = mask_scaled(scaled)
    print(f"scaled_double: {scaled_double.attrs} {scaled_double.data.compute()} {scaled_double.data.compute().dtype}")
    assert_eoobject_equal(scaled_double, expected, True)
    assert_eovariable_equal(scaled_double, expected)
