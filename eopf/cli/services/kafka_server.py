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
"""
kafka_server.py

Kafka consumer service implementation
"""

import logging
import warnings

import click
import yaml

from eopf.cli.cli import async_cmd, setup_cli_basic_logging
from eopf.cli.configuration import load_default_cli_configuration
from eopf.triggering.runner import EORunner

logger = logging.getLogger("eopf")


@click.command(
    name="kafka-consumer",
    help="Consume Kafka messages and execute EOTrigger.",
)
@click.option(
    "--kafka-server",
    default="127.0.0.1:9092",
    show_default=True,
    help="Kafka server information.",
)
@click.option(
    "--kafka-topic",
    default="run",
    show_default=True,
    help="Kafka topic.",
)
@async_cmd
async def kafka_consumer_cli(kafka_server: str, kafka_topic: str) -> None:
    """Run EOTrigger for each message consumed from Kafka."""
    load_default_cli_configuration()
    setup_cli_basic_logging()
    warnings.warn("Kafka call is deprecated, no guarantee to work", DeprecationWarning)

    try:
        from aiokafka import AIOKafkaConsumer
    except ImportError as exc:
        logger.error("Can't use Kafka command without aiokafka installed")
        raise click.ClickException("Can't use Kafka command without aiokafka installed") from exc

    consumer = AIOKafkaConsumer(kafka_topic, bootstrap_servers=kafka_server)
    await consumer.start()

    try:
        async for msg in consumer:
            logger.info(f"Consume message {msg} for {kafka_server}/{kafka_topic}")
            try:
                EORunner().run(yaml.safe_load(msg.value))
            except Exception as exc:
                logger.exception(exc)
    finally:
        await consumer.stop()
