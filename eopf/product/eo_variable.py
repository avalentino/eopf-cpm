import copy
import os
from typing import (
    Any,
    Callable,
    Hashable,
    Iterator,
    Mapping,
    MutableMapping,
    Optional,
    Self,
    Union,
    cast,
)

import numpy as np
import xarray
from dask import array as da
from numpy.typing import DTypeLike
from xarray import DataArray
from xarray.core.types import ErrorOptionsWithWarn

from eopf.common.file_utils import AnyPath
from eopf.common.type_utils import Chunk
from eopf.config.config import EOConfiguration
from eopf.exceptions.errors import (
    EOVariableInvalidDimensionsError,
    EOVariableSubSetError,
)
from eopf.exceptions.warnings import MaskingWarning, ScalingWarning
from eopf.logging import EOLogging
from eopf.product.eo_mixins import EOVariableOperatorsMixin
from eopf.product.eo_object import EOObject

# EOVar attr names
VALID_MIN = "valid_min"
VALID_MAX = "valid_max"
FILL_VALUE = "fill_value"
ADD_OFFSET = "add_offset"
SCALE_FACTOR = "scale_factor"
DTYPE = "dtype"
LONG_NAME = "long_name"
STANDARD_NAME = "standard_name"
SHORT_NAME = "short_name"
COORDINATES = "coordinates"
UNITS = "units"
FLAG_VALUES = "flag_values"
FLAG_MASKS = "flag_masks"
FLAG_MEANINGS = "flag_meanings"
DIMENSIONS = "dimensions"

# EOVar valid attrs
VALID_ATTRS = [
    VALID_MIN,
    VALID_MAX,
    FILL_VALUE,
    ADD_OFFSET,
    SCALE_FACTOR,
    DTYPE,
    LONG_NAME,
    STANDARD_NAME,
    SHORT_NAME,
    COORDINATES,
    UNITS,
    FLAG_VALUES,
    FLAG_MASKS,
    FLAG_MEANINGS,
    DIMENSIONS,
    "_ARRAY_DIMENSIONS",  # this is a temporary fix, to be replaced with dimension attrs
]


class EOVariable(EOObject, EOVariableOperatorsMixin["EOVariable"]):
    """Wrapper around xarray.DataArray to provide Multi dimensional Array (Tensor)
    in earth observation context

    Parameters
    ----------
    name: str, optional
        name of this group
    data: any, optional
        any data accept by :obj:`xarray.DataArray`
    parent: EOProduct or EOGroup, optional
        parent to link to this group
    attrs: MutableMapping[str, Any], optional
        attributes to assign
    dims: tuple[str], optional
        dimensions to assign
    **kwargs: Any
        any arguments to construct an :obj:`xarray.DataArray`

    See Also
    --------
    xarray.DataArray
    """

    def __init__(
        self,
        name: str = "",
        data: Optional[Any] = None,
        parent: Optional["EOObject"] = None,
        attrs: Optional[MutableMapping[str, Any]] = None,
        dims: tuple[str, ...] = tuple(),
        **kwargs: Any,
    ):
        self.__logger = EOLogging().get_logger("eopf.product.eo_variable")
        eopf_config = EOConfiguration()
        # modify the flags for mask and scale if they come from accessors (passed through kwargs)
        if "mask_apply" in kwargs:
            self.mask_apply = kwargs["mask_apply"]
            kwargs.pop("mask_apply")
        else:
            self.mask_apply = eopf_config.get("product__mask_apply")
        if "scale_apply" in kwargs:
            self.scale_apply = kwargs["scale_apply"]
            kwargs.pop("scale_apply")
        else:
            self.scale_apply = eopf_config.get("product__scale_apply")

        # parse attrs to keep only valid ones
        attrs = self._parse_attrs(attrs)

        # automatically apply masking if necessary
        do_mask = False
        if attrs and (VALID_MIN in attrs or VALID_MAX in attrs or FILL_VALUE in attrs):
            do_mask = True
            valid_min = attrs.pop(VALID_MIN, None)
            valid_max = attrs.pop(VALID_MAX, None)
            fill_value = attrs.pop(FILL_VALUE, None)

        # automatically apply scaling if necessary
        do_scale = False
        if (attrs is not None) and (SCALE_FACTOR in attrs or ADD_OFFSET in attrs):
            do_scale = True
            scale_factor = attrs.pop(SCALE_FACTOR, None)
            add_offset = attrs.pop(ADD_OFFSET, None)

        existing_dims = attrs.pop(DIMENSIONS, None)  # ignore data.attrs as if it exists we prefer data.dims
        if isinstance(data, EOVariable):
            data = data._data  # xarray.DataArray
        if isinstance(data, xarray.DataArray):
            attrs = data.attrs | attrs  # prioritise attrs over data.attrs
        xda_data: xarray.DataArray
        if data is None:
            xda_data = xarray.DataArray(name=name, attrs=attrs, **kwargs)
        elif isinstance(data, xarray.DataArray):
            xda_data = data.copy()
            xda_data.attrs = attrs
        else:  # generic numpy/dask like array
            try:
                lazy_data = da.asarray(data)
            except NotImplementedError:
                # Some types of data don't support a method used by dask
                # when it ask the data size in order to choose the optimal chunk size.
                lazy_data = da.asarray(data, chunks=2000)
            xda_data = xarray.DataArray(data=lazy_data, name=name, attrs=attrs, **kwargs)
            if hasattr(data, "dtype"):
                xda_data = xda_data.astype(data.dtype)

        if not dims:
            dims = existing_dims or xda_data.dims  # type: ignore[assignment]
        if isinstance(dims, str):
            import ast

            # in some cases, the dims can be a string
            if dims.startswith("["):
                dims = ast.literal_eval(dims)
            else:
                dims = dims.split(" ")
        self._data: xarray.DataArray = xda_data

        # test if the given parent is an EOGroup
        from eopf.product.eo_group import EOGroup

        if parent is not None and not isinstance(parent, EOGroup):
            raise TypeError("Only eogroup accepted as parent of variable")

        EOObject.__init__(self, name, parent, dims=tuple(dims))

        # modify the final flags for the functions do_mask / do_scale
        # the flag may come from EOObject or from accessors
        self._kwargs["mask_apply"] = self.mask_apply
        self._kwargs["scale_apply"] = self.scale_apply

        if do_mask:
            self.mask(
                valid_min=valid_min,
                valid_max=valid_max,
                fill_value=fill_value,
                mask_apply=self._kwargs["mask_apply"],
            )

        if do_scale:
            self.scale(scale_factor=scale_factor, add_offset=add_offset, scale_apply=self._kwargs["mask_apply"])

    def _init_similar(self, data: xarray.DataArray) -> "EOVariable":
        import copy

        # we let our current data to work with their dimensions
        attrs = copy.deepcopy(self.attrs)
        attrs.pop(DIMENSIONS, None)
        dims = self.dims if len(data.shape) == len(self.dims) else tuple()
        return EOVariable(data=data, attrs=attrs, dims=dims)

    def assign_dims(self, dims: tuple[Hashable, ...]) -> None:
        dims = tuple(dims)
        if len(dims) != len(self._data.dims):
            raise EOVariableInvalidDimensionsError(
                f"Invalid number of dimensions : given {dims} while expected {len(self._data.dims)}.",
            )
        self._data = self._data.swap_dims(dict(zip(self._data.dims, dims)))
        super().assign_dims(dims)
        if isinstance(self._data, DataArray):
            current_dims = self._data.dims
            new_dims_dict = dict()
            for i in range(len(current_dims)):
                new_dims_dict[current_dims[i]] = dims[i]
            self._data.rename(new_dims_dict)

    def assign_coords(self, *args: Any, **kwargs: Any) -> "EOVariable":
        """
        Shortcut to assign on the underlying xarray
        """
        self._data.assign_coords(*args, **kwargs)
        return self

    def astype(self, dtype: DTypeLike, **kwargs: Any) -> "EOVariable":
        # kwargs are ignored for the moment, however in the future
        # they might be used
        return self._init_similar(self._data.data.astype(dtype))

    # docstr-coverage: inherited
    @property
    def attrs(self) -> dict[str, Any]:
        return self._data.attrs

    # docstr-coverage: inherited
    @property
    def coords(self) -> Any:
        return self._data.coords

    @property
    def chunksizes(self) -> Mapping[Any, tuple[int, ...]]:
        """
        Mapping from dimension names to block lengths for this dataarray's data, or None if
        the underlying data is not a dask array.

        Cannot be modified directly, but can be modified by calling .chunk().
        Differs from EOVariable.chunks because it returns a mapping of dimensions to chunk shapes
        instead of a tuple of chunk shapes.

        See Also
        --------
        EOVariable.chunk
        EOVariable.chunks
        """
        return self._data.chunksizes

    @property
    def chunks(self) -> Optional[tuple[tuple[int, ...], ...]]:
        """
        Tuple of block lengths for this dataarray's data, in order of dimensions, or None if
        the underlying data is not a dask array.

        See Also
        --------
        EOVariable.chunk
        EOVariable.chunksizes
        """
        return self._data.chunks

    @property
    def data(self) -> DataArray:
        return self._data

    @property
    def sizes(self) -> Mapping[Hashable, int]:
        """
        Ordered mapping from dimension names to lengths.
        Immutable.
        """
        return self._data.sizes

    @property
    def dtype(self) -> DTypeLike:
        return self._data.data.dtype

    @property
    def is_masked(self) -> bool:
        if VALID_MIN in self.attrs or VALID_MAX in self.attrs or FILL_VALUE in self.attrs:
            return True
        else:
            return False

    @property
    def is_scaled(self) -> bool:
        if ADD_OFFSET in self.attrs or SCALE_FACTOR in self.attrs:
            return True
        else:
            return False

    @property
    def ndim(self) -> int:
        return self.data.ndim

    @property
    def loc(self) -> "_LocIndexer":
        return _LocIndexer(self._init_similar(self._data))

    @property
    def shape(self) -> tuple[int, ...]:
        return self._data.shape

    def compute(self, **kwargs: Any) -> "EOVariable":
        """Manually triggers loading of this array's data from disk or a
        remote source into memory and return a new array. The original is
        left unaltered.

        Normally, it should not be necessary to call this method in user code,
        because all xarray functions should either work on deferred data or
        load_file data automatically. However, this method can be necessary when
        working with many file objects on disk.

        Parameters
        ----------
        **kwargs : dict
            Additional keyword arguments passed on to ``dask.compute``.

        See Also
        --------
        xarray.DataArray.compute
        dask.compute
        """
        return self._init_similar(self._data.compute(**kwargs))

    def graph(self, folder: Optional[AnyPath]) -> None:
        if folder is None and not EOConfiguration().has_value("dask__export_graphs"):
            # nothing to do
            return
        folder_out: str = EOConfiguration().dask__export_graphs if folder is None else folder.path
        da.asarray(self._data.data).visualize(
            filename=os.path.join(
                folder_out,
                self.product.name + "_" + self.path.replace(os.sep, "__") + "_" + self.name + ".svg",
            ),
        )

    def chunk(
        self,
        chunks: Optional[Chunk] = None,
        name_prefix: str = "eopf-",
        token: Optional[str] = None,
        lock: bool = False,
    ) -> "EOVariable":
        """Coerce this array's data into a dask arrays with the given chunks.
        If this variable is a non-dask array, it will be converted to dask
        array. If it's a dask array, it will be rechunked to the given chunk
        sizes.

        If neither chunks is not provided for one or more dimensions, chunk
        sizes along that dimension will not be updated; non-dask arrays will be
        converted into dask arrays with a single block.

        Parameters
        ----------
        chunks : int, tuple of int or mapping of hashable to int, optional
            Chunk sizes along each dimension, e.g., ``5``, ``(5, 5)`` or
            ``{'x': 5, 'y': 5}``.
        name_prefix : str, optional
            Prefix for the name of the new dask array.
        token : str, optional
            Token uniquely identifying this array.
        lock : optional
            Passed on to :py:func:`dask.array.from_array`, if the array is not
            already as dask array.

        Returns
        -------
        chunked : eopf.product.EOVariable
        """
        if chunks is None:
            chunks = {}
        if not isinstance(chunks, dict):
            self._data = self._data.chunk(chunks, name_prefix=name_prefix, token=token, lock=lock)
        else:
            chunk_size_by_dim: dict[Hashable, int] = dict()
            for dim, _ in self.sizes.items():
                if dim in chunks:
                    chunk_size_by_dim[dim] = chunks[str(dim)]
            self._data = self._data.chunk(chunk_size_by_dim, name_prefix=name_prefix, token=token, lock=lock)
        return self

    def mask(
        self,
        valid_min: Optional[np.number[Any]] = None,
        valid_max: Optional[np.number[Any]] = None,
        fill_value: Optional[np.number[Any]] = None,
        mask_apply: Optional[bool] = None,
    ) -> Self:
        """
        Mask the data of the current EOVar

        Parameters
        ----------
        valid_min : Optional[np.number[Any]]
            valid minimum value
        valid_max : Optional[np.number[Any]]
            valid maximum value
        fill_value : Optional[np.number[Any]]
            fill value
        mask_apply : Optional[bool]
            turn masking on or off

        """

        from eopf.product.utils.scale_mask_utils import mask_array

        if self.is_masked:
            # Masking not applied: the EOVar is already masked
            return self

        if mask_apply is None:
            eopf_config = EOConfiguration()
            mask_apply = eopf_config.get("product__mask_apply")

        if not mask_apply:
            self.__logger.warning("Masking not applied: mask_apply is False", MaskingWarning)
            return self

        # non numeric data types will not be masked
        if not np.issubdtype(self.dtype, np.number):
            self.__logger.warning("Masking not applied: the EOVar dtype is non numeric", MaskingWarning)
            return self

        # numpy default fill values are considered if not fill value is given
        if fill_value is None:
            fill_value = np.ma.default_fill_value(self._data.data)
        # fill_value min and max can not be NaN
        if fill_value is not None and np.isnan(fill_value):
            fill_value = None
        if valid_min is not None and np.isnan(valid_min):
            valid_min = None
        if valid_max is not None and np.isnan(valid_max):
            valid_max = None

        # mask the data
        self._data.data = mask_array(self._data.data, valid_min=valid_min, valid_max=valid_max, fill_value=fill_value)

        # update masked attrs
        if valid_min is not None:
            self.attrs[VALID_MIN] = valid_min
        if valid_max is not None:
            self.attrs[VALID_MAX] = valid_max
        if fill_value is not None:
            self.attrs[FILL_VALUE] = fill_value

        return self

    def scale(
        self,
        scale_factor: Optional[np.number[Any]] = None,
        add_offset: Optional[np.number[Any]] = None,
        scale_apply: Optional[bool] = None,
        target_dtype: Optional[np.dtype[Any]] = None,
    ) -> Self:
        """
        Scale the data of the current EOVar

        Parameters
        ----------
        scale_factor : Optional[np.number[Any]]
            valid minimum value
        add_offset : Optional[np.number[Any]]
            valid maximum value
        scale_apply : Optional[bool]
            toggle scaling on or off
        target_dtype : Optional[np.dtype[Any]]
            dtype of the scaled data
        """

        from eopf.product.utils.scale_mask_utils import scale_array, scale_val

        if self.is_scaled:
            # Scaling not applied: the EOVar is already scaled
            return self

        if scale_apply is None:
            eopf_config = EOConfiguration()
            scale_apply = eopf_config.get("product__scale_apply")

        if not scale_apply:
            # no scaling applied
            self.__logger.warning("Scaling not applied: scale_apply is False", ScalingWarning)
            return self

        # non numeric data types will not be scaled
        if not np.issubdtype(self.dtype, np.number):
            self.__logger.warning("Scaling not applied: the EOVar dtype is non numeric", ScalingWarning)
            return self

        # determine target_dtype
        if target_dtype is None:
            target_dtype = np.dtype(type(scale_factor))

        # scale the data
        self._data.data = scale_array(
            self._data.data,
            scale_factor=scale_factor,
            add_offset=add_offset,
            target_dtype=target_dtype,
        )

        # update scaled attrs
        if scale_factor:
            self.attrs[SCALE_FACTOR] = scale_factor
        if add_offset:
            self.attrs[ADD_OFFSET] = add_offset

        # update masked attrs
        if self.is_masked:
            if VALID_MIN in self.attrs:
                self.attrs[VALID_MIN] = scale_val(
                    val=self.attrs[VALID_MIN],
                    scale_factor=scale_factor,
                    add_offset=add_offset,
                    target_dtype=target_dtype,
                )

        if VALID_MAX in self.attrs:
            self.attrs[VALID_MAX] = scale_val(
                val=self.attrs[VALID_MAX],
                scale_factor=scale_factor,
                add_offset=add_offset,
                target_dtype=target_dtype,
            )

        if FILL_VALUE in self.attrs:
            self.attrs[FILL_VALUE] = scale_val(
                val=self.attrs[FILL_VALUE],
                scale_factor=scale_factor,
                add_offset=add_offset,
                target_dtype=target_dtype,
            )

        return self

    def unscale(
        self,
        scale_factor: Optional[np.number[Any]] = None,
        add_offset: Optional[np.number[Any]] = None,
        scale_apply: Optional[bool] = None,
        target_dtype: Optional[np.dtype[Any]] = None,
        remove_scale_attrs: bool = True,
    ) -> Self:
        """
        Un-scale the data of the current EOVar

        Parameters
        ----------
        scale_factor : Optional[np.number[Any]]
            valid minimum value
        add_offset : Optional[np.number[Any]]
            valid maximum value
        scale_apply : Optional[bool]
            toggle scaling on or off
        target_dtype : Optional[np.dtype[Any]]
            dtype of the scaled data
        remove_scale_attrs : bool
            toggle removing scale_factor and add_offset from EOVar attrs
        """
        from eopf.product.utils.scale_mask_utils import unscale_array, unscale_val

        if not self.is_scaled:
            # Unscaling not applied: the EOVar is not scaled
            return self

        if scale_apply is None:
            eopf_config = EOConfiguration()
            scale_apply = eopf_config.get("product__scale_apply")

        if not scale_apply:
            # no unscaling applied
            self.__logger.warning("Unscaling not applied: the EOVar apply_scale is False", ScalingWarning)
            return self

        # non numeric data types will not be scaled
        if not np.issubdtype(self.dtype, np.number):
            self.__logger.warning("Unscaling not applied: the EOVar dtype is non numeric", ScalingWarning)
            return self

        # determine scale factor
        if scale_factor is None and SCALE_FACTOR in self.attrs:
            scale_factor = self.attrs[SCALE_FACTOR]

        # determine offset
        if add_offset is None and ADD_OFFSET in self.attrs:
            add_offset = self.attrs[ADD_OFFSET]

        # determine target_dtype
        if target_dtype is None and DTYPE in self.attrs:
            target_dtype = self.attrs[DTYPE]

        # unscale the data
        self._data.data = unscale_array(
            self._data.data,
            scale_factor=scale_factor,
            add_offset=add_offset,
            target_dtype=target_dtype,
        )

        # when writing to disk the attrs should be kept
        if remove_scale_attrs:
            # pop scaling attrs from eovar attrs
            self.attrs.pop(SCALE_FACTOR, None)
            self.attrs.pop(ADD_OFFSET, None)

        # unscale mask attrs
        if self.is_masked:
            if VALID_MIN in self.attrs:
                self.attrs[VALID_MIN] = unscale_val(
                    val=self.attrs[VALID_MIN],
                    scale_factor=scale_factor,
                    add_offset=add_offset,
                    target_dtype=target_dtype,
                )

            if VALID_MAX in self.attrs:
                self.attrs[VALID_MAX] = unscale_val(
                    val=self.attrs[VALID_MAX],
                    scale_factor=scale_factor,
                    add_offset=add_offset,
                    target_dtype=target_dtype,
                )

            if FILL_VALUE in self.attrs:
                self.attrs[FILL_VALUE] = unscale_val(
                    val=self.attrs[FILL_VALUE],
                    scale_factor=scale_factor,
                    add_offset=add_offset,
                    target_dtype=target_dtype,
                )

        return self

    def map_chunk(
        self,
        func: Callable[..., xarray.DataArray],
        *args: Any,
        template: Optional[xarray.DataArray] = None,
        **kwargs: Any,
    ) -> "EOVariable":
        """
        Apply a function to each chunk of this EOVariable.

        .. warning::
            This method is based on the experimental method ``DataArray.map_blocks`` and its signature may change.

        Parameters
        ----------
        func : callable
            User-provided function that accepts a DataArray as its first
            parameter. The function will receive a subset or 'block' of this EOVariable (see below),
            corresponding to one chunk along each chunked dimension. ``func`` will be
            executed as ``func(subset_dataarray, *subset_args, **kwargs)``.
            This function must return either a single EOVariable.
            This function cannot add a new chunked dimension.
        args : sequence
            Passed to func after unpacking and subsetting any eovariable objects by blocks.
            eovariable objects in args must be aligned with this object, otherwise an error is raised.
        kwargs : mapping
            Passed verbatim to func after unpacking. eovariable objects, if any, will not be
            subset to blocks. Passing dask collections in kwargs is not allowed.
        template : DataArray or Dataset, optional
            eovariable object representing the final result after compute is called. If not provided,
            the function will be first run on mocked-up data, that looks like this object but
            has sizes 0, to determine properties of the returned object such as dtype,
            variable names, attributes, new dimensions and new indexes (if any).
            ``template`` must be provided if the function changes the size of existing dimensions.
            When provided, ``attrs`` on variables in `template` are copied over to the result. Any
            ``attrs`` register_requested_parameter by ``func`` will be ignored.

        Returns
        -------
        A single DataArray or Dataset with dask backend, reassembled from the outputs of the
        function.

        See Also
        --------
        dask.array.map_blocks, xarray.apply_ufunc, xarray.Dataset.map_blocks, xarray.DataArray.map_blocks
        """
        self._data = self._data.map_blocks(func, args, kwargs, template=template)
        return self

    def isel(
        self,
        indexers: Optional[Mapping[Any, Any]] = None,
        drop: bool = False,
        missing_dims: ErrorOptionsWithWarn = "raise",
        **indexers_kwargs: Any,
    ) -> "EOVariable":
        """Return a new EOVariable whose data is given by integer indexing
        along the specified dimension(s).

        Parameters
        ----------
        indexers : dict, optional
            A dict with keys matching dimensions and values given
            by integers, slice objects or arrays.
            indexer can be a integer, slice, array-like or EOVariable.
            If EOVariables are passed as indexers, xarray-style indexing will be
            carried out.
            One of indexers or indexers_kwargs must be provided.
        drop : bool, optional
            If ``drop=True``, drop coordinates_dict variables indexed by integers
            instead of making them scalar.
        missing_dims : {"raise", "warn", "ignore"}, default: "raise"
            What to do if dimensions that should be selected from are not present in the
            EOVariable:
            - "raise": raise an exception
            - "warn": raise a warning, and ignore the missing dimensions
            - "ignore": ignore the missing dimensions
        **indexers_kwargs : {dim: indexer, ...}, optional
            The keyword arguments form of ``indexers``.

        See Also
        --------
        DataArray.sel
        DataArray.isel
        EOVariable.sel
        """
        if indexers is None:
            indexers = {}
        return self._init_similar(
            self._data.isel(
                indexers=indexers,
                drop=drop,
                missing_dims=missing_dims,
                **indexers_kwargs,
            ),
        )

    def persist(self, **kwargs: Any) -> "EOVariable":
        """Trigger computation in constituent dask arrays
        This keeps them as dask arrays but encourages them to keep data in
        memory.  This is particularly useful when on a distributed machine.
        When on a single machine consider using ``.compute()`` instead.

        Parameters
        ----------
        **kwargs : dict
            Additional keyword arguments passed on to ``dask.persist``.

        See Also
        --------
        xarray.Dataset.persist
        dask.persist
        """
        return self._init_similar(self._data.persist(**kwargs))

    def sel(
        self,
        indexers: Optional[Mapping[Any, Any]] = None,
        method: Optional[str] = None,
        tolerance: Any = None,
        drop: bool = False,
        **indexers_kwargs: Any,
    ) -> "EOVariable":
        """Return a new EOVariable whose data is given by selecting index
        labels along the specified dimension(s).
        In contrast to `EOVariable.isel`, indexers for this method should use
        labels instead of integers.

        Under the hood, this method is powered by using pandas's powerful Index
        objects. This makes label based indexing essentially just as fast as
        using integer indexing.
        It also means this method uses pandas's (well documented) logic for
        indexing. This means you can use string shortcuts for datetime indexes
        (e.g., '2000-01' to select all values in January 2000). It also means
        that slices are treated as inclusive of both the start and stop values,
        unlike normal Python indexing.

        .. warning::

          Do not try to assign values when using any of the indexing methods
          ``isel`` or ``sel``::

            da = xr.EOVariable([0, 1, 2, 3], dims=['x'])
            # DO NOT do this
            da.isel(x=[0, 1, 2])[1] = -1

          Assigning values with the chained indexing using ``.sel`` or
          ``.isel`` fails silently.

        Parameters
        ----------
        indexers : dict, optional
            A dict with keys matching dimensions and values given
            by scalars, slices or arrays of tick labels. For dimensions with
            multi-index, the indexer may also be a dict-like object with keys
            matching index level names.
            If EOVariables are passed as indexers, xarray-style indexing will be
            carried out.
            One of indexers or indexers_kwargs must be provided.
        method : {None, "nearest", "pad", "ffill", "backfill", "bfill"}, optional
            Method to use for inexact matches:
            * None (default): only exact matches
            * pad / ffill: propagate last valid index value forward
            * backfill / bfill: propagate next valid index value backward
            * nearest: use nearest valid index value
        tolerance : optional
            Maximum distance between original and new labels for inexact
            matches. The values of the index at the matching locations must
            satisfy the equation ``abs(index[indexer] - target) <= tolerance``.
        drop : bool, optional
            If ``drop=True``, drop coordinates_dict variables in `indexers` instead
            of making them scalar.
        **indexers_kwargs : {dim: indexer, ...}, optional
            The keyword arguments form of ``indexers``.
            One of indexers or indexers_kwargs must be provided.

        Returns
        -------
        obj : EOVariable
            A new EOVariable with the same contents as this EOVariable, except the
            data and each dimension is indexed by the appropriate indexers.
            If indexer EOVariables have coordinates_dict that do not conflict with
            this object, then these coordinates_dict will be attached.
            In general, each array's data will be a view of the array's data
            in this EOVariable, unless vectorized indexing was triggered by using
            an array indexer, in which case the data will be a copy.

        See Also
        --------
        DataArray.isel
        DataArray.sel
        EOVariable.isel
        """

        sel_data = self._data.sel(
            indexers,
            method,
            tolerance,
            drop,
            **indexers_kwargs,
        )

        return self._init_similar(sel_data)

    def plot(self, **kwargs: dict[Any, Any]) -> None:
        """Wrapper around the xarray plotting functionality.

        Parameters
        ----------
        The parameters MUST follow the xarray.DataArray.plot() options.

        See Also
        --------
        DataArray.plot
        """

        try:
            self._data.plot(**kwargs)
        except Exception as e:
            self.__logger.warning(f"Cannot display plot. Error {e}")

    def _subset_one_dim(
        self,
        dim_name: str,
        subset: slice,
    ) -> Any:
        dimension = self.attrs["_ARRAY_DIMENSIONS"].index(dim_name)
        if dimension <= 4:
            data = self._data.data[tuple([*[slice(None)] * dimension, subset])]
        else:
            raise EOVariableSubSetError(f"too many dimensions in variable {self.name} for subset")
        return data

    def _subset_variable_x_and_y(self, region: tuple[int, int, int, int]) -> "EOVariable":
        x, y, width, height = region
        return self._init_similar(
            self._data.data[slice(x, x + width), slice(y, y + height)].rechunk(self._data.data.chunksize),
        )

    def _subset_variable_x_or_y(
        self,
        region: tuple[int, int, int, int],
        dim_names_y_x: tuple[str, str],
    ) -> "EOVariable":
        x, y, width, height = region
        try:
            data = self._subset_one_dim(dim_names_y_x[1], slice(y, y + height))
        except ValueError:
            try:
                data = self._subset_one_dim(dim_names_y_x[0], slice(x, x + width))
            except ValueError:
                raise EOVariableSubSetError(f"cannot find dimension {dim_names_y_x} in variable {self.name}")
        return self._init_similar(data._data.data.rechunk(self._data.data.chunksize))

    def subset(
        self,
        region: tuple[int, int, int, int],
        reference: Optional[Union[str, "EOVariable"]] = "",
    ) -> "EOVariable":
        """
        Creates a spatial subset and/or band subset of this EOVariable.

        Parameters
        ----------
        region: tuple
            pixel region as string x,y,w,h, w,h positive
        reference: str
            short name of measurement variable to be used for the geometry, optional

        Returns
        -------
        New EOGroup with selected extent and/or measurement variables
        """
        ref_var: Optional[EOVariable]
        if isinstance(reference, str) and reference:
            ref_var = cast(EOVariable, self.product[reference])
        elif isinstance(reference, EOVariable):
            ref_var = reference
        else:
            ref_var = self

        dim_names = ref_var.attrs["_ARRAY_DIMENSIONS"]
        if self.sizes == ref_var.sizes:
            return self._subset_variable_x_and_y(region)
        elif dim_names[0] in self.sizes or dim_names[1] in self.sizes:
            return self._subset_variable_x_or_y(region, dim_names)
        else:
            return self._init_similar(self._data.data)

    def update_attrs(self, attrs: dict[str, Any]) -> None:
        """Update EOVar attrs and apply masking and scaling if necessary"""
        # keep only valid attrs
        attrs = self._parse_attrs(attrs)

        # automatically apply masking if necessary
        do_mask = False
        if attrs and (VALID_MIN in attrs or VALID_MAX in attrs or FILL_VALUE in attrs):
            do_mask = True
            valid_min = attrs.pop(VALID_MIN, None)
            valid_max = attrs.pop(VALID_MAX, None)
            fill_value = attrs.pop(FILL_VALUE, None)

        # automatically apply scaling if necessary
        do_scale = False
        if (attrs is not None) and (SCALE_FACTOR in attrs or ADD_OFFSET in attrs):
            do_scale = True
            scale_factor = attrs.pop(SCALE_FACTOR, None)
            add_offset = attrs.pop(ADD_OFFSET, None)

        super().update_attrs(attrs)

        if do_mask:
            self.mask(
                valid_min=valid_min,
                valid_max=valid_max,
                fill_value=fill_value,
                mask_apply=self._kwargs["mask_apply"],
            )

        if do_scale:
            self.scale(scale_factor=scale_factor, add_offset=add_offset, scale_apply=self._kwargs["scale_apply"])

    def __getitem__(self, key: Any) -> "EOVariable":
        data = self._data[key]
        return self._init_similar(data)

    def __setitem__(self, key: Any, value: Any) -> None:
        self._data[key] = value

    def __delitem__(self, key: Any) -> None:
        del self._data[key]

    def __iter__(self) -> Iterator["EOVariable"]:
        for data in self._data:
            yield EOVariable(data.name, data)

    def __len__(self) -> int:
        return len(self._data)

    def __str__(self) -> str:
        attrs = [f"    {key}: {value}" for key, value in self.attrs.items() if key != DIMENSIONS]
        if attrs:
            attributes = "\n".join(["Attributes:", *attrs])
        else:
            attributes = ""
        return "\n".join(
            [
                f"<eopf.product.EOVariable {self.path}>",
                "Data:",
                f"    {self._data.data}",
                f"    {self._data.coords.__str__()}",
                *filter(lambda x: x != "", [attributes]),
            ],
        )

    def __repr__(self) -> str:
        return str(self)

    def __copy__(self) -> "EOObject":
        cls = type(self)
        new_instance = cls.__new__(cls)
        new_instance.__dict__.update(self.__dict__)
        return new_instance

    def __deepcopy__(self, memo: dict[int, Any]) -> "EOVariable":
        new_var = EOVariable(
            self.name,
            copy.deepcopy(self.data),
            attrs=copy.deepcopy(self.attrs),
            dims=copy.deepcopy(self.dims),
        )
        memo[id(self)] = new_var
        return new_var

    def _repr_html_(self) -> str:
        """Returns the html representation of the current variable displaying the tree."""
        from eopf.product.rendering import renderer

        return renderer("variable.html", variable=self)

    def _parse_attrs(self, attrs: Optional[MutableMapping[str, Any]]) -> dict[str, Any]:
        """Parse attrs to keep only valid ones and allow attrs operations"""

        # attrs coming from zarr are read-only
        # hence we convert them to dict to be able to manipulate them
        attrs = dict(attrs) if attrs is not None else {}

        # removed non CF standard attrs
        # determine which attrs are not valid
        attrs_to_pop = []
        for k in attrs.keys():
            if k not in VALID_ATTRS:
                attrs_to_pop.append(k)

        # pop the non valid attrs
        for k in attrs_to_pop:
            attrs.pop(k)
        if len(attrs_to_pop) > 0:
            # TBD need to revisit accessor such that they do not retrieve attrs from legagy files
            # warn(
            #     (
            #         f"Ignored attribute{'s' if len(attrs_to_pop) > 1 else ''}: {', '.join(attrs_to_pop)}. "
            #         f"Please use one of {', '.join(VALID_ATTRS)}"
            #     ),
            #     IgnoredAttribute,
            # )
            pass
        return attrs


class _LocIndexer:
    __slots__ = ("variable",)

    def __init__(self, variable: EOVariable):
        self.variable = variable

    def __getitem__(self, key: Any) -> EOVariable:
        return EOVariable(self.variable.name, self.variable._data.loc[key])

    def __setitem__(self, key: Any, value: Any) -> None:
        self.variable._data[key] = value
