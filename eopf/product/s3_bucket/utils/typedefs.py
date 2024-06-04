from pathlib import Path
from typing import Any, TypeAlias

import xarray
from eopf.product.eo_group import EOGroup
from eopf.product.eo_product import EOProduct

""" User: can be a simple path or a sequence of path. path can be a str or a pathlib.Path """
T_Paths: TypeAlias = Path | str | list[Path | str]

T_EOData: TypeAlias = EOProduct | EOGroup

T_Variable: TypeAlias = xarray.DataArray
T_Attribute: TypeAlias = dict[str, Any]  # example: {"short_name": "name", value": 1}

T_GroupedVariables: TypeAlias = tuple[
    Any,
    list,
    dict[str, T_Variable],
]  # root object, paths, data
T_GroupedAttributes: TypeAlias = tuple[
    Any,
    list,
    dict[str, T_Attribute],
]  # root object, paths, data


def fix_paths(paths: T_Paths) -> list[Path]:
    if isinstance(paths, (str, Path)):
        path_list = [paths]
    else:
        path_list = paths
    return [Path(path) for path in path_list]
