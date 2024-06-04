from pathlib import Path
import xarray

from eopf.exceptions.errors import EOPathError
from eopf.product.eo_group import EOGroup
from eopf.product.eo_product import EOProduct
from eopf.product.eo_variable import EOVariable

GROUP_ATTRIBUTES_KEY = "group_attrs"


def convert_datatree_to_eodata(datatree) -> EOProduct:
    eoproduct = EOProduct(name=datatree.name, attrs=datatree.attrs)
    for obj in datatree.subtree:
        if obj.path == "/":
            continue
        try:
            eoproduct[obj.path]
        except (EOPathError, KeyError):
            eoproduct[obj.path] = EOGroup(Path(obj.path).name, attrs=obj.attrs)
        else:
            eoproduct[obj.path].attrs.update(obj.attrs)
        for var_name in obj.variables:
            if var_name not in obj.coords:
                variable = obj[var_name]
                eoproduct[obj.path][var_name] = EOVariable(name=var_name, data=variable)
    return eoproduct