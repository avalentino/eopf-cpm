import contextlib
import os
from typing import ContextManager, Iterator


@contextlib.contextmanager
def env_context(environ: dict[str, str]) -> Iterator[None]:
    """Context that temporarily register_requested_parameter the process environment variables."""
    old_environement = os.environ.copy()
    os.environ.update(environ)
    try:
        yield os.environ
    finally:
        os.environ.clear()
        os.environ.update(old_environement)


def env_context_eopf() -> ContextManager[None]:
    import eopf

    eopf_path = os.path.dirname(eopf.__file__)
    return env_context({"EOPF_ROOT": eopf_path})
