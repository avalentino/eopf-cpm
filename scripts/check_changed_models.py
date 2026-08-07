#
# Copyright (C) 2025 ESA
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Script to check if pydantic models of products have been updated. First, check what mappings have
changed. Then open only the corresponding products (from the CI cache storage space) and check
their validity.
"""

import os
from pathlib import Path

import git

from eopf import open_datatree
from eopf.common.constants import EOPF_CPM_PATH
from eopf.exceptions import InvalidProductError
from eopf.product.datatree_validation import ValidationMode
from eopf.store.mapping_factory import EOPFMappingFactory
from tests.it.utils import (
    EXCEPTED_MAPPINGS,
    find_test_products,
    get_test_products_list,
    CI_CACHE_DIRS,
)


def get_changed_mappings() -> list[str]:
    """
    Checks which mapping have changed in the current branch. If not in a ci, compares with the
    v3.X.Y branch (should be changed to main later)

    Returns
    -------
    list[str]
        List of all modified mappings names
    """
    repo = git.Repo(EOPF_CPM_PATH.parent)
    target_branch = os.environ.get('CI_MERGE_REQUEST_TARGET_BRANCH_NAME', 'v3.X.Y')
    target_branch = f"origin/{target_branch}"
    diff = repo.git.diff(target_branch, '--name-only')
    changed_mappings = [file.split("/")[-1] for file in diff.splitlines() if file.startswith("eopf/store/mapping/")]
    return changed_mappings


def check_models_validity(
    mappings_to_check: list[str],
    products_dir: Path | list[Path] = CI_CACHE_DIRS,
) -> None:
    """
    Given a list of mappings names, check if their models are valid.

    Parameters
    ----------
    mappings_to_check: list[str]
        List of mappings names to check
    products_dir: Path | list[Path]
        Directory or list of directories containing the products to us for validation

    Returns
    -------
    None

    Raises
    ------
    InvalidProductError
        If at least one product is invalid compared to its model
    """
    products_to_check = [
        (item.product_type, item.processing_version)
        for item in EOPFMappingFactory()._mapping_set
        if item.path.name not in set(EXCEPTED_MAPPINGS) and item.path.name in mappings_to_check
    ]
    invalid_models = set()
    for product_type, processing_version in products_to_check:

        mapping_content = EOPFMappingFactory().get_mapping(
            product_type=product_type,
            legacy_processing_version=processing_version,
        )
        test_product = find_test_products(
            mapping_content=mapping_content,
            test_products_list=get_test_products_list(products_dir),
        )

        eoProduct = open_datatree(
            test_product,
            mask_and_scale=False,
            engine="safe",
        )

        if not eoProduct.cpm.is_valid(validation_mode=ValidationMode.MODEL)[0]:
            invalid_models.add(product_type + " : " + str(test_product))

    if invalid_models:
        raise InvalidProductError(
            f"{len(invalid_models)} product(s) not valid compared to pydantic model.: {invalid_models}",
        )


def main():
    """
    Main function to validate modified mappings
    """
    changed_mappings = get_changed_mappings()
    check_models_validity(changed_mappings)


if __name__ == '__main__':
    main()
