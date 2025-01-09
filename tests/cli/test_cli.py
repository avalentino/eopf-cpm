import pytest
from click.testing import CliRunner

from eopf.cli.cli import eopf_cli


@pytest.mark.unit
@pytest.mark.parametrize("opts", [[], ("--help",)])
def test_cli(opts):
    breakpoint()
    runner = CliRunner()
    r = runner.invoke(eopf_cli, args=opts)
    assert r.exit_code == 0
    print(r.output)
    assert (
        r.output
        == """Usage: eopf [OPTIONS] COMMAND [ARGS]...

Options:
  --help  Show this message and exit.

Commands:
  kafka-consumer  Get and load_file messages from kafka an execute EOTrigger
  qualitycontrol  CLI commands to run EOQC processor
  trigger         CLI commands to trigger EOProcessingUnit
  web-server      Run web services to run EOTrigger with post payload
"""
    )
