# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html
import itertools
import os

import git

# -- Project information -----------------------------------------------------
from eopf import __version__

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
# import os
# import sys
# sys.path.insert(0, os.path.abspath('.'))


project = "EOPF Core Python Modules"
copyright = "2022, ESA"
author = "CSGroup"

# The full version, including alpha/beta/rc tags
release = __version__


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    "sphinxcontrib.apidoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.intersphinx",
    "jupyter_sphinx",
    "nbsphinx",
    "sphinx_multiversion",
]

# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = []


# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
#
html_theme = "sphinx_book_theme"
html_theme_options = dict(
    repository_url="https://github.com/CSC-DPR/eopf-cpm",
    repository_branch="main",
    use_repository_button=True,
    use_edit_page_button=False,
    home_page_in_toc=False,
    logo_only=True,
)
html_logo = "_static/EOPF_CPM_logo.png"
html_favicon = "_static/EOPF_CPM_icon.png"
html_title = "EOPF - Core Python Modules"
# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = ["_static"]
html_sidebars = {"**": ["sidebar-logo.html", "search-field.html", "sbt-sidebar-nav.html", "versioning.html"]}


# Compute sphinx-multiversion options
parent_path_git_repo = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..")
print("Git repository:", parent_path_git_repo)

if ".git" in os.listdir(parent_path_git_repo):
    git_repo = git.Repo(parent_path_git_repo)

    tagNames = [t.name for t in git_repo.tags]
    print("Processing git tags:", tagNames)

    # Sort the tags by numeric value: 2.0.0 is later than 1.0.0
    # and 0.11.0 is later than 0.9.0
    tags = sorted(
        map(lambda x: x.name.strip("v"), git_repo.tags),
        key=lambda x: [int(d, base=16) for d in x.split(".")],
        reverse=True,
    )  # order tags for filtering
    print("Sorted tags:", tags)

    tags_filter = []
    for version, group in itertools.islice(
        itertools.groupby(tags, key=lambda x: x.split(".")[0]),
        2,
    ):  # iter over last 2 majeurs
        for v, g in itertools.islice(
            itertools.groupby(group, key=lambda x: x.split(".")[1]),
            1,
        ):  # iter over last mineur
            first, *_ = g  # get last patch version
            tags_filter.append(first)
    print("Retained tags:", tags_filter)

    smv_tag_whitelist = rf'^({"|".join(tags_filter)}).*$'
    smv_remote_whitelist = "origin"
    # All checked out branches: The branches are handled
    # by the CI pipeline. Only main, develop and the
    # feature branch are expected to exist
    smv_branch_whitelist = r"^.*$"

    print("smv_tag_whitelist:", smv_tag_whitelist)
    print("smv_remote_whitelist:", smv_remote_whitelist)
    print("smv_branch_whitelist:", smv_branch_whitelist)
else:
    print("Cannot find '.git' in", parent_path_git_repo)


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
