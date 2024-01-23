# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html
from pathlib import Path

# -- Project information -----------------------------------------------------
from eopf import __version__  # noqa
from eopf.config import EOConfiguration

test_data_folder = (Path(__file__).parent.parent.parent / "tests" / "data").absolute()

conf = EOConfiguration()
conf.load_file(str(test_data_folder / "config" / "eopf.toml"))
conf.register_requested_parameter("logging_folder", str(test_data_folder / "logging"))
conf.register_requested_parameter("qualitycontrol_folder", str(test_data_folder / "qualitycontrol"))

# -- Path setup --------------------------------------------------------------
# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
# import os
# import sys
# sys.path.insert(0, os.path.abspath('.'))


project = "EOPF Core Python Modules"
copyright = "2023, ESA"
author = "CS GROUP"

# The full version, including alpha/beta/rc tags
# The value is patched by the CI pipeline when generating the documentation.
# The value is register_requested_parameter to the name of the branch or the tag of the pipeline.
# The 'release' value is used by the version selector.
# Sphinx does not seem to support overriding theme configuration parameters
# with multiple levels, so the value must be patched before the generation.
release = __version__

# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    "sphinxcontrib.apidoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.intersphinx",
    "sphinx_togglebutton",
    "sphinx_inline_tabs",
    "sphinx_panels",
    "jupyter_sphinx",
    "nbsphinx",
    "sphinxcontrib.spelling",
    "sphinx_copybutton",
]

# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = ["versions.json", "_notebooks"]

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

autodoc_typehints = "description"

apidoc_module_dir = "../../eopf"
apidoc_output_dir = "api"
apidoc_module_first = True
apidoc_toc_file = False
apidoc_separate_modules = False

autodoc_default_options = {
    "ignore-module-all": True,
    "undoc-members": False,
}

# sphinxcontrib-spelling
spelling_lang = "en_GB"
spelling_verbose = True
spelling_warning = False
spelling_word_list_filename = ["spelling-wordlist.txt"]


# CAUTION - You need to update these variables if EOPF-CPM is updated
# Sphinx variables for .rst files

eopf_cpm_version = "1.5.0"
python_supported_version = "3.11.0"
python_name_and_supported_version = "python=" + python_supported_version
python_tested_version = "3.11.4"
pip_supported_version = "23.3.1"

rst_prolog = """
    .. |eopf_cpm_version| replace:: {0}
    .. |python_supported_version| replace:: {1}
    .. |python_name_and_supported_version| replace:: {2}
    .. |python_tested_version| replace:: {3}
    .. |pip_supported_version| replace:: {4}
    """.format(
    eopf_cpm_version,
    python_supported_version,
    python_name_and_supported_version,
    python_tested_version,
    pip_supported_version,
)


# rst_epilog = '.. |python_version_to_use| replace:: %s' % python_version_to_use
