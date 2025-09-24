from pathlib import Path

import click
from defusedxml.ElementTree import parse

from eopf.cli.merge_l0_safe_manifests import merge_manifests


@click.command()
@click.argument("manifest_paths", type=click.Path(exists=True), nargs=-1)
@click.option("-o", "--output-path", type=click.Path(), required=True)
def main(manifest_paths: tuple[str, ...], output_path: Path) -> None:
    """Merge multiple Sentinel-1 IW manifest files into a single manifest file.

    Args:
        manifest_paths: Paths to input manifest files
        output_path: Path where merged manifest will be saved
    """
    manifests = [parse(str(path)) for path in manifest_paths]

    merged_manifest = merge_manifests(*manifests)
    merged_manifest.write(str(output_path))


if __name__ == "__main__":
    main()
