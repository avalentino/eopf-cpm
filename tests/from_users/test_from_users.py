import json
import os
from typing import Any

import dask
import pytest

from eopf import EOProduct


@pytest.mark.unit
def test_empty_product(EMBEDED_TEST_DATA_FOLDER):
    trigger_filename = "triggers.json"
    filepath = os.path.join(EMBEDED_TEST_DATA_FOLDER, "triggering", trigger_filename)

    class Test:
        def __init__(self) -> None:
            self.eoproduct = EOProduct("test")

        def parallel_load(self, urls):
            load = dask.delayed(self.load_json_file)
            buffer = []
            for url in urls:
                json_str = load(url)
                buffer.append(json_str)
            # json_str = dask.compute(buffer)
            return buffer

        def load_json_file(self, file_name: str) -> dict[str, Any]:
            with open(file_name) as f:
                data = json.load(f)
            return data

    test = Test()
    from dask.distributed import Client

    client = Client()
    print(client.dashboard_link)
    urls = [filepath] * 5
    delay = test.parallel_load(urls)
    with pytest.raises(TypeError):
        print(dask.compute(delay))
