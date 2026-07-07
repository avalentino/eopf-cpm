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
web_server.py

HTTP sync service implementation
"""

import logging
import traceback

import click
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from eopf.cli.cli import setup_cli_basic_logging
from eopf.cli.configuration import load_default_cli_configuration
from eopf.triggering.runner import EORunner

logger = logging.getLogger("eopf")


def create_web_app() -> FastAPI:
    """Create the FastAPI application."""
    app = FastAPI()

    @app.post("/run")
    async def run_request(request: Request) -> JSONResponse:
        """Execute EOTrigger.run from a POST payload."""
        try:
            payload_json = await request.json()

            if not payload_json:
                return JSONResponse(
                    content={"err": "Empty payload"},
                    status_code=400,
                )
            logger.info(f"Triggered with {payload_json}")
            EORunner().run(payload_json)
            return JSONResponse(content={}, status_code=200)
        except Exception as exc:
            logger.exception(exc)
            return JSONResponse(
                content={"err": traceback.format_exc()},
                status_code=200,
            )

        return JSONResponse(content={"err": traceback.format_exc()}, status_code=500)

    return app


@click.command(
    name="web-services",
    help="Run web services to execute EOTrigger from POST payloads.",
)
@click.option(
    "--host",
    default="127.0.0.1",
    show_default=True,
    help="Host to bind.",
)
@click.option(
    "--port",
    default=8080,
    type=int,
    show_default=True,
    help="Port to bind.",
)
@click.option(
    "--log-level",
    default="info",
    show_default=True,
    help="Uvicorn log level.",
)
def web_services_cli(host: str, port: int, log_level: str) -> None:
    """Start the web service."""
    load_default_cli_configuration()
    setup_cli_basic_logging()
    uvicorn.run(create_web_app(), host=host, port=port, log_level=log_level)
