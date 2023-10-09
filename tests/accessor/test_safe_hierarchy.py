import pytest

from eopf.accessor.safe_accessor import SafeHierarchy
from eopf.exceptions.errors import AccessorInvalidRequestError
from eopf.product.eo_group import EOGroup


@pytest.mark.unit
def test_safe_hierarchy():
    accessor = SafeHierarchy()
    assert accessor.is_group("")
    with pytest.raises(NotImplementedError):
        accessor.is_group("machin")
    assert not accessor.is_variable("")
    with pytest.raises(NotImplementedError):
        accessor.is_variable("machin")
    with pytest.raises(NotImplementedError):
        del accessor["machin"]
    accessor[""] = EOGroup()
    with pytest.raises(AccessorInvalidRequestError):
        accessor["machin"] = EOGroup()

    # No effect
    accessor.write_attrs("", {})
    accessor.iter("machin")
    accessor.add_child("truc")
    for f in accessor:
        print(f)
    print(accessor[""])
    with pytest.raises(KeyError):
        print(accessor["machin"])
    with pytest.raises(TypeError):
        print(accessor.add_child())
