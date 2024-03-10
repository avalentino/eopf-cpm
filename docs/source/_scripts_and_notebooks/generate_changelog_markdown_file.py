import json
import os
import os.path as osp
from pathlib import Path
from typing import Dict

import gitlab
from dateutil import parser
from mdutils.mdutils import MdUtils  # type: ignore
from tomark import Tomark  # type: ignore


def gitlab_issue_to_json(your_gitlab_token: str, json_path: str):
    """
    Retrieve information on the different releases of cpm to build the changelog file

    Parameters
    ----------
    your_gitlab_token; str
        your gitlab access token to the project repository
    json_path: str
        path to the output json file containing information about milestones

    """
    # Dictionary with all issues per milestone
    all_issues: Dict = {}

    # Connection
    # private token or personal token authentication (self-hosted GitLab instance)
    gl = gitlab.Gitlab(url="https://gitlab.eopf.copernicus.eu", private_token=your_gitlab_token)

    # Get the right project from the list of eopf projects
    project = gl.projects.get(14)

    # Get all possible milestones from the project
    datetime_list = [
        parser.parse(milestone.attributes["released_at"]).strftime("%d/%m/%Y")
        for milestone in project.releases.list(get_all=True)
    ]

    milestone_list = zip(
        [milestone.attributes["name"] for milestone in project.releases.list(get_all=True)],
        datetime_list,
    )

    # Fill the json file with the information of each milestone
    for milestone_info in list(milestone_list):
        milestone_name, milestone_date = milestone_info[0], milestone_info[1]
        closed_issues = project.issues.list(state="closed", milestone=milestone_name)
        open_issues = project.issues.list(state="opened", milestone=milestone_name)
        all_issues[milestone_name] = {
            "release_date": milestone_date,
            "issues": [
                {
                    "id": x.attributes["iid"],
                    "state": x.attributes["state"],
                    "title": x.attributes["title"],
                }
                for x in closed_issues + open_issues  # type: ignore
            ],
        }

    # Write the final dirctionary to a Python file
    print("json path vaut: ", json_path)
    with open(json_path, "w") as fp:
        json.dump(all_issues, fp)


def generate_markdown_from_json(json_input_path: str, markdown_path: str):
    """
    Generate the changelog markdown file from the json data

    Parameters
    ----------
    json_path: str
        path to the json file containing information about milestones

    markdown_path: str
        path to the output changelog markdown file
    """

    with open(json_input_path) as json_file:
        issue_dict = json.load(json_file)

        # Generate the structure of our markdown file
        mdFile = MdUtils(file_name=markdown_path, title="EOPF-CPM changelog file")
        mdFile.new_paragraph("All notable changes to the EOPF-CPM are documented in this file. \n\n")

        for milestone, content in issue_dict.items():
            mdFile.new_header(level=1, title="Milestone " + milestone + " - " + content["release_date"])
            if len(content["issues"]) != 0:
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

    gitlab_issue_to_json(your_gitlab_token, json_path)

    # Generate markdown file from json data
    generate_markdown_from_json(json_path, markdown_path)
