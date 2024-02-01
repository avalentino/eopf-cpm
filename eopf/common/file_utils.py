import json
from pathlib import Path
from typing import Any, Dict

import fsspec
import yaml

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


def load_yaml_file(yaml_path: str) -> Any:
    """
    Load a json file and raise exception if not correctly read
    """
    with open(yaml_path) as yaml_file:
        yaml_data = yaml.safe_load(yaml_file)
        return yaml_data


def exists(url: Any, **storage_options: Dict[str, Any]) -> bool:
    # If the url is not an str or a Path it is most likely a memory mapper like zapp.memory
    if not isinstance(url, str) or isinstance(url, Path):
        return True
    if url.startswith("s3:") or url.startswith("zip::s3:"):
        try:
            url_stripped = url.replace("zip::", "")
            s3_filesystem = fsspec.filesystem("s3", **storage_options)
            return s3_filesystem.exists(url_stripped)
        except FileNotFoundError:
            return False
    else:
        try:
            url_stripped = url.replace("zip::", "")
            local_filesystem = fsspec.filesystem("file")
            return local_filesystem.exists(url_stripped)
        except FileNotFoundError:
            return False


def is_dir(url: Any, **storage_options: Dict[str, Any]) -> bool:
    # If the url is not an str or a Path it is most likely a memory mapper like zapp.memory
    if not isinstance(url, str) or isinstance(url, Path):
        return True
    if url.startswith("s3:") or url.startswith("zip::s3:"):
        try:
            url_stripped = url.replace("zip::", "")
            s3_filesystem = fsspec.filesystem("s3", **storage_options)
            return s3_filesystem.isdir(url_stripped)
        except FileNotFoundError:
            return False
    else:
        try:
            url_stripped = url.replace("zip::", "")
            local_filesystem = fsspec.filesystem("file")
            return local_filesystem.isdir(url_stripped)
        except FileNotFoundError:
            return False


def is_file(url: Any, **storage_options: Dict[str, Any]) -> bool:
    # If the url is not an str or a Path it is most likely a memory mapper like zapp.memory
    if not isinstance(url, str) or isinstance(url, Path):
        return True
    if url.startswith("s3:") or url.startswith("zip::s3:"):
        try:
            url_stripped = url.replace("zip::", "")
            s3_filesystem = fsspec.filesystem("s3", **storage_options)
            return s3_filesystem.isfile(url_stripped)
        except FileNotFoundError:
            return False
    else:
        try:
            url_stripped = url.replace("zip::", "")
            local_filesystem = fsspec.filesystem("file")
            return local_filesystem.isfile(url_stripped)
        except FileNotFoundError:
            return False
