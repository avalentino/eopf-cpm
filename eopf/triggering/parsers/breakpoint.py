from typing import Any

from eopf.computing.breakpoint import BreakMode
from eopf.triggering.parsers.general import EOTriggeringKeyParser, parse_store_params


class EOBreakPointParser(EOTriggeringKeyParser):
    """breakpoints section Parser"""

    KEY = "breakpoints"
    MANDATORY_KEYS = ("break_mode", "related_step_name", "storage_dict")
    OPTIONAL_KEYS = ()
    OPTIONAL = True
    DEFAULT: dict[str, Any] = {}

    def _parse(self, data_to_parse: Any, **kwargs: Any) -> tuple[Any, list[str]]:
        errors = self.check_mandatory(data_to_parse) + self.check_unknown(data_to_parse)
        if errors:
            return None, errors

        storage_dict = data_to_parse.get("storage_dict", {})
        # Breakpoint parsers is called twice ( NEEDS of workflow parsers ),
        # so to be able get the same result we have to keep
        # the input store_params in the result of parse_store_params
        storage_dict |= {
            key: {
                "storage": break_params["storage"],
                "store_params": parse_store_params(break_params.get("store_params", {})),
            }
            for key, break_params in storage_dict.items()
        }

        return {
            "related_step_name": data_to_parse.get("related_step_name", ""),
            "break_mode": BreakMode(data_to_parse.get("break_mode")),
            "storage_dict": storage_dict,
        }, errors

    def parse(self, data_to_parse: Any, **kwargs: Any) -> Any:
        result = {}
        for bp in super().parse(data_to_parse, **kwargs):
            result[bp.pop("related_step_name")] = bp
        return result
