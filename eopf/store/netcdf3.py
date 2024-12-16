import os
from ast import literal_eval
from pathlib import PurePosixPath
from typing import Any, Dict, Iterator, MutableMapping, Optional, Union

import netCDF4 as nc

from eopf.common.constants import OpeningMode
from eopf.common.file_utils import AnyPath
from eopf.exceptions.errors import EONetCDFStoreError, EOStoreProductAlreadyExistsError
from eopf.exceptions.warnings import EONetCDFStoreWarning
from eopf.product import EOContainer, EOGroup, EOProduct, EOVariable
from eopf.product.eo_object import EOObject
from eopf.store.abstract import EOProductStore
from eopf.store.store_factory import EOStoreFactory

NETCDF_PRODUCT_FORMAT = "netcdf"
ROOT_PATH = PurePosixPath("/")


# Warning : do not remove this is the factory registry mecanism
@EOStoreFactory.register_store(NETCDF_PRODUCT_FORMAT)
class EONetCDFStore3(EOProductStore):

    EXTENSION = ".nc"

    def __init__(self, url: str | AnyPath, *args: Any, **kwargs: Any) -> None:
        super().__init__(url, *args, **kwargs)
        self._root_ds: Optional[nc.Dataset] = None

    def open(self, mode: OpeningMode = OpeningMode.OPEN, **kwargs: Any) -> "EOProductStore":
        """Open the store in the given mode

        Parameters
        ----------
        mode: str, optional
            mode to open the store
        **kwargs: Any
            extra kwargs of open on library used
        """
        super().open(mode, **kwargs)
        return self

    def load(self, name: str = "", **kwargs: Dict[str, Any]) -> Union["EOProduct", "EOContainer"]:
        """
        Load an entire hierarchy of EOObj.
        Since all variables are dask lazy loaded elements this should be fast

        """
        return EOProduct("TBD")

    def load_container(self, name: str = "", **kwargs: Any) -> "EOContainer":
        """
        Creates and returns an EOContainer

        Parameters
        ----------
        name: str
            Name of the EOContainer
        kwargs:
            eop_kwargs: EOProduct init kwargs
            open_kwargs: kwargs for the open function, if open is not called previously

        Raises
        -------
        StoreLoadFailure

        Returns
        -------
        EOContainer
        """
        return EOContainer("TBD")

    def write_attrs(self, group_path: str, attrs: MutableMapping[str, Any]) -> None:
        """Update attrs in the store

        Parameters
        ----------
        group_path: str
            path of the object to write attributes
        attrs: MutableMapping[str, Any], optional
            dict like representation of attributes to write

        Raises
        ------
        StoreNotOpenError
            If the store is closed
        """
        self.check_is_opened()

    def _get_eopf_category(self, ds: nc.Dataset) -> Optional[str]:
        try:
            serialised_other_metadata = ds.getncattr["other_metadata"]
            other_metadata: MutableMapping[str, Any] = self._decode_attrs(serialised_other_metadata)
            return other_metadata.get("eopf_category", None)
        except (AttributeError,):
            return None

    def is_group(self, path: str) -> bool:
        """Check if the given path under root corresponding to a group representation

        Parameters
        ----------
        path: str
            path to check

        Returns
        -------
        bool
            it is a group representation or not
        """
        if self._root_ds is None:
            return False

        try:
            val = self._root_ds[path]
            if (isinstance(val, nc.Dataset)) and (self._get_eopf_category(val) is None):
                return True

            return False

        except KeyError:
            return False

    def is_product(self, path: str) -> bool:
        """Check if the given path under root corresponding to a product representation

        Parameters
        ----------
        path: str
            path to check

        Returns
        -------
        bool
            it is a product representation or not

        """
        if self._root_ds is None:
            return False

        try:
            val = self._root_ds[path]
            if (isinstance(val, nc.Dataset)) and (self._get_eopf_category(val) == "eoproduct"):
                return True

            return False

        except KeyError:
            return False

    def is_variable(self, path: str) -> bool:
        """Check if the given path under root corresponding to a variable representation

        Parameters
        ----------
        path: str
            path to check

        Returns
        -------
        bool
            it is a variable representation or not

        Raises
        ------
        StoreNotOpenError
            If the store is closed
        """
        if self._root_ds is None:
            return False

        try:
            val = self._root_ds[path]
            if isinstance(val, nc._netCDF4.Variable):
                return True

            return False

        except KeyError:
            return False

    def iter(self, path: str) -> Iterator[str]:
        """No functionality"""
        return iter([""])

    @staticmethod
    def guess_can_read(file_path: str | AnyPath, **kwargs: Any) -> bool:
        """The given file path is readable or not by this store

        Parameters
        ----------
        storage_options
        file_path: str
            File path to check

        Returns
        -------
        bool
        """
        fspath = AnyPath.cast(file_path, **kwargs.get("storage_options", {}))
        if fspath.suffix == EONetCDFStore3.EXTENSION:
            return True
        return False

    @staticmethod
    def is_valid_url(file_path: str | AnyPath, **kwargs: Any) -> bool:
        """
        Test if the file_path exists

        Parameters
        ----------
        file_path : path to test

        Returns
        -------
        yes or not the path is a valid filename. Default all invalid

        """
        file_fspath: AnyPath = AnyPath.cast(file_path, **kwargs.get("storage_options", {}))
        if file_fspath.exists():
            return True
        else:
            return False

    @staticmethod
    def _encode_attrs(attrs: MutableMapping[str, Any]) -> str:
        """Encode eoobj attrs as string
        Note that dtypes will be lost.

        Parameters
        ----------
        attrs : MutableMapping[str, Any]
            attributes

        Returns
        -------
        str

        Raises
        -------
        EONetCDFStoreError

        """
        try:
            return str(attrs)
        except Exception as err:
            raise EONetCDFStoreError(f"Can not encode attrs due to: {err}")

    @staticmethod
    def _decode_attrs(attrs: str) -> MutableMapping[str, Any]:
        """Decode encoded attrs as MutableMapping

        Parameters
        ----------
        attrs : str
            attributes in string representation

        Returns
        -------
        MutableMapping[str, Any]

        Raises
        -------
        EONetCDFStoreError

        """

        try:
            return literal_eval(attrs)
        except Exception as err:
            raise EONetCDFStoreError(f"Can not decode attrs due to: {err}")

    def _write_eov(
        self,
        eo_obj: EOVariable,
        parent_ds: nc.Dataset,
        eo_path: PurePosixPath,
    ) -> None:
        """Write EOVariable as netCDF4 variable

        Parameters
        ----------
        eo_path : PurePosixPath
        eo_obj: EOVariable
        parent_ds: nc.Dataset

        Raises
        -------
        EONetCDFStoreError

        """
        try:
            if eo_path == ROOT_PATH:
                # set dataset dimensions from EOVar dimensions
                for dim_name, dim_size in eo_obj.data.sizes.items():
                    parent_ds.createDimension(dim_name, dim_size)

            var_name = eo_obj.name
            if "fill_value" in eo_obj.attrs:
                # netCDF4 uses _FillValue attr instead of fill_value as defined in EOVariables
                # hence, we need to explicitly pass fill_value as parameter to variable creation
                fill_value = eo_obj.attrs["fill_value"]
            else:
                fill_value = None
            var = parent_ds.createVariable(
                varname=var_name,
                datatype=eo_obj.dtype,
                dimensions=eo_obj.dims,
                fill_value=fill_value,
                compression="zlib",
                complevel=3,
            )
            # set the attrs
            for k in eo_obj.attrs:
                var.setncattr(k, eo_obj.attrs[k])
            # set the data
            var[:] = eo_obj.data.data.compute()

        except Exception as err:
            raise EONetCDFStoreError(f"Can not write EOVariable {var_name} as netCDF4 variable due to: {err}")

    def _write_eog(
        self,
        eo_obj: EOGroup,
        root_ds: nc.Dataset,
        eo_path: PurePosixPath,
    ) -> None:
        """Write EOGroup as netCDF4 Group

        Parameters
        ----------
        eo_path : PurePosixPath
        eo_obj: EOGroup
        root_ds: nc.Dataset

        Raises
        -------
        EONetCDFStoreError

        """

        try:
            # create group
            if eo_path == ROOT_PATH:
                cur_ds: nc.Dataset = root_ds
            else:
                cur_ds = root_ds.createGroup(os.path.basename(eo_path))

            # set group attrs
            for k in eo_obj.attrs:
                encoded_attr_value = self._encode_attrs(eo_obj.attrs[k])
                cur_ds.setncattr(k, encoded_attr_value)

            # set group dimensions
            for dim_name, dim_size in eo_obj.data.sizes.items():
                cur_ds.createDimension(dim_name, dim_size)

            # add current EOGroup's EOVariables under the current netCDF4 group
            for var_name, var in eo_obj.variables:
                sub_eo_path = eo_path / var_name
                self._write_eov(var, cur_ds, sub_eo_path)

            # add current EOGroup's sub-EOGroups under the current netCDF4 group
            for sub_group_name, sub_group in eo_obj.groups:
                sub_eo_path = eo_path / sub_group_name
                self._write_eog(sub_group, cur_ds, sub_eo_path)

        except Exception as err:
            raise EONetCDFStoreError(f"Can not write EOGroup {eo_path} as netCDF4 group due to: {err}")

    def _write_eoc(
        self,
        eo_obj: EOContainer,
        root_ds: nc.Dataset,
        eo_path: PurePosixPath = ROOT_PATH,
    ) -> None:

        if eo_path == ROOT_PATH:
            # EOProduct is not inside any EOContainer
            # hence, it is represented as a netCDF4 Dataset
            cur_ds = root_ds
        else:
            # EOProduct is inside an EOContainer
            # hence, it is represented as a netCDF4 group
            cur_ds = root_ds.createGroup(str(os.path.basename(eo_path)))

        # set attrs
        for k in eo_obj.attrs:
            encoded_attr_value = self._encode_attrs(eo_obj.attrs[k])
            cur_ds.setncattr(k, encoded_attr_value)

        # iterate over sub-containers and/or sub-products
        for k in eo_obj.keys():
            sub_eo_path = eo_path / k
            sub_eo_obj = eo_obj[k]
            if isinstance(sub_eo_obj, EOProduct):
                self._write_eop(sub_eo_obj, cur_ds, sub_eo_path)
            else:
                # EOContainer
                self._write_eoc(sub_eo_obj, cur_ds, sub_eo_path)

    def _write_eop(
        self,
        eo_obj: EOProduct,
        root_ds: nc.Dataset,
        eo_path: PurePosixPath = ROOT_PATH,
    ) -> None:
        """Write EOGroup as netCDF4 Group

        Parameters
        ----------
        eo_obj: EOProduct
        root_ds: nc.Dataset

        Raises
        -------
        EONetCDFStoreError

        """
        try:

            if eo_path == ROOT_PATH:
                # EOProduct is not inside any EOContainer
                # hence, it is represented as a netCDF4 Dataset
                cur_ds = root_ds
            else:
                # EOProduct is inside an EOContainer
                # hence, it is represented as a netCDF4 group
                cur_ds = root_ds.createGroup(os.path.basename(eo_path))

            # set attrs
            for k in eo_obj.attrs:
                encoded_attr_value = self._encode_attrs(eo_obj.attrs[k])
                cur_ds.setncattr(k, encoded_attr_value)

            # add current EOProduct's EOGroups under the current netCDF4 group/Dataset
            for group_name, group in eo_obj.groups:
                sub_eo_path = eo_path / group_name
                self._write_eog(group, cur_ds, sub_eo_path)

        except Exception as err:
            raise EONetCDFStoreError(f"Can not write EOProduct as netCDF4 group due to: {err}")

    def _check_overwrite(self) -> None:
        """
        Checks if one can overwrite an existing file

        Raises
        -------
        EOStoreProductAlreadyExistsError
        """
        if self.url.exists():
            if self._mode == OpeningMode.CREATE:
                raise EOStoreProductAlreadyExistsError(
                    f"Product {self.url} already exists and {self._mode} mode doesn't allow overwriting",
                )
            if self._mode == OpeningMode.CREATE_OVERWRITE:
                self.url.rm()

    def __setitem__(self, __key: str, __value: EOObject) -> None:
        """
        Writes and EOProduct/EOGroup to disk

        Parameters
        ----------
        __key: str
            group path inside the product
        __value: EOObject
            EOObject to be written

        Raises
        -------
        StoreWriteFailure
        """
        self.check_is_opened()

        if self._mode not in [OpeningMode.CREATE, OpeningMode.CREATE_OVERWRITE]:
            self._logger.warning(
                f"Functionality not available in current mode: {self._mode}",
                EONetCDFStoreWarning,
            )
            return

        if isinstance(__value, (EOProduct, EOContainer)):
            if __key == "":
                product_name = __value.get_default_file_name_no_extension()
                product_name_with_extension = product_name + self.EXTENSION
            else:
                if not __key.endswith(self.EXTENSION):
                    product_name_with_extension = __key + self.EXTENSION
                else:
                    product_name_with_extension = __key
            self.url = self.url / product_name_with_extension
            self._check_overwrite()

            root_ds = nc.Dataset(self.url.path, "w", diskless=True, persist=True)

            if isinstance(__value, EOProduct):
                __value.clean_short_names_in_variables()
                __value.dump_short_names_to_variables()
                self._write_eop(__value, root_ds)
            else:
                self._write_eoc(__value, root_ds)
            root_ds.close()

        elif isinstance(__value, EOGroup):

            if not self.url.isdir():
                raise FileNotFoundError("TBD")
            if len(__key) == 0:
                raise KeyError("__key must not be empty")
            if not __key.endswith(self.EXTENSION):
                file_name = __key + self.EXTENSION
            else:
                file_name = __key
            self.url = self.url / file_name
            self._check_overwrite()
            root_ds = nc.Dataset(self.url.path, "w", diskless=True, persist=True)
            self._write_eog(__value, root_ds, ROOT_PATH)
            root_ds.close()

        elif isinstance(__value, EOVariable):

            if not self.url.isdir():
                raise FileNotFoundError("TBD")
            if len(__key) == 0:
                raise KeyError("__key must not be empty")
            if not __key.endswith(self.EXTENSION):
                file_name = __key + self.EXTENSION
            else:
                file_name = __key
            self.url = self.url / file_name
            self._check_overwrite()
            root_ds = nc.Dataset(self.url.path, "w", diskless=True, persist=True)
            self._write_eov(__value, root_ds, ROOT_PATH)
            root_ds.close()

        else:
            self._logger.warning("Only EOProducts, EOContainer, EOGroup and EOVariable can be written")

    def __getitem__(self, key: str) -> "EOObject":
        """
        Retrieves an EOVariable

        Parameters
        ----------
        key: str
            a EOProduct path as str

        Raises
        -------
        StoreNotOpenError
        EOGroupReadError
        EOVariableReadError

        Returns
        -------
        EOObject
        """
        return EOProduct("TBD")

    def __len__(self) -> int:
        self.check_is_opened()
        """No functionality"""
        return super().__len__()


# from eopf.store.safe import EOSafeStore
# from eopf.store.netcdf3 import EONetCDFStore3
# from eopf.common.file_utils import AnyPath
# from eopf.common.constants import OpeningMode
# p = AnyPath("/home/abecheru/wrk/sentinels_test_data/s03/
# S3B_OL_1_EFR____20230506T015316_20230506T015616_20230711T065802_0180_079_117______LR1_D_NR_003.SEN3/")
# ss = EOSafeStore(p, mask_and_scale=False)
# eop = ss.load()
# ns = EONetCDFStore3("/tmp")
# ns.open(mode=OpeningMode.CREATE_OVERWRITE)
# ns["first_nc.nc"]= eop
