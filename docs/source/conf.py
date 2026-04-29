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
# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html
import sys
import socket
from pathlib import Path

# -- Project information -----------------------------------------------------
from eopf import __version__  # noqa
from eopf.common.functions_utils import semver_key
from eopf.config import EOConfiguration
from eopf.product.versioning import load_versioning_table

test_data_folder = (Path(__file__).parent.parent.parent / "tests" / "ut" / "data").absolute()

conf = EOConfiguration()
conf.load_file(str(test_data_folder / "config" / "eopf.toml"))
conf.register_requested_parameter("logging_folder", str(test_data_folder / "logging"))
conf.register_requested_parameter(
    "qualitycontrol_folder",
    str(test_data_folder / "qualitycontrol"),
)


def _generate_pfsd_versioning_table() -> None:
    generated_dir = Path(__file__).parent / "_generated"
    generated_dir.mkdir(exist_ok=True)
    output_path = generated_dir / "pfsd_versioning_table.rst"

    rows: list[tuple[str, str, str, str, str, str]] = []
    versioning_table = load_versioning_table()
    for product_type in sorted(versioning_table):
        entries = sorted(
            versioning_table[product_type],
            key=lambda entry: semver_key(entry.processing_version),
        )
        for entry in entries:
            rows.append(
                (
                    product_type,
                    entry.processing_version,
                    entry.eopf_cpm_version,
                    entry.common_pfsd_version,
                    entry.specific_pfsd_version,
                    entry.mapping_version or "-",
                ),
            )

    def _escape_rst_cell(value: str) -> str:
        return value.replace("\\", "\\\\").replace("_", "\\_")

    lines = [
        ".. list-table:: Versioning Table",
        "   :widths: 12 10 10 10 10 10",
        "   :header-rows: 1",
        "",
        "   * - Product type",
        "     - Processing version",
        "     - EOPF CPM version",
        "     - Common PFSD version",
        "     - Specific PFSD version",
        "     - Mapping model version",
    ]

    for row in rows:
        lines.extend(
            [
                f"   * - {_escape_rst_cell(row[0])}",
                f"     - {_escape_rst_cell(row[1])}",
                f"     - {_escape_rst_cell(row[2])}",
                f"     - {_escape_rst_cell(row[3])}",
                f"     - {_escape_rst_cell(row[4])}",
                f"     - {_escape_rst_cell(row[5])}",
            ],
        )

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


_generate_pfsd_versioning_table()

# -- Path setup --------------------------------------------------------------
# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
# import os
# import sys
# sys.path.insert(0, os.path.abspath('.'))


project = "EOPF Core Python Modules"
copyright = "2026, ESA"
author = "CS GROUP"

# The full version, including alpha/beta/rc tags
# The value is patched by the CI pipeline when generating the documentation.
# The value is register_requested_parameter to the name of the branch or the tag of the pipeline.
# The 'release' value is used by the version selector.
# Sphinx does not seem to support overriding theme configuration parameters
# with multiple levels, so the value must be patched before the generation.
version = __version__  # eop-cpm version
release = __version__

# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    "sphinxcontrib.apidoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.intersphinx",
    "sphinx.ext.autodoc",
    "sphinxcontrib.spelling",
    "sphinxcontrib.mermaid",
    "sphinxcontrib.plantuml",
    "jupyter_sphinx",
    "nbsphinx",
]

extensions += [
    "sphinx_copybutton",
    "sphinx_togglebutton",
    "sphinx_inline_tabs",
]


def _socket_creation_allowed() -> bool:
    """Return whether this environment can start a local Jupyter kernel."""
    try:
        sock = socket.socket()
    except OSError:
        return False
    sock.close()
    return True


def _dns_resolution_allowed(hostname: str) -> bool:
    try:
        socket.getaddrinfo(hostname, 443)
    except OSError:
        return False
    return True


if not _socket_creation_allowed():
    from jupyter_sphinx.execute import ExecuteJupyterCells

    def _skip_jupyter_cell_execution(self: ExecuteJupyterCells) -> None:
        return None

    ExecuteJupyterCells.apply = _skip_jupyter_cell_execution

highlight_language = "bash"
pygments_style = "friendly"

latex_engine = "xelatex"  # or "lualatex"

latex_elements = {
    "preamble": r"""
\usepackage{fontspec}
\setmainfont{DejaVu Serif}
\setsansfont{DejaVu Sans}
\setmonofont{DejaVu Sans Mono}
""",
}

latex_documents = [
    ("index", f"eopf-cpm-{release}.tex", "CPM Documentation", "ESA", "manual"),
]


# Jupyter notebooks options
# MyST markdown features
myst_enable_extensions = ["colon_fence", "dollarmath", "amsmath", "deflist"]

# Execute notebooks automatically during build
nb_execution_mode = "auto"

# Safe output for LaTeX
nb_mime_priority_overrides = [
    ("latex", "application/vnd.jupyter.stderr", 0),
    ("latex", "text/plain", 10),
]


source_suffix = [".rst", ".md"]
# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
# exclude_patterns = []
exclude_patterns = ["_scripts_and_notebooks", "cpm_project_templates", "cpm_file_templates"]
if tags.has("latex"):  # noqa: F821
    exclude_patterns = ["_scripts_and_notebooks", "cpm_project_templates", "cpm_file_templates", "api/*"]

# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
html_theme = "sphinx_book_theme"
html_theme_options = {
    "article_footer_items": ["help-feedback.html"],  # "prev-next.html"
    "home_page_in_toc": False,
    "logo": {
        # The logo image attributes must be register_requested_parameter directly in the
        # _templates/navbar-logo.html template
        "text": "EOPF CPM Documentation",
    },
    "navigation_with_keys": False,
    # The 'open issue' button is not yet supported for GitLab
    # "use_issues_button": True,
    "path_to_docs": "docs/source",
    "primary_sidebar_end": ["navbar-footer.html"],
    "repository_branch": "main",
    "repository_provider": "gitlab",
    "repository_url": "https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/",
    "switcher": {
        # If the documentation cannot be generated due to errors in a
        # previously deployed versions file, disable the check of the file.
        "check_switcher": False,
        # The versions.json file is generated by the CI pipeline from
        # the available documentation packages in the project's
        # GitLab package registry.
        "json_url": "https://cpm.pages.eopf.copernicus.eu/eopf-cpm/versions.json",
        # The version match must be register_requested_parameter by the
        # CI pipeline actually generating the documentation.
        "version_match": release,
    },
    "use_edit_page_button": True,
    "use_repository_button": True,
}

# The logo image attributes must be register_requested_parameter directly in the
# _static/navbar-logo.html template
# html_logo = "_static/EOPF_CPM_logo.png"
html_favicon = "_static/EOPF_CPM_icon.png"
html_last_updated_fmt = "%d/%m/%Y %H:%M"
html_title = "EOPF - Core Python Modules"
# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = ["_static"]
html_sidebars = {
    "**": [
        "navbar-logo.html",
        "search-field.html",
        "sbt-sidebar-nav.html",
        "version-switcher.html",
    ],
}

intersphinx_mapping = {
    "python": ("https://docs.python.org/3/", None),
    "numpy": ("https://numpy.org/doc/stable", None),
    "matplotlib": ("https://matplotlib.org/stable/", None),
    "dask": ("https://docs.dask.org/en/latest", None),
    "rasterio": ("https://rasterio.readthedocs.io/en/latest", None),
    "xarray": ("https://docs.xarray.dev/en/stable/", None),
    "zarr": ("https://zarr.readthedocs.io/en/stable/", None),
}

if not _dns_resolution_allowed("docs.python.org"):
    intersphinx_mapping = {}
    html_theme_options.pop("switcher", None)

autodoc_typehints = "description"

apidoc_module_dir = "../../eopf"
apidoc_output_dir = "api"
apidoc_module_first = True
apidoc_toc_file = False
apidoc_separate_modules = False

autodoc_default_options = {
    "ignore-module-all": True,
    "no-index": True,
    "undoc-members": False,
}

# sphinxcontrib-spelling
spelling_lang = "en_GB"
spelling_verbose = True
spelling_warning = False
spelling_word_list_filename = ["spelling-wordlist.txt"]
spelling_exclude_patterns = ["PSFDjan2024.rst"]

# CAUTION - You need to update these variables if EOPF-CPM is updated
# Sphinx variables for .rst files

version = __version__  # eop-cpm version
release = "3.0.0rc2"

# More variables
python_supported_version = sys.version.split(" ")[0]
python_name_and_supported_version = "python=" + python_supported_version
python_tested_version = "3.13.12"
pip_supported_version = "25.3.0"
supported_cpm_version_for_prototypes = __version__

rst_prolog = """
.. |python_supported_version| replace:: {0}
.. |python_name_and_supported_version| replace:: {1}
.. |python_tested_version| replace:: {2}
.. |pip_supported_version| replace:: {3}
.. |supported_cpm_version_for_prototypes| replace:: {4}
""".format(
    python_supported_version,
    python_name_and_supported_version,
    python_tested_version,
    pip_supported_version,
    supported_cpm_version_for_prototypes,
)
