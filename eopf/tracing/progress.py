from datetime import datetime
from typing import Any, Callable

from dask.diagnostics import ProgressBar
from dask.distributed import progress

from eopf.exceptions import EOProgressConfigurationError, EOProgressStepProgress

CARRIAGE_RETURN = "\r"


class EOProgress(object):
    def __init__(self) -> None:
        self._max_progress: int
        self._bar_width: int
        self._report_path: str
        self._cfg_set: bool = False

    def __enter__(self) -> "EOProgress":
        if not self._cfg_set:
            raise EOProgressConfigurationError("Do set the configuration before using the EOProgress")
        self._progress: int = 0
        self._draw_progress_bar()
        open(self._report_path, "w").close()
        self._start_time = datetime.now()
        self._step_start_time = self._start_time
        return self

    def __exit__(self, *_: Any) -> None:
        self._end_time = datetime.now()
        elapsed_time = self._end_time - self._start_time
        if self._progress != self._max_progress:
            raise EOProgressStepProgress(
                f"Update your step loads, the sum of the step_progress must be {self._max_progress}",
            )
        print(f" Finished in {elapsed_time}", end="")
        self._progress = 0
        self._max_progress = 1
        self._cfg_set = False

    def __new__(cls) -> "EOProgress":
        """Ensures there is only one object of EOProgress (singletone)"""

        if not hasattr(cls, "instance"):
            cls.instance = super(EOProgress, cls).__new__(cls)
        return cls.instance

    def cfg(
        self,
        max_progress: int = 100,
        bar_width: int = 100,
        report_path: str = "./eopf/logging/progress.log",
    ) -> "EOProgress":
        self._max_progress = max_progress
        self._bar_width = bar_width
        self._report_path = report_path
        self._cfg_set = True
        return self

    def step(self, msg: str = None, step_progress: int = 1) -> None:
        if self._progress < self._max_progress and (self._progress + step_progress) <= self._max_progress:
            step_end_time = datetime.now()
            elapsed_time_per_step = step_end_time - self._step_start_time
            self._progress += step_progress
            self._draw_progress_bar()
            progress_msg = f"Step {self._progress} finished in {elapsed_time_per_step}"
            if msg:
                progress_msg += f": {msg}"
            progress_msg += "\n"
            with open(self._report_path, mode="a") as f:
                f.write(progress_msg)
            self._step_start_time = datetime.now()
        else:
            # TBD define propper error
            raise KeyError("You have surpassed the total number of steps")

    def _draw_progress_bar(self) -> None:

        if self._progress == 0:
            finished_bars = 0
        else:
            finished_bars = int((self._progress / self._max_progress) * self._bar_width)
        white_spaces = self._bar_width - finished_bars
        bar = CARRIAGE_RETURN + "[" + "#" * finished_bars + " " * white_spaces + "] " + str(self._progress) + "%"
        print(bar, end="")


def local_progress(fn: Callable[[Any, Any], Any]) -> Any:
    """Wrapper function used to output a progress bar for a local dask cluster

    Parameters
    ----------
    fn: Callable
        a function using dask computation

    Returns
    ----------
    Any: the return of the wrapped function

    Examples
    --------
    >>> @local_progress
    >>> def conv():
    ...     safe_store = EOSafeStore("data/olci.SEN3")
    ...     nc_store = EONetCDFStore("data/olci.nc")
    ...     convert(safe_store, nc_store)
    ...
    """

    def wrap(*args: Any, **kwargs: Any) -> Any:

        pbar = ProgressBar()
        pbar.register()
        with ProgressBar():
            ret = fn(*args, **kwargs)
        pbar.unregister()

        return ret

    return wrap


def distributed_progress(fn: Callable[[Any, Any], Any]) -> Any:
    """Wrapper function used to output a progress bar for a distributed dask cluster

    Parameters
    ----------
    fn: Callable
        a function using dask computation

    Returns
    ----------
    Any: the return of the wrapped function

    Examples
    --------
    >>> @distributed_progress
    >>> def conv():
    ...     safe_store = EOSafeStore("data/olci.SEN3")
    ...     nc_store = EONetCDFStore("data/olci.nc")
    ...     convert(safe_store, nc_store)
    ...
    """

    def wrap(*args: Any, **kwargs: Any) -> Any:

        ret = fn(*args, **kwargs)
        progress(ret)

        return ret

    return wrap
