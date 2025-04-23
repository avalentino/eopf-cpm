import pytest

from eopf.exceptions.error_handling import (
    ERROR_POLICY_MAPPING,
    BestEffortPolicy,
    FailFastPolicy,
    FailOnCriticalPolicy,
)
from eopf.exceptions.errors import CriticalException, ExceptionWithExitCode


@pytest.mark.unit
def test_fail_fast():
    """ """
    policy = FailFastPolicy()
    with pytest.raises(ExceptionWithExitCode):
        try:
            raise ExceptionWithExitCode("test")
        except Exception as e:
            policy.handle(e)


@pytest.mark.unit
def test_fail_on_critical():
    """ """
    policy = FailOnCriticalPolicy()
    try:
        raise ExceptionWithExitCode("test")
    except Exception as e:
        policy.handle(e)
    with pytest.raises(CriticalException):
        try:
            raise CriticalException("test")
        except Exception as e:
            policy.handle(e)


@pytest.mark.unit
def test_fail_on_critical_not_raised():
    """ """
    policy = FailOnCriticalPolicy()
    try:
        raise ExceptionWithExitCode("test")
    except Exception as e:
        policy.handle(e)
    with pytest.raises(ExceptionWithExitCode):
        policy.finalize()


@pytest.mark.unit
def test_best_efforts():
    """ """
    policy = BestEffortPolicy()
    try:
        raise ExceptionWithExitCode("test")
    except Exception as e:
        policy.handle(e)
    try:
        raise CriticalException("test")
    except Exception as e:
        policy.handle(e)

    assert len(policy.errors) == 2
    with pytest.raises(ExceptionWithExitCode):
        policy.finalize()


@pytest.mark.unit
@pytest.mark.parametrize(
    "name, value",
    [
        ("FAIL_FAST", FailFastPolicy),
        ("FAIL_ON_CRITICAL", FailOnCriticalPolicy),
        ("BEST_EFFORT", BestEffortPolicy),
    ],
)
def test_mapping(name, value):
    assert ERROR_POLICY_MAPPING[name] == value


@pytest.mark.unit
def test_bad_mapping():
    with pytest.raises(KeyError):
        ERROR_POLICY_MAPPING["truc"]
