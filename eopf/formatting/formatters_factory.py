from functools import wraps
from re import compile
from typing import Any, Callable, Optional, TypeVar, Union

from eopf.exceptions import FormattingDecoratorMissingUri
from eopf.exceptions.warnings import FormatterAlreadyRegistered
from eopf.formatting.abstract import EOAbstractFormatter


class EOFormatterFactory(object):
    """
    Factory for formatters

    Parameters
    ----------
    default_formatters: bool
        If True the default way of registering formatters are used

    Attributes
    ----------
    formatters: dict[str, type[EOAbstractFormatter]]
        dictionary of formatters

    Examples
    ----------
    >>> def get_the_data(path):
    ...     ...
    >>> def formatter_func():
    >>>     formatter, path = EOFormatterFactory().get_formatter("to_str(/tmp/some_file.nc)")
    >>>     the_data = get_the_data(path)
    >>>     if formatter:
    ...         return formatter(the_data)
    >>>     return the_data
    """

    def __init__(self, default_formatters: bool = True) -> None:
        self._formatters: dict[str, type[EOAbstractFormatter]] = dict()
        if default_formatters:
            from eopf.formatting.basic_formatters import (
                IsOptional,
                Text,
                ToBbox,
                ToBool,
                ToFloat,
                ToInt,
                ToNanom,
                ToStr,
            )
            from eopf.formatting.date_formatters import ToISO8601, ToUNIXTimeSLSTRL1
            from eopf.formatting.geometry_formatters import ToBbox, ToGeoJson
            from eopf.formatting.misc_formatters import Text, ToImageSize
                ToISO8601,
                ToNanom,
                ToStr,
                ToUNIXTimeSLSTRL1,
            )
            from eopf.formatting.xml_formatters import (
                ToBands,
                ToDetectors,
                ToList,
                ToListStr,
                ToMean,
                ToProcessingHistory,
                ToSlicedBbox,
                ToSlicedGeoJson,
            )

            self.register_formatter(ToStr)
            self.register_formatter(ToFloat)
            self.register_formatter(ToNanom)
            self.register_formatter(ToBool)
            self.register_formatter(ToUNIXTimeSLSTRL1)
            self.register_formatter(ToISO8601)
            self.register_formatter(ToBbox)
            self.register_formatter(ToGeoJson)
            self.register_formatter(ToInt)
            self.register_formatter(Text)
            self.register_formatter(ToImageSize)
            self.register_formatter(IsOptional)
            self.register_formatter(ToBands)
            self.register_formatter(ToMean)
            self.register_formatter(ToDetectors)
            self.register_formatter(ToList)
            self.register_formatter(ToProcessingHistory)
            self.register_formatter(ToSlicedGeoJson)
            self.register_formatter(ToSlicedBbox)
            self.register_formatter(ToListStr)
        else:
            # to implement another logic of importing formatters
            pass

    def register_formatter(self, formatter: type[EOAbstractFormatter]) -> None:
        """
        Function to register new formatters

        Parameters
        ----------
        formatter: type[EOAbstractFormatter]
            a formatter
        """
        formatter_name = str(formatter.name)
        if formatter_name in self._formatters.keys():
            raise FormatterAlreadyRegistered(f"{formatter_name} already registered")
        self._formatters[formatter_name] = formatter

    def get_formatter(
        self,
        path: Any,
    ) -> tuple[Union[str, None], Optional[EOAbstractFormatter], Any]:
        """
        Function retrieves a formatter and path without the formatter pattern

        Parameters
        ----------
        path: Any
            a path to an object/file

        Returns
        ----------
        tuple[Union[str, None], Union[Callable[[EOAbstractFormatter], Any], None], Any]:
            A tuple containing the formatter name, the formatting method and
            a the path (without the formatter name)
        """

        # try to get a string representation of the path
        try:
            str_repr = str(path)
        except:  # noqa
            # path can not be searched and is passed to the reader/accessor as is
            return None, None, path

        # build regex expression for formatters
        registered_formaters = "|".join(self._formatters.keys())
        regex = compile("^(.+:/{2,})?(%s)\\((.+)\\)" % registered_formaters)
        # check if regex matches
        m = regex.match(str_repr)
        if m:
            prefix = m[1]
            formatter_name = m[2]
            inner_path = m[3]

            if prefix:
                return formatter_name, self._formatters[formatter_name](), prefix + inner_path
            else:
                return formatter_name, self._formatters[formatter_name](), inner_path

        else:
            # no formatter pattern found
            return None, None, path


def formatable_func(fn: Callable[[Any], Any]) -> Any:
    """Decorator function used to allow formatting of the return

    Parameters
    ----------
    fn: Callable[[Any], Any]
        callable function

    Returns
    -------
    Any: formatted return of the wrapped function

    Examples
    --------
    >>> @formatable
    >>> def get_data(key, a_float):
    ...     unformatted_data = read_data(key)
    ...     return unformatted_data * a_float
    >>> ret = get_data('to_float(/tmp/data.nc)', a_float=3.14)
    """

    @wraps(fn)
    def wrap(*args: Any, **kwargs: Any) -> Any:
        """Any function that received a path, url or key can be formatted"""

        if not len(args) >= 1:
            raise FormattingDecoratorMissingUri("The decorated function does not contain a URI")

        # parse the path, which should always be the first argument
        _, formatter, formatter_stripped_uri = EOFormatterFactory().get_formatter(args[0])

        # replace the first argument with the formatter_stripped_uri
        lst_args = list(args)
        lst_args[0] = formatter_stripped_uri
        new_args = tuple(lst_args)

        # call the decorated function
        decorated_func_ret = fn(*new_args, **kwargs)
        if formatter is not None:
            return formatter.format(decorated_func_ret)
        return decorated_func_ret

    return wrap


CALLABLE_TYPE = TypeVar("CALLABLE_TYPE", bound="Callable[..., Any]")


class formatable_method:
    """Decorator class to allow class methods to allow formatting of the return\

    Parameters
    ----------
    fn: Callable[[Any], Any]
        a method of class which has a return

    Attributes
    ----------
    fn: Callable[[Any], Any]
        a method of class which has a return
    parent_obj: Any
        the object corresponding to the decorated method

    Examples
    --------
    >>> class example(object):
    ...     def __init__(self, val:int):
    ...         self.d: Dict[str, int] = {"a_val": val}
    ...
    ...     @formatable_method
    ...     def get_val(self, url: str):
    ...         return self.d[url]
    >>> ex = example(2)
    >>> ex.get_val("to_str(a_val)")
    """

    def __init__(self, decorator_factory: Optional[EOFormatterFactory] = None, formatable: bool = True) -> None:
        self.formatable = formatable
        if decorator_factory:
            self.decorator_factory = decorator_factory
        else:
            self.decorator_factory = EOFormatterFactory()

    def __call__(self, fn: CALLABLE_TYPE) -> CALLABLE_TYPE:
        def inner(this: Any, formatable: str, *args: list[Any], **kwargs: dict[str, Any]) -> Any:
            # parse the path, which should always be the first argument
            _, formatter, formatter_stripped_uri = self.decorator_factory.get_formatter(formatable)
            # replace the first argument with the formatter_stripped_uri

            # call the decorated function
            decorated_method_ret = fn(this, formatter_stripped_uri, *args, **kwargs)
            if self.formatable and formatter is not None:
                return formatter.format(decorated_method_ret)

            return decorated_method_ret

        return inner  # type: ignore


class reverse_formatable_method:
    """Decorator class to allow class methods to reverse the formatting of the return\

    Parameters
    ----------
    fn: Callable[[Any], Any]
        a method of class which has a return

    Attributes
    ----------
    fn: Callable[[Any], Any]
        a method of class which has a return
    parent_obj: Any
        the object corresponding to the decorated method

    Examples
    --------
    >>> class example(object):
    ...     def __init__(self, val:int):
    ...         self.d: Dict[str, int] = {"a_val": val}
    ...
    ...     @reverse_formatable_method
    ...     def set_val(self, url: str):
    ...         return self.d[url]
    >>> ex = example(2)
    >>> ex.set_val("to_str(a_val)")
    """

    def __init__(self, decorator_factory: Optional[EOFormatterFactory] = None, formatable: bool = True) -> None:
        self.formatable = formatable
        if decorator_factory:
            self.decorator_factory = decorator_factory
        else:
            self.decorator_factory = EOFormatterFactory()

    def __call__(self, fn: CALLABLE_TYPE) -> CALLABLE_TYPE:
        def inner(this: Any, formatable: str, arg_to_reverse: Any, *args: list[Any], **kwargs: dict[str, Any]) -> Any:
            # parse the path, which should always be the first argument
            _, formatter, formatter_stripped_uri = self.decorator_factory.get_formatter(formatable)
            # replace the first argument with the formatter_stripped_uri
            if self.formatable and formatter is not None:
                arg_to_reverse = formatter.reverse_format(arg_to_reverse)
            # call the decorated function
            decorated_method_ret = fn(this, formatter_stripped_uri, arg_to_reverse, *args, **kwargs)

            return decorated_method_ret

        return inner  # type: ignore


class unformatable_method(formatable_method):
    """Decorator class to allow class methods to ignore formatting of the return\

    Parameters
    ----------
    fn: Callable[[Any], Any]
        a method of class which has a return

    Attributes
    ----------
    fn: Callable[[Any], Any]
        a method of class which has a return
    parent_obj: Any
        the object corresponding to the decorated method

    Examples
    --------
    >>> class example(object):
    ...     def __init__(self, val:int):
    ...         self.d: Dict[str, int] = {"a_val": val}
    ...
    ...     @unformatable_method
    ...     def get_val(self, url: str):
    ...         return self.d[url]
    >>> ex = example(2)
    >>> ex.get_val("to_str(a_val)")
    """

    def __init__(
        self,
        decorator_factory: Optional[EOFormatterFactory] = None,
        formatable: bool = False,
    ) -> None:
        super().__init__(decorator_factory, formatable)
