import json
from typing import Any

from eopf.exceptions import JSONParsingError


def load_json_file(json_path: str) -> Any:
    """
    Load a json file and raise exception if not correctly read
    """
    with open(json_path) as json_file:
        try:
            json_data = json.load(json_file)
            return json_data
        except json.JSONDecodeError as e:
            raise JSONParsingError(f"Error parsing json file {json_path} : {e}")
