import copy
import os
import pprint
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader

from eopf.product.utils import convert_to_native


def renderer(template_name: str, **parameters: Any) -> str:
    """Render a eopf template from the given name

    Parameters
    ----------
    template_name: str
        name of the template to render
    **parameters: Any
        context parameters for the template

    Returns
    -------
    str
        jinja template rendered
    """

    def human_readable_attrs(value: dict[str, Any]) -> str:
        # Create a copy of dictionary to be printed, but remove keys that should not be displayed.
        # Do not modify directly on <<value>> since it's used for eo_variable.attrs.
        printable_dict = copy.deepcopy(value)
        [printable_dict.pop(attr, None) for attr in value.keys() if attr.startswith("_")]
        # printable_dict.pop("_ARRAY_DIMENSIONS", None)
        return pprint.pformat(convert_to_native(printable_dict), indent=4)

    dir_path = Path(__file__).resolve().parent
    file_loader = FileSystemLoader(os.path.join(dir_path, "templates"))
    env = Environment(loader=file_loader, autoescape=True)
    env.filters["human_readable_attrs"] = human_readable_attrs
    template = env.get_template(template_name)
    html = template.render({**parameters, "is_top": True})
    return html


def human_readable_attrs(value: dict[str, Any]) -> str:
    # Create a copy of dictionary to be printed, but remove keys that should not be displayed.
    # Do not modify directly on <<value>> since it's used for eo_variable.attrs.
    printable_dict = copy.deepcopy(value)
    [printable_dict.pop(attr, None) for attr in value.keys() if attr.startswith("_")]
    # printable_dict.pop("_ARRAY_DIMENSIONS", None)
    return pprint.pformat(convert_to_native(printable_dict), indent=4)
