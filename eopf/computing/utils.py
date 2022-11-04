from typing import Dict

from eopf.product import EOProduct
from eopf.product.core.eo_container import EOContainer

from .abstract import EOProcessingUnit


class EOExtractRoiUnit(EOProcessingUnit):
    """Processing unit responsible of extracting of the region of interest to be processed"""

    def run(self, eoproduct: EOProduct, *, region: str, type: str, ref_variable: str = None) -> EOContainer:  # type: ignore # noqa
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
        EOContainer
            containing the ROI to be processed
        """
        import ast

        # return the ROI

        if type == "slice":
            return eoproduct.subset(region=ast.literal_eval(region), reference=ref_variable)
        else:
            return eoproduct.subset(geo_region=ast.literal_eval(region), reference=ref_variable)


class EORechunkingUnit(EOProcessingUnit):
    """Processing unit responsible of re-chunking all EOProduct variables"""

    def run(self, eoproduct: EOProduct, *, chunks: Dict) -> EOContainer:  # type: ignore
        """
        Processing unit implementation method for the rechunking.

        Parameters
        ----------
        eoproduct: EOProduct
            The product that is going to be re-chunked.

        chunks: Dict
            new chunks to be applied : {'rows':1000,'columns' : -1}
            -1 indicates the full size of the corresponding dimension.

        Returns
        -------
        EOContainer
            rechunked using the provided dimensions sizes
        """

        return self.rechunk_all_variables(eoproduct, chunks)

    def rechunk_all_variables(self, eocontainer: EOContainer, chunks: Dict) -> EOContainer:  # type: ignore
        """
        re-chunk all variables of a given EOProduct or EOGroup using the new dimensions provided within chunks dict.
        """
        # loop over all groups of the eocontainer
        for _, group in eocontainer.groups:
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

        return eocontainer
