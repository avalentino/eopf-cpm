import dask.array as da

from eopf import EOProduct, EOVariable
from eopf.store.safe import EOSafeFinalize, EOSafeInit


class defaultInitFunction(EOSafeInit):
    def __call__(self, url, name, attrs, product_type, mapping, mapping_manager, **eop_kwargs):
        eop = EOProduct(
            name=name,
            attrs=attrs,
            product_type=product_type,
            mapping_manager=mapping_manager,
            **eop_kwargs,
        )
        eop["/measurements/image/b01"] = EOVariable(
            name="b01_radiance",
            data=da.random.random((1000, 1000), chunks=(100, 100)),
            dims=("x", "y"),
        )

        # eop["/measurements/image/b01"].assign_dims(("x", "y"))
        eop["/measurements/image/b01"].assign_coords(coords={"x": range(0, 1000), "y": range(0, 1000)})
        return eop


class defaultFinalizeFunction(EOSafeFinalize):
    def __call__(
        self,
        eop,
        url,
        name,
        attrs,
        product_type,
        mapping,
        mapping_manager,
        **eop_kwargs,
    ):
        eop["/measurements/image/b02"] = EOVariable(
            name="b02_radiance",
            data=da.random.random((1000, 1000), chunks=(100, 100)),
            dims=("x", "y"),
        )

        # eop["/measurements/image/b01"].assign_dims(("x", "y"))
        eop["/measurements/image/b02"].assign_coords(coords={"x": range(0, 1000), "y": range(0, 1000)})
        return eop
