import contextlib
import os
from unittest import mock

import pytest

from eopf.common.constants import OpeningMode
from eopf.computing import eopf_breakpoint_decorator, eopf_class_breakpoint_decorator
from eopf.computing.breakpoint import BreakMode, __retrieve_product, __write_product
from eopf.product import EOProduct
from eopf.product.conveniences import init_product


def fake_write(*args, **kwargs):
    return "writen"


def fake_retrieve(*args, **kwargs):
    return "retrieved"


def fake_func(*args, **kwargs):
    return {"out": "produced"}


class FakeClass:
    def __call__(self, *args, **kwargs):
        return self.run(*args, **kwargs)

    def run(*args, **kwargs):
        return "produced"

    def other(*args, **kwargs):
        return "other"

    def _method(*args, **kwargs):
        return "value"


@pytest.fixture
def fake_retrieve_product(OUTPUT_DIR):
    fake_retrieve_product = init_product("product")
    with fake_retrieve_product.open(
        mode=OpeningMode.CREATE,
        url=os.path.join(OUTPUT_DIR, "fake_retrieve_computing.zarr"),
    ):
        fake_retrieve_product.write()
        url = fake_retrieve_product.store.url
    return url


@pytest.fixture
def fake_url():
    return "_a_complete_false_url_.zarr"


@pytest.mark.unit
@pytest.mark.parametrize(
    "allowed_mode, breakpoint_params, expected_data, expected_exception",
    [
        (
            (BreakMode.FORCE_WRITE, BreakMode.RETRIEVE, BreakMode.SKIP),
            {
                "break_mode": BreakMode.RETRIEVE,
                "storage_dict": {"out": {"storage": "fake_storage", "store_params": {}}},
            },
            {"out": "retrieved"},
            [],
        ),
        (
            (BreakMode.FORCE_WRITE, BreakMode.RETRIEVE, BreakMode.SKIP),
            {
                "break_mode": BreakMode.FORCE_WRITE,
                "storage_dict": {"out": {"storage": "fake_storage", "store_params": {}}},
            },
            {"out": "writen"},
            [],
        ),
        (
            (BreakMode.FORCE_WRITE, BreakMode.RETRIEVE, BreakMode.SKIP),
            {"break_mode": BreakMode.SKIP, "storage_dict": {"out": {"storage": "fake_storage", "store_params": {}}}},
            {"out": "produced"},
            [],
        ),
        (
            (),
            {"break_mode": BreakMode.SKIP, "storage_dict": {"out": {"storage": "fake_storage", "store_params": {}}}},
            {"out": "produced"},
            [],
        ),
        (
            (),
            {
                "break_mode": BreakMode.FORCE_WRITE,
                "storage_dict": {"out": {"storage": "fake_storage", "store_params": {}}},
            },
            {"out": "produced"},
            [],
        ),
        (
            (),
            {
                "break_mode": BreakMode.RETRIEVE,
                "storage_dict": {"out": {"storage": "fake_storage", "store_params": {}}},
            },
            {"out": "produced"},
            [],
        ),
        (
            (BreakMode.FORCE_WRITE, BreakMode.RETRIEVE, BreakMode.SKIP),
            {"break_mode": BreakMode.RETRIEVE, "storage_dict": {"out": {"storage": "", "store_params": {}}}},
            {"out": "retrieved"},
            [],
        ),
        (
            (),
            {"break_mode": "fake_mode", "storage_dict": {"out": {"storage": "", "store_params": {}}}},
            "",
            [(ValueError, ".* is not a valid BreakMode")],
        ),
        (
            (),
            {"break_mode": 1, "storage_dict": {"out": {"storage": "", "store_params": {}}}},
            "",
            [(TypeError, "Unrecognized break_mode .* should be an instance of BreakMode but is .*")],
        ),
    ],
)
def test_breakpoint_on_func(allowed_mode, breakpoint_params, expected_data, expected_exception):
    wrapper = eopf_breakpoint_decorator(fake_func, allowed_mode=allowed_mode, retrieve=fake_retrieve, write=fake_write)
    for test_mode in [True, False]:
        if test_mode:
            wrapper = eopf_breakpoint_decorator(
                fake_func,
                allowed_mode=allowed_mode,
                retrieve=fake_retrieve,
                write=fake_write,
            )
        else:
            wrapper = eopf_breakpoint_decorator(allowed_mode=allowed_mode, retrieve=fake_retrieve, write=fake_write)(
                fake_func,
            )
        with contextlib.ExitStack() as stack:
            for exception, match_reg in expected_exception:
                stack.enter_context(pytest.raises(exception, match=match_reg))
            p = wrapper(**breakpoint_params)
            assert p == expected_data

        if (
            breakpoint_params["break_mode"] == BreakMode.RETRIEVE
            and BreakMode.RETRIEVE in allowed_mode
            and breakpoint_params["storage_dict"]
        ):
            with mock.patch("tests.computing.test_breakpoint.fake_retrieve", return_value=None):
                wrapper = eopf_breakpoint_decorator(
                    fake_func,
                    allowed_mode=allowed_mode,
                    retrieve=fake_retrieve,
                    write=fake_write,
                )
                p = wrapper(**breakpoint_params)
                assert p != expected_data


@pytest.mark.unit
@pytest.mark.parametrize(
    "wrapped_methods, expected_calls",
    [
        ([], 0),
        (["run"], 1),
        (["other"], 1),
        (["run", "other"], 2),
        (["run", "__call__"], 2),
        (["run", "_method"], 1),
    ],
)
def test_breakpoint_on_class(wrapped_methods, expected_calls):
    for test_mode in [True, False]:
        with mock.patch("eopf.computing.breakpoint.eopf_breakpoint_decorator") as f:
            if test_mode:
                WrappedClass = eopf_class_breakpoint_decorator(
                    FakeClass,
                    methods=wrapped_methods,
                    write=fake_write,
                    retrieve=fake_retrieve,
                )
            else:
                WrappedClass = eopf_class_breakpoint_decorator(
                    methods=wrapped_methods,
                    write=fake_write,
                    retrieve=fake_retrieve,
                )(
                    FakeClass,
                )
            WrappedClass()
            assert f.call_count == expected_calls


@pytest.mark.unit
def test_write_product():
    with (
        mock.patch("eopf.product.eo_product.EOProduct.open") as open_product,
        mock.patch("eopf.product.eo_product.EOProduct.write", return_value=None) as write_product,
    ):
        __write_product(EOProduct(""), "product.zarr")
    assert open_product.call_count == 2
    assert all(
        ("mode", mode) in kwargs
        for mode, kwargs in zip(
            [OpeningMode.CREATE, OpeningMode.OPEN],
            [c.kwargs.items() for c in open_product.call_args_list],
        )
    )
    assert write_product.call_count == 1


@pytest.mark.unit
def test_retrieve_product(fake_retrieve_product, fake_url):
    product = __retrieve_product(storage=fake_retrieve_product)
    assert isinstance(product, EOProduct)
    assert product.store.url == fake_retrieve_product

    product = __retrieve_product(fake_url)
    assert product is None
