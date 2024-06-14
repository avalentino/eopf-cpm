import toml
import yaml


def get_pyproject_dependencies(pyproject_path="pyproject.toml", additional_targets=None):
    """Extract dependencies from pyproject.toml."""
    with open(pyproject_path, "r") as f:
        pyproject_data = toml.load(f)

    dependencies = pyproject_data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    # Handle dependencies from 'project' if using PEP 621:
    if not dependencies:
        dependencies = pyproject_data.get("project", {}).get("dependencies", [])
        if additional_targets:
            for addo in additional_targets:
                for x in pyproject_data.get("project", {}).get("optional-dependencies", {}).get(addo, []):
                    if "eopf" not in x and "mypy" not in x:
                        dependencies.append(x)

        return dependencies

    return [f"{dep}=={version}" if version != "*" else dep for dep, version in dependencies.items()]


def update_precommit_config(dependencies, precommit_path=".pre-commit-config.yaml"):
    """Update .pre-commit-config.yaml with additional dependencies."""
    with open(precommit_path, "r") as f:
        precommit_data = yaml.safe_load(f)

    for repo in precommit_data["repos"]:
        for hook in repo["hooks"]:
            if "additional_dependencies" in hook:
                hook["additional_dependencies"] = dependencies

    with open(precommit_path, "w") as f:
        yaml.safe_dump(precommit_data, f)


if __name__ == "__main__":
    deps = get_pyproject_dependencies(additional_targets=["typing"])
    update_precommit_config(deps)
    print("Updated .pre-commit-config.yaml with pyproject.toml dependencies.")
