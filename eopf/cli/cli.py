#
# Copyright 2026 CS - SOPRA STERIA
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
"""eopf.cli define abstracts classes to add new commands over eopf-cpm cli command."""

import asyncio
import importlib
from collections.abc import Callable, Coroutine
from functools import wraps
from typing import Any, TypeVar

import click

from eopf import EOConfiguration, __version__
from eopf.logging import setup_basic_logging


class EOPFCLI(click.Group):
    """Command provided by the eopf cli and aggregate all sub command

    Sub Command are defined in the entry point 'eopf.cli' section.

    Examples
    --------
    [project.entry-points."eopf.cli"]
    my-cmd = "pkg.module.class_name"
    """

    def list_commands(self, ctx: click.Context) -> list[str]:
        return sorted(resource.name for resource in importlib.metadata.entry_points(group="eopf.cli"))

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        for resource in importlib.metadata.entry_points(group="eopf.cli", name=cmd_name):
            loaded = resource.load()

            if isinstance(loaded, click.Command):
                return loaded

            if callable(loaded):
                maybe_cmd = loaded()
                if isinstance(maybe_cmd, click.Command):
                    return maybe_cmd

        return None


@click.command(
    name="eopf",
    cls=EOPFCLI,
    add_help_option=True,
    help=f"CPM Command line tools\n\nCPM Version {__version__}\n\n",
)
@click.version_option(
    version=__version__,  # will print your eopf.__version__
    prog_name="eopf-cpm",  # optional: defaults to command name
    message="%(prog)s %(version)s",  # optional custom format
)
def eopf_cli() -> None:  # pragma: no cover
    """Root command group for CPM command-line tools."""
    return


def setup_cli_basic_logging() -> None:
    """Set up default console logging for standalone CLI commands."""
    setup_basic_logging(level=EOConfiguration().get("logging__level", "INFO"))


T = TypeVar("T")


def async_cmd[T](func: Callable[..., Coroutine[Any, Any, T]]) -> Callable[..., T]:
    """Wrap an async Click command so it runs in an event loop."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> T:
        return asyncio.run(func(*args, **kwargs))

    return wrapper


def click_callback(func: Callable[[Any], Any]) -> Callable[[click.Context, click.Parameter, Any], Any]:
    """Adapt a simple value transformer to a Click callback."""

    @wraps(func)
    def wrapper(ctx: click.Context, param: click.Parameter, value: Any) -> Any:
        if value is None:
            return value
        return func(value)

    return wrapper
