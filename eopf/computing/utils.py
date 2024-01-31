from typing import Any, Dict, Literal, Mapping, Optional, Tuple, Union

import dask.array as da
import numpy as np

from eopf.computing.abstract import EOProcessingUnit
from eopf.product import EOProduct
from eopf.product.eo_group import EOGroup
from eopf.product.eo_variable import EOVariable


class EOExtractRoiUnit(EOProcessingUnit):
    """Processing unit responsible of extracting of the region of interest to be processed"""

    def run(
        self,
        inputs: dict[str, EOProduct],
        region: str,
        type: str,
        ref_variable: Optional[str] = None,
        **kwargs: Any,
    ) -> dict[str, EOProduct]:
        """
        Processing unit implementation method for ROI filtering.

        Parameters
        ----------
        eoproduct: EOProduct
            The product from which we want to extract the region of interest.

        region: Str
            region of interest to be extracted as string "(x,y,w,h)", w,h positive
            x and y can be indices or the geodetic coordinates lon and lat depending on the region type
        type: Str
            the region type, can be one of the following :
            "slice" or "geo_region"

        ref_variable: Str, optional
            processing context, not used by this processing unit


        Returns
        -------
        EOGroup
            containing the ROI to be processed
        """
        import ast

        # return the ROI

        if type == "slice":
            return {
                key: eoproduct.subset(region=ast.literal_eval(region), reference=ref_variable)
                for key, eoproduct in inputs.items()
            }
        else:
            return {
                key: eoproduct.subset(geo_region=ast.literal_eval(region), reference=ref_variable)
                for key, eoproduct in inputs.items()
            }


class EORechunkingUnit(EOProcessingUnit):
    """Processing unit responsible of re-chunking all EOProduct variables"""

    def run(self, inputs: dict[str, EOProduct], chunks: Dict[str, int], **kwargs: Any) -> dict[str, EOProduct]:
        """
        Processing unit implementation method for the rechunking.
        Works inplace and modifies the input eoproducts

        Parameters
        ----------
        inputs: dict[str, EOProduct]
            The product that is going to be re-chunked.

        chunks: Dict
            new chunks to be applied : {'rows':1000,'columns' : -1}
            -1 indicates the full size of the corresponding dimension.

        Returns
        -------
        dict[str, EOProduct]
            rechunked inputs using the provided dimensions sizes
        """

        for key, eoproduct in inputs.items():
            self.rechunk_all_variables(eoproduct, chunks)
        return inputs

    def rechunk_all_variables(
        self,
        eogroup: EOGroup,
        chunks: Union[
            int,
            Literal["auto"],
            tuple[int, ...],
            tuple[tuple[int, ...], ...],
            Mapping[Any, Union[None, int, tuple[int, ...]]],
        ],
    ) -> None:
        """
        re-chunk all variables of a given EOProduct or EOGroup using the new dimensions provided within chunks dict.
        In-place modifier
        """
        # loop over all groups of the eocontainer
        for _, group in eogroup.groups:
            # do the same thing for all sub-groups
            self.rechunk_all_variables(group, chunks)
            # re-chunk all concerned variables
            for _, var in group.variables:
                new_chunks = {}
                for dim, chunk in chunks.items():
                    if dim in var.dims:
                        new_chunks[dim] = chunk
                # re-chunk the variable
                if len(new_chunks) > 0:
                    var.chunk(new_chunks)


class EOConstantUnit(EOProcessingUnit):

    """Add a constant variable in the product"""

    def run(
        self,
        inputs: dict[str, EOProduct],
        value: np.float64,
        variable_name: str,
        variable_path: str,
        shape: Tuple[int, ...],
        **kwargs: Any,
    ) -> dict[str, EOProduct]:
        """
        Add a new variable with the given name
        Parameters
        ----------
        inputs: dict[str, EOProduct]
            The product that is going to be modified.

        value: np.float64
            constant value of the new variable to add.

        variable_path: str
            path to the variable in the eoproduct

        variable_name: str
            name of he variable

        shape: Tuple[int,...]
            shape of the new variable

        Returns
        -------
        dict[str, EOProduct]
            input with the new variable added
        """

        for key, eoproduct in inputs.items():
            eoproduct.add_variable(name=variable_path, data=da.full(shape, value, dtype=np.float64))
        return inputs
