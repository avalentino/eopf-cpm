from typing import Any

from eopf.exceptions import EOTriggeringConfigurationError

from .general import EOTriggeringKeyParser


class EOLoggingConfParser(EOTriggeringKeyParser):
    KEY: str = "logging"
    OPTIONAL: bool = True
    DEFAULT: dict[str, Any] = {}

    def _parse(self, data_to_parse: Any, **kwargs: Any) -> tuple[Any, list[str]]:
        if data_to_parse is None:
            return self.DEFAULT, []
        if not isinstance(data_to_parse, dict):
            return self.DEFAULT, [f"logging misconfigured, should be a dict, but is {type(data_to_parse)}"]
        errors = self._check_conf_validity(data_to_parse)
        if errors:
            return None, errors
        return data_to_parse, []

    def parse(self, data_to_parse: Any, **kwargs: Any) -> dict[str, Any]:
        data = super().parse(data_to_parse, **kwargs)
        if len(data) == 1:
            return data[0]
        merged_data: dict[str, Any]
        if all("version" in d for d in data):
            merged_data = {"version": 1}
            for key in ("loggers", "handlers", "formatters", "filters"):
                merged_data.setdefault(key, {})
                for d in filter(lambda x: key in x, data):
                    merged_data[key] |= d[key]
            for key in ("root", "disbale_existing_loggers"):
                for d in filter(lambda x: key in x, data):
                    merged_data[key] = d[key]
                    break
            return merged_data
        if all("version" not in d for d in data):
            merged_data = {}
            for d in data:
                merged_data |= d
            return merged_data
        raise EOTriggeringConfigurationError("loggers configurations should have the same style.")

    def _check_conf_validity(self, data_to_parse: dict[str, Any]) -> list[str]:
        """Ensure style configuration is respected and correctly used"""
        errors = []
        if "version" in data_to_parse:  # new-style logging configuration
            valid_keys = ("loggers", "handlers", "formatters", "filters", "root", "disable_existing_loggers")
            for key, value in data_to_parse.items():
                if key == "version":
                    continue
                if key not in valid_keys:
                    errors.append(f"{key=} should be one of {valid_keys}")
                if not isinstance(value, dict):
                    errors.append(f"value assign to {key=} should be a dict, but it's type of {type(value)}")
                    break
                if key == "loggers":
                    for logger_name, logger_conf in value.items():
                        for handler in logger_conf.get("handlers", []):
                            if handler not in data_to_parse.get("handlers", {}):
                                errors.append(
                                    f"{handler=} is referenced as handler for logger "
                                    f'{logger_name} but is not defined in "handlers"',
                                )
                elif key == "handlers":
                    for handler_name, handler_conf in value.items():
                        fmt = handler_conf.get("formatter")
                        if fmt and fmt not in data_to_parse.get("formatters", []):
                            errors.append(
                                f"formatter {fmt} is referenced as formatter for handler "
                                f'{handler_name} but is not defined in "formatters"',
                            )
                elif key == "root":
                    for handler in value.get("handlers", []):
                        if handler not in data_to_parse.get("handlers", {}):
                            errors.append(
                                f'{handler=} is referenced as handler for "root" ' 'but is not defined in "handlers"',
                            )
        else:  # old-style logging configuration
            levels = ("notset", "debug", "info", "warning", "error", "critical")
            for key, value in data_to_parse.items():
                if not isinstance(key, str):
                    errors.append(f'{key=} should be a "str" logger name, but have type {type(key)}')
                if value not in levels:
                    errors.append(f"{value=} assign to {key=} is not a valid one, should be one of {levels}")
            if errors:
                errors.append(
                    'Configuration with "old-style" found with many errors, '
                    'maybe you forgot the "version" key to be configured as "new-syle"',
                )
        return errors
