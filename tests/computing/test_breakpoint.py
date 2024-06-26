import os

import pytest

from eopf import EOConfiguration
from eopf.common.file_utils import AnyPath
from eopf.computing import eopf_breakpoint_decorator, eopf_class_breakpoint_decorator
from eopf.computing.breakpoint import declare_as_breakpoint
from eopf.product.conveniences import init_product


def real_func(*args, **kwargs):
    return {"out": init_product("test")}


class RealClass:
    def __call__(self, *args, **kwargs):
        print("calledd ")
        return self.run(*args, **kwargs)

    def run(*args, **kwargs):
        return {"out": init_product("")}


@pytest.fixture
def breakpoints_dir(OUTPUT_DIR):
    return os.path.join(OUTPUT_DIR, "breakpoints")


@pytest.fixture
def setup_breakpoint_configuration_all(breakpoints_dir):
    EOConfiguration()["breakpoints__activate_all"] = True
    EOConfiguration()["breakpoints__folder"] = breakpoints_dir

    yield

    EOConfiguration()["breakpoints__activate_all"] = False


@pytest.fixture
def setup_breakpoint_configuration(breakpoints_dir):
    EOConfiguration()["breakpoints__test"] = True
    EOConfiguration()["breakpoints__folder"] = breakpoints_dir

    yield

    EOConfiguration()["breakpoints__test"] = False


@pytest.mark.unit
def test_breakpoint_on_func_all(setup_breakpoint_configuration_all, breakpoints_dir):
    print(breakpoints_dir)
    wrapper = eopf_breakpoint_decorator(identifier="test")(real_func)
    wrapper()
    brk_result = AnyPath.cast(breakpoints_dir).ls()
    for f in brk_result:
        f.rm(recursive=True)


@pytest.mark.unit
def test_breakpoint_on_func(setup_breakpoint_configuration, breakpoints_dir):
    print(breakpoints_dir)
    wrapper = eopf_breakpoint_decorator(identifier="testko")(real_func)
    wrapper()
    brk_result = AnyPath.cast(breakpoints_dir).ls()
    assert len(brk_result) == 0
    wrapper = eopf_breakpoint_decorator(identifier="test")(real_func)
    wrapper()
    brk_result = AnyPath.cast(breakpoints_dir).ls()
    assert len(brk_result) != 0
    for f in brk_result:
        f.rm(recursive=True)


@pytest.mark.unit
def test_breakpoint_on_class(setup_breakpoint_configuration, breakpoints_dir):
    WrappedClass: type = eopf_class_breakpoint_decorator(identifier="testko")(
        RealClass,
    )
    wrapped = WrappedClass()
    wrapped.run()
    brk_result = AnyPath.cast(breakpoints_dir).ls()
    assert len(brk_result) == 0
    WrappedClass: type = eopf_class_breakpoint_decorator(identifier="test")(
        RealClass,
    )
    wrapped = WrappedClass()
    wrapped.run()
    brk_result = AnyPath.cast(breakpoints_dir).ls()
    print(brk_result)
    assert len(brk_result) != 0
    for f in brk_result:
        f.rm(recursive=True)


@pytest.mark.unit
def test_breakpoint_on_data(setup_breakpoint_configuration, breakpoints_dir):
    data = init_product("")
    declare_as_breakpoint("testko", data)
    brk_result = AnyPath.cast(breakpoints_dir).ls()
    assert len(brk_result) == 0
    declare_as_breakpoint("test", data)
    brk_result = AnyPath.cast(breakpoints_dir).ls()
    print(brk_result)
    assert len(brk_result) != 0
    # for f in brk_result:
    #    f.rm(recursive=True)
    assert False
