#
# Copyright 2026 CS - SOPRA STERIA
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
import json
import os
import os.path as osp
from pathlib import Path
from typing import Dict

import gitlab
from dateutil import parser
from mdutils.mdutils import MdUtils  # type: ignore
from tomark import Tomark  # type: ignore

"""
This script allows to generate the changelog file for the eopf-cpm project.

Note:

The generated changelog file (located on path=PATH_TO_CHANGELOG_DATA) is written in an intermediate path.
Indeed, in the final changelog file (CHANGELOG.md located at the root folder of the project) we want to be
able to add additional modifications by hand on top of what has been generated automatically. We don't want
the manual changes to be overwritten every time the changelog script is run, that's why the automatically
generated part of the changelog is written on a separated path.
"""


def gitlab_issue_to_json(your_gitlab_token: str, cpm_project_id: int, json_path: str):
    """
    Retrieve information on the different releases of cpm to build the changelog file

    Parameters
    ----------
    your_gitlab_token: str
        your gitlab access token to the project repository
    cpm_project_id:
        gitlab identifier for the current project
    json_path: str
        path to the output json file containing information about milestones

    """
    # Dictionary with all issues per milestone
    all_issues: Dict = {"current_release": {}, "released": {}, "unreleased": {}}

    # Connection
    # private token or personal token authentication (self-hosted GitLab instance)
    gl = gitlab.Gitlab(url="https://gitlab.eopf.copernicus.eu", private_token=your_gitlab_token)

    # Get the right project from the list of eopf projects
    project = gl.projects.get(cpm_project_id)

    # Get all possible milestones from the project
    datetime_list = [
        parser.parse(milestone.attributes["released_at"]).strftime("%d/%m/%Y")
        for milestone in project.releases.list(get_all=True)
    ]

    release_list = zip(
        [release.attributes["name"] for release in project.releases.list(get_all=True)],
        [release.attributes["description"] for release in project.releases.list(get_all=True)],
        datetime_list,
    )

    # Get all active milestone
    active_milestone_list = [x for x in project.milestones.list(get_all=True) if x.expired is False]

    # Build a dictionary with the information of each release
    for i, (release_name, release_description, release_date) in enumerate(list(release_list)):

        closed_issues = project.issues.list(state="closed", milestone=release_name, get_all=True)
        open_issues = project.issues.list(state="opened", milestone=release_name, get_all=True)

        # Current release
        if i == 0:
            all_issues["current_release"][release_name] = {
                "release_date": release_date if release_date else "Unknown",
                "description": release_description,
                "issues": [
                    {
                        "id": x.attributes["iid"],
                        "state": x.attributes["state"],
                        "title": x.attributes["title"],
                    }
                    for x in open_issues + closed_issues  # type: ignore
                ],
            }

        # Older releases
        else:
            all_issues["released"][release_name] = {
                "release_date": release_date if release_date else "Unknown",
                "description": release_description,
                "issues": [
                    {
                        "id": x.attributes["iid"],
                        "state": x.attributes["state"],
                        "title": x.attributes["title"],
                    }
                    for x in open_issues + closed_issues  # type: ignore
                ],
            }

    # Add information on unreleased milestones in the dictionary
    for active_milestone_info in active_milestone_list:
        milestone_name, milestone_description, milestone_date = (
            active_milestone_info.title,
            active_milestone_info.description,
            active_milestone_info.due_date,
        )
        closed_issues = project.issues.list(state="closed", milestone=milestone_name, get_all=True)
        open_issues = project.issues.list(state="opened", milestone=milestone_name, get_all=True)
        all_issues["unreleased"][milestone_name] = {
            "due_date": milestone_date if milestone_date else "Unknown",
            "description": milestone_description,
            "issues": [
                {
                    "id": x.attributes["iid"],
                    "state": x.attributes["state"],
                    "title": x.attributes["title"],
                }
                for x in open_issues + closed_issues  # type: ignore
            ],
        }

    # Write the final dirctionary to a Python file
    with open(json_path, "w") as fp:
        json.dump(all_issues, fp)


def generate_markdown_from_json(json_input_path: str, markdown_path: str):
    """
    Generate the changelog markdown file from the json data

    Parameters
    ----------
    json_input_path: str
        path to the json file containing information about milestones

    markdown_path: str
        path to the output changelog markdown file
    """

    with open(json_input_path) as json_file:
        issue_dict = json.load(json_file)

        # Generate the structure of our markdown file
        mdFile = MdUtils(file_name=markdown_path, title="EOPF-CPM changelog file")
        mdFile.new_paragraph("All notable changes to the EOPF-CPM are documented in this file. \n\n")

        # Section for the current release
        mdFile.new_header(level=1, title="Current release")
        for release, content in issue_dict["current_release"].items():
            mdFile.new_header(level=2, title="Release " + release + " - Due date: " + content["release_date"])
            mdFile.new_header(level=3, title="Description")
            mdFile.new_paragraph(content["description"])
            if len(content["issues"]) != 0:
                mdFile.new_header(level=3, title="Issues")
                mdFile.new_paragraph(Tomark.table(content["issues"]))
            mdFile.write("\n\n")

        # Section for unreleased milestones
        mdFile.new_header(level=1, title="Future/unreleased milestones")
        for milestone, content in issue_dict["unreleased"].items():
            mdFile.new_header(level=2, title="Milestone " + milestone + " - Due date: " + content["due_date"])
            mdFile.new_header(level=3, title="Description")
            mdFile.new_paragraph(content["description"])
            if len(content["issues"]) != 0:
                mdFile.new_header(level=3, title="Issues")
                mdFile.new_paragraph(Tomark.table(content["issues"]))
            mdFile.write("\n\n")

        # Section for passed releases
        mdFile.new_header(level=1, title="Past releases")
        for release, content in issue_dict["released"].items():
            mdFile.new_header(level=2, title="Release " + release + " - Release date: " + content["release_date"])
            mdFile.new_header(level=3, title="Description")
            mdFile.new_paragraph(content["description"])
            if len(content["issues"]) != 0:
                mdFile.new_header(level=3, title="Issues")
                mdFile.new_paragraph(Tomark.table(content["issues"]))
            mdFile.write("\n\n")

        mdFile.create_md_file()


if __name__ == "__main__":
    # Input variables

    # You first have to set this environment variable with your Gitlab token
    # Use the following command in a command prompte: export your_eopf_gitlab_token="VALUE_OF_YOUR_TOKEN"
    your_gitlab_token = os.getenv("your_eopf_gitlab_token")
    cpm_project_id = 14

    # Generate intermediary and output files in the /build/changelog_files folder of the documentation
    PATH_TO_CHANGELOG_DATA = osp.join(Path(__file__).parents[2].absolute().as_posix(), "build", "changelog_files")

    # Check if the folder to write json data exists and create it if it is not the case
    if not os.path.exists(PATH_TO_CHANGELOG_DATA):
        os.makedirs(PATH_TO_CHANGELOG_DATA)

    # osp.abspath(os.path.join(os.getcwd()))
    json_path = osp.join(PATH_TO_CHANGELOG_DATA, "changelog_content.json")
    markdown_path = osp.join(PATH_TO_CHANGELOG_DATA, "changelog.md")
    # Generate json data from the gitlab cpm project

    if not your_gitlab_token:
        raise KeyError(
            "You first have to define your Gitlab token -> use the following command:"
            "export your_eopf_gitlab_token= 'YOUR_GITLAB_TOKEN'"
            "In order to generate your token, follow the instructions on"
            "https://sde.pages.eopf.copernicus.eu/sde/main/user-manual/gitlab-setup.html",
        )

    gitlab_issue_to_json(your_gitlab_token, cpm_project_id, json_path)

    # Generate markdown file from json data
    generate_markdown_from_json(json_path, markdown_path)
