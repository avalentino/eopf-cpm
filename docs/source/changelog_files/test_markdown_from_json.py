import json

import jsonschema2md

parser = jsonschema2md.Parser(
    examples_as_yaml=False,
    show_examples="all",
)
import os.path as osp

PATH_TO_FILE = "/home/mcolinde/Documents/DPR/CPM/eopf-cpm/docs/source/changelog_files/"

json_input_path = osp.join(PATH_TO_FILE, "template_to_fill.json")
md_output_file = osp.join(PATH_TO_FILE, "automatic_changelog.md")

with open(json_input_path, "r") as json_file:
    md_lines = parser.parse_schema(json.load(json_file))

with open(md_output_file, "w", encoding="utf-8") as output_markdown:
    output_markdown.writelines(md_lines)

# print(''.join(md_lines))
