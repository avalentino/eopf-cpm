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

"""
functions_utils.py

Utility functions iteration, dict search etc

"""

import ast
import json
import os.path
import re
import threading
import zlib
from collections.abc import Hashable
from contextlib import contextmanager
from enum import Flag
from hashlib import md5
from json import dumps
from pathlib import Path
from queue import Queue
from typing import (
    Any,
    Callable,
    Dict,
    Generator,
    Iterable,
    Iterator,
    List,
    Literal,
    Mapping,
    Optional,
    Sized,
    Type,
    TypeVar,
)

import cloudpickle
from packaging.version import Version

from eopf.exceptions.errors import ExceptionWithExitCode, TimeOutError

_SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\."
    r"(0|[1-9]\d*)\."
    r"(0|[1-9]\d*)"
    r"(?:-("
    r"(?:0|[1-9]\d*|[0-9A-Za-z-]+)"
    r"(?:\.(?:0|[1-9]\d*|[0-9A-Za-z-]+))*"
    r"))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$",
)


def validate_semver(value: str, field_name: str = "version") -> None:
    if not _SEMVER_RE.match(value):
        raise ValueError(
            f"{field_name}='{value}' is not a valid semantic version (expected MAJOR.MINOR.PATCH(pre-release-tag)  )",
        )


def semver_key(version: str) -> Version:
    return Version(version)


def nested_apply(nested_dict: Any, func: Callable[[Any], Any]) -> Any:
    """Apply a function to each element of nested_dict and return resulting dictionary."""
    if isinstance(nested_dict, Mapping):
        return {k: nested_apply(v, func) for k, v in nested_dict.items()}
    if isinstance(nested_dict, list):
        out_list = []
        for t in nested_dict:
            out_list.append(nested_apply(t, func))
        return out_list
    return func(nested_dict)


T = TypeVar("T")


def not_none(obj: Optional[T]) -> T:
    """Check that obj is not None. Raises TypeError if it is.

    This is meant to help get code to type check that uses Optional types.

    """
    if obj is None:
        raise TypeError("object is unexpectedly None")
    return obj


def is_last(iterable: Iterable[Any]) -> Iterator[tuple[Any, bool]]:
    """
    Utility function to iterate on collections and having the info if it is the last one or not
    in case you need to do something different on the last element

    Parameters
    ----------
    iterable : an iterable to iterate on

    Returns
    -------
    generate tuple of (item, is_last) on the iterable
    """
    iter_ = iter(iterable)
    try:
        nextitem = next(iter_)
    except StopIteration:
        pass
    else:
        item = nextitem
        while True:
            try:
                nextitem = next(iter_)
                yield item, False
            except StopIteration:
                yield nextitem, True
                break
            item = nextitem


def resolve_path_in_dict(data: dict[Hashable, Any], path: str, separator: str = "/") -> Any:
    """Access a nested dictionary element using a POSIX-style path.
    Ex "/truc/machin/subff"

    Will throw key error if not found
    """
    result = resolve_paths_in_dict_with_regex(data, path, separator)
    if len(result) > 1:
        raise KeyError(f"More than one value found for {path} in dict")
    if len(result) == 0:
        raise KeyError(f"No value found for {path} in dict")
    return next(iter(result.items()))[1]


def resolve_paths_in_dict_with_regex(data: dict[Hashable, Any], path: str, separator: str = "/") -> dict[str, Any]:
    """Access a nested dictionary element using a POSIX-style path with regex possible patterns.
    Ex "/.*/.*/subff"

    Will throw key error if not found
    """
    if not isinstance(data, dict):
        raise TypeError("Only dict allowed, check path/data")
    result: dict[str, Any] = {}
    # ensure starts with the separator
    path = path if path.startswith(separator) else f"{separator}{path}"
    keys = path.strip(separator).split(separator)

    key = keys[0]
    for t in data.keys():
        if re.fullmatch(key, str(t)):
            # Not the last part
            if len(keys) > 1:
                if isinstance(data[t], dict):  # only look in sub dict as the path is not finished
                    sub_result = resolve_paths_in_dict_with_regex(
                        data[t],
                        separator.join(keys[1:]),
                        separator=separator,
                    )
                    for k, v in sub_result.items():
                        result[str(t) + separator + str(k)] = v
            else:
                result[str(t)] = data[t]
    return result


def get_all_paths_in_dict(indict: dict[Hashable, Any]) -> list[str]:
    """
    Get all possible posix path in dict

    """
    result = []
    for p, val in indict.items():
        if isinstance(val, dict):
            result.extend([os.path.join(str(p), r) for r in get_all_paths_in_dict(val)])
        else:
            result.append(str(p))
    return result


def deep_merge_lists(list_a: List[Any], list_b: List[Any]) -> List[Any]:
    """
    Recursively merge two lists representing EOP attributes.

    The merge is performed **in place on ``list_a``**, which is updated and
    returned. Elements from ``list_b`` take precedence.

    Behaviour
    ---------
    - Elements are merged **by index**.
    - If elements at the same index are:
        * two dictionaries → merged recursively using ``deep_merge_dicts``.
        * two lists → merged recursively using ``deep_merge_lists``.
        * different types or non-container values → the value from
          ``list_b`` replaces the one in ``list_a``.
    - If ``list_b`` is longer than ``list_a``, the extra elements are appended
      to ``list_a``.

    Parameters
    ----------
    list_a : List[Any]
        Base list that will be updated in place.
    list_b : List[Any]
        List whose values override or extend ``list_a``.

    Returns
    -------
    List[Any]
        The merged list (same object as ``list_a``).
    """

    len_a = len(list_a)
    len_b = len(list_b)

    # suppose list_a has fewer elements than list_a
    max_common_index = len_a
    if len_a > len_b:
        # when list_b has fewer elements than list a
        max_common_index = len_b

    # update values of common indexes
    for i in range(max_common_index):
        if isinstance(list_a[i], dict) and isinstance(list_b[i], dict):
            list_a[i] = deep_merge_dicts(list_a[i], list_b[i])
        elif isinstance(list_a[i], list) and isinstance(list_b[i], list):
            list_a[i] = deep_merge_lists(list_a[i], list_b[i])
        else:
            list_a[i] = list_b[i]

    # when list_b has more elements than list_a
    for i in range(max_common_index, len_b):
        list_a.append(list_b[i])

    return list_a


def deep_merge_dicts(dict_a: Dict[str, Any], dict_b: Dict[str, Any]) -> Dict[str, Any]:
    """
    Recursively merge two dictionaries representing EOP attributes.

    The merge is performed **in place on ``dict_a``**, which is updated and
    returned. Values from ``dict_b`` take precedence when conflicts occur.

    Behaviour
    ---------
    - If a key exists only in ``dict_b``, it is added to ``dict_a``.
    - If a key exists in both dictionaries:
        * two dictionaries → merged recursively using ``deep_merge_dicts``.
        * two lists → merged recursively using ``deep_merge_lists``.
        * different types or non-container values → the value from
          ``dict_b`` replaces the one in ``dict_a``.

    Parameters
    ----------
    dict_a : Dict[str, Any]
        Base dictionary that will be updated in place.
    dict_b : Dict[str, Any]
        Dictionary whose values override or extend ``dict_a``.

    Returns
    -------
    Dict[str, Any]
        The merged dictionary (same object as ``dict_a``).
    """

    for k in dict_b.keys():
        if k in dict_a.keys():
            if isinstance(dict_a[k], dict) and isinstance(dict_b[k], dict):
                dict_a[k] = deep_merge_dicts(dict_a[k], dict_b[k])
            elif isinstance(dict_a[k], list) and isinstance(dict_b[k], list):
                dict_a[k] = deep_merge_lists(dict_a[k], dict_b[k])
            else:
                dict_a[k] = dict_b[k]
        else:
            dict_a[k] = dict_b[k]

    return dict_a


def nested_dict_from_paths(paths: list[str]) -> dict[str, Any]:
    """
    Create a dictr hierarchy based on a list of posix path
    leaf value will be set to "TOBEDEFINED"

    Parameters
    ----------
    paths : list of posix like path to create

    Returns
    -------
    A initialized tree structure

    """
    root: dict[str, Any] = {}
    for path in paths:
        parts = path.split("/")
        current = root
        for part in parts[:-1]:
            current = current.setdefault(part, {})
        current[parts[-1]] = "TOBEDEFINED"
    return root


def extract_values(data: Any) -> Generator[str, None, None]:
    """Recursively extract all values from a nested dictionary or list."""
    if isinstance(data, dict):
        for value in data.values():
            yield from extract_values(value)
    elif isinstance(data, list):
        for item in data:
            yield from extract_values(item)
    else:
        yield str(data)


def flatten_dict(d: Dict[str, Any], parent_key: str = "", sep: str = ".") -> Dict[str, Any]:
    """Flatten a nested dictionary using dot notation."""
    items: Dict[str, Any] = {}

    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k

        if isinstance(v, dict):
            items.update(flatten_dict(v, new_key, sep=sep))
        else:
            items[new_key] = v

    return items


def check_conflicts(flat: Dict[str, Any]) -> None:
    """Detect conflicting keys like 'a' and 'a.b'."""
    keys = sorted(flat.keys())

    for i, k1 in enumerate(keys):
        for k2 in keys[i + 1 :]:
            if k2.startswith(k1 + "."):
                raise ValueError(
                    f"Conflicting Dask config keys: '{k1}' and '{k2}'. "
                    "Cannot mix a parent key with one of its children.",
                )


def compute_crc(data: Any, digits: int = 8) -> str:
    """Compute a fixed-length Hexadecimal CRC string from all values in a nested dictionary."""
    all_values = "".join(extract_values(data))
    crc_value = zlib.crc32(all_values.encode("utf-8"))
    return f"{crc_value & ((1 << (4 * digits)) - 1):0{digits}X}"


def compute_dict_crc(attrs_dict: Dict[Hashable, Any], nb_digits: int = 3) -> str:
    return md5(dumps(attrs_dict, sort_keys=True).encode(), usedforsecurity=False).hexdigest()[0:nb_digits].upper()


class SafeAstEvaluator(ast.NodeVisitor):
    """
    Safe evaluator for security reason we can't let an eval() to be freely done
    """

    SAFE_NODES = {
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Name,
        ast.Load,
        ast.List,
        ast.Tuple,
        ast.Dict,
        ast.Set,
        ast.Subscript,
        ast.Slice,
        ast.Compare,
        ast.BoolOp,
        ast.operator,
        ast.unaryop,
        ast.And,
        ast.Or,
        ast.IfExp,
        ast.Constant,
        ast.Call,
        ast.Attribute,
        ast.Mult,
        ast.Add,
        ast.Lt,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Mod,
        ast.Pow,
        ast.LShift,
        ast.RShift,
        ast.BitOr,
        ast.BitAnd,
        ast.BitXor,
        ast.FloorDiv,
        ast.UAdd,
        ast.USub,
        ast.Eq,
        ast.NotEq,
        ast.Lt,
        ast.LtE,
        ast.Gt,
        ast.GtE,
        ast.Is,
        ast.IsNot,
        ast.In,
        ast.NotIn,
    }
    SAFE_NODES.add(ast.Constant)

    SAFE_OPERATORS = {
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Mod,
        ast.Pow,
        ast.LShift,
        ast.RShift,
        ast.BitOr,
        ast.BitAnd,
        ast.BitXor,
        ast.FloorDiv,
        ast.UAdd,
        ast.USub,
        ast.Eq,
        ast.NotEq,
        ast.Lt,
        ast.LtE,
        ast.Gt,
        ast.GtE,
        ast.Is,
        ast.IsNot,
        ast.In,
        ast.NotIn,
    }

    def generic_visit(self, node: Any) -> Any:
        if type(node) not in self.SAFE_NODES:
            raise ValueError(f"Unsafe operation: {type(node).__name__}")
        super().generic_visit(node)

    def visit_Import(self, node: Any) -> Any:
        # Capture all import statements
        raise ValueError(f"Unsafe operation: {type(node).__name__}")

    def visit_ImportFrom(self, node: Any) -> Any:
        # Capture imports like 'from os import path'
        raise ValueError(f"Unsafe operation: {type(node).__name__}")

    def visit_BinOp(self, node: Any) -> Any:
        if type(node.op) not in self.SAFE_OPERATORS:
            raise ValueError(f"Unsafe operator: {type(node.op).__name__}")
        self.generic_visit(node)

    def visit_Attribute(self, node: Any) -> Any:
        # Allow attribute access but block double underscores (e.g., "__dict__")
        if node.attr.startswith("__"):
            raise ValueError(f"Unsafe attribute access: {node.attr}")
        self.generic_visit(node)

    def visit_Name(self, node: Any) -> Any:
        if node.id.startswith("__"):
            raise ValueError(f"Unsafe element name: {node.id}")
        self.generic_visit(node)

    def visit_Call(self, node: Any) -> Any:
        self.generic_visit(node)


def safe_eval(
    expression: str,
    variables: Optional[dict[str, Any]] = None,
    modules: Optional[dict[str, Any]] = None,
) -> Any:
    """
    Evaluate a Python expression with controlled access to variables and modules.

    Args:
        expression (str): The expression to evaluate.
        variables (dict): A dictionary of variables to make available to the evaluation.
        modules (dict): A dictionary of module names and references to include in the evaluation.

    Returns:
        The result of the evaluated expression.
    """
    # Parse and validate the expression
    parsed_expr = ast.parse(expression, mode="eval")
    SafeAstEvaluator().visit(parsed_expr)

    # Validate variables
    variables = variables or {}
    for var_name, var_value in variables.items():
        if var_name.startswith("__"):
            raise ValueError(f"Unsafe variable name: {var_name}")
        if callable(var_value):
            raise ValueError(f"Unsafe variable type: {var_name} is callable")

    variables = variables or {}
    modules = modules or {}

    # Combine allowed modules into the global scope for `eval`
    allowed_globals = {"__builtins__": None, **modules}

    # Use `variables` as the local scope
    # Safe evak as we control the allowed env
    try:
        return eval(expression, allowed_globals, variables)  # nosec # pylint: disable=eval-used
    except TypeError as e:
        raise TypeError(
            f"Error while evaluating {expression} with var: {variables} and globals : {allowed_globals}",
        ) from e


FlagLike = TypeVar("FlagLike", bound=Flag)


def parse_flag_expr(expr: str, enum_cls: Type[FlagLike]) -> FlagLike:
    """
    Parse a FlagLike expression to the corresponding flagLike

    "PAUSED | STUCK_SPILL" -> TestFlags.PAUSED | TestFlags.STUCK_SPILL

    Parameters
    ----------
    expr : expression to parse
    enum_cls : Type of enum flaglike wanted

    Returns
    -------
    The evaluated flaglike value

    """
    # Create a controlled globals dict for eval
    allowed = dict(enum_cls.__members__.items())
    try:
        # nosec : we remove all the builtins and only allow the one we want thus can't do injections
        return eval(expr, {"__builtins__": None}, allowed)  # nosec # pylint: disable=eval-used
    except Exception as e:
        raise ValueError(f"Invalid flag expression: {expr}") from e


# Retrieved from https://github.com/nerandell/camelsnake/blob/main/camelsnake.py
CAMEL_TO_SNAKE_PATTERN = re.compile("(.)([A-Z][a-z]+)")
CAMEL_TO_SNAKE_DIGIT_PATTERN = re.compile("([a-z0-9])([A-Z])")
SNAKE_TO_CAMEL_PATTERN = re.compile("_(.)")


def camel_to_snake(input_str: str) -> str:
    """
    Convert a string from camel case to snake case using regular expressions.

    Args:
        input_str (str): A string in camel case.

    Returns:
        str: The same string in snake case.

    Examples:
        >>> camel_to_snake('helloWorld')
        'hello_world'
        >>> camel_to_snake('MyHTTPRequest')
        'my_http_request'
    """
    # Replace any occurrence of a lowercase letter followed by an uppercase letter with
    # the lowercase letter, an underscore, and the uppercase letter
    snake_str = CAMEL_TO_SNAKE_PATTERN.sub(r"\1_\2", input_str)
    # Replace any occurrence of a lowercase letter or digit followed by an uppercase letter with
    # the lowercase letter or digit, an underscore, and the uppercase letter
    return CAMEL_TO_SNAKE_DIGIT_PATTERN.sub(r"\1_\2", snake_str).lower()


def snake_to_camel(input_str: str) -> str:
    """
    Convert a string from snake case to camel case using regular expressions.

    Args:
        input_str (str): A string in snake case.

    Returns:
        str: The same string in camel case.

    Examples:
        >>> snake_to_camel('hello_world')
        'helloWorld'
        >>> snake_to_camel('my_http_request')
        'myHttpRequest'
    """
    # Find any underscore character followed by a lowercase letter,
    # and replace the underscore and lowercase letter with the uppercase letter
    # using a lambda function
    return SNAKE_TO_CAMEL_PATTERN.sub(lambda m: m.group(1).upper(), input_str)


def run_with_timeout(func: Callable[..., Any], timeout: int, *args: Any, **kwargs: Any) -> Any:
    """
    Runs `func(*args, **kwargs)` in a thread and enforces timeout.
    If timeout == 0, executes the function directly.
    Returns:
        The result of the function if it completes in time.

    Raises:
        TimeOutError: If timeout is exceeded.
        ExceptionWithExitCode: If the function raises any exception.
    """

    if timeout == 0:
        return func(*args, **kwargs)

    def wrapper(queue_in: "Queue[Any]", *args_in: Any, **kwargs_in: Any) -> None:
        try:
            result = func(*args_in, **kwargs_in)
            queue_in.put(("result", result))
        except Exception as e:  # pylint: disable=broad-except
            queue_in.put(("exception", e))

    queue: "Queue[Any]" = Queue()
    thread = threading.Thread(target=wrapper, args=(queue, *args), kwargs=kwargs)
    thread.daemon = True  # ensures it won't block program exit
    thread.start()
    thread.join(timeout)

    if thread.is_alive():
        raise TimeOutError(f"Function '{func.__name__}' timed out after {timeout} seconds.")

    if queue.empty():
        raise RuntimeError(f"Function '{func.__name__}' did not return anything.")

    kind, payload = queue.get()
    if kind == "result":
        return payload
    if kind == "exception":
        raise payload

    raise ExceptionWithExitCode("Unexpected behaviour")


def catch_and_raise(
    custom_exception: Type[ExceptionWithExitCode],
) -> Callable[[...], Any]:
    """
    Decorator to catch an exception and re-brand it
    Parameters
    ----------
    custom_exception : Type of the exception to raise

    Returns
    -------

    """

    def decorator(func: Callable[[...], Any]) -> Callable[[...], Any]:
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return func(*args, **kwargs)
            except Exception as e:
                raise custom_exception(f"An error occurred in {func.__name__}: {e}") from e

        return wrapper

    return decorator


AllowedMultiplicity = Literal["exactly_one", "at_least_one", "more_than_one"]


def verify_multiplicity(in_list: Sized, multiplicity: AllowedMultiplicity | int) -> None:
    """
    Verify the multiplicity
    Parameters
    ----------
    in_list
    multiplicity

    Returns
    -------

    """
    if isinstance(multiplicity, str):
        if multiplicity == "exactly_one":
            if len(in_list) != 1:
                raise ValueError(
                    f"List should have exactly one element, found : {len(in_list)}",
                )
            return
        if multiplicity == "at_least_one":
            if len(in_list) == 0:
                raise ValueError("List should have at least one element, found 0")
            return
        if multiplicity == "more_than_one":
            if len(in_list) < 2:
                raise ValueError(
                    "List should have more than one element",
                )
            return
    if isinstance(multiplicity, int):
        number_of_res = int(multiplicity)
        if len(in_list) < number_of_res:
            raise ValueError(
                f"List should at least {number_of_res} while only {len(in_list)}",
            )
        return
    raise ValueError(
        "Unknown multiplicity value : exactly_one, at_least_one, more_than_one or a digit requested",
    )


def is_serializable(obj: object, method: str = "pickle") -> bool:
    """
    Check if an object is serializable and preserves equality after deserialization.

    Parameters
    ----------
    obj : any
        The object to test.
    method : str
        Serialization method: "pickle" or "json".

    Returns
    -------
    bool
        True if object is serializable and deserialized object is equal.
    """
    if method == "pickle":
        data = cloudpickle.dumps(obj)
        obj2 = cloudpickle.loads(data)
    elif method == "json":
        # JSON: serialize via __dict__ or a custom method if available
        if hasattr(obj, "to_json") and callable(obj.to_json):
            json_str = obj.to_json()
            if hasattr(obj.__class__, "from_json") and callable(obj.__class__.from_json):
                obj2 = obj.__class__.from_json(json_str)
            else:
                return False
        else:
            # fallback: serialize __dict__ for normal objects
            json_str = json.dumps(obj.__dict__)
            obj2 = obj.__class__(**json.loads(json_str))
    else:
        raise ValueError(f"Unknown method: {method}")

    # Compare objects
    return obj == obj2


@contextmanager
def change_working_dir(destination: None | Path | str) -> Generator[None, Any, None]:
    """
    Temporarily change the working directory if destination is local.
    Automatically returns to the previous directory afterward.
    """
    if destination is None:
        yield
        return
    destination = Path(destination)
    if not destination.exists():
        yield
        return
    prev_dir = os.getcwd()
    try:
        os.chdir(destination)
        yield
    finally:
        os.chdir(prev_dir)


def memory_to_mb(memory_str: str) -> float:
    """
    Convertit une string (ex: '8GiB', '500MB', '1024kb') en MB.
    Supporte KB, MB, GB, KiB, MiB, GiB (case insensitive).
    """

    pattern = re.match(r"^\s*([\d.]+)\s*([a-zA-Z]+)\s*$", memory_str)
    if not pattern:
        raise ValueError(f"invalid format: {memory_str}")

    value = float(pattern.group(1))
    unit = pattern.group(2).lower()

    conversion = {
        "b": 1 / (1024 * 1024),
        "kb": 1 / 1024,
        "kib": 1 / 1024,
        "mb": 1,
        "mib": 1,
        "gb": 1024,
        "gib": 1024,
        "tb": 1024 * 1024,
        "tib": 1024 * 1024,
    }

    if unit not in conversion:
        raise ValueError(f"Unité inconnue: {unit}")

    return value * conversion[unit]
