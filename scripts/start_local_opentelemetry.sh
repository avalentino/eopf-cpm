#!/usr/bin/env bash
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

set -euo pipefail

COMMAND="${1:-start}"
CONTAINER_ENGINE="${CONTAINER_ENGINE:-docker}"
CONTAINER_NAME="${OTEL_LOCAL_CONTAINER_NAME:-eopf-cpm-jaeger}"
JAEGER_IMAGE="${OTEL_LOCAL_JAEGER_IMAGE:-cr.jaegertracing.io/jaegertracing/jaeger:2.18.0}"
JAEGER_UI_PORT="${OTEL_LOCAL_JAEGER_UI_PORT:-16686}"
OTLP_GRPC_PORT="${OTEL_LOCAL_OTLP_GRPC_PORT:-4317}"
OTLP_HTTP_PORT="${OTEL_LOCAL_OTLP_HTTP_PORT:-4318}"

usage() {
    cat <<EOF
Usage: $0 [start|stop|restart|status|logs]

Starts a local Jaeger all-in-one container for OpenTelemetry traces.

Environment overrides:
  CONTAINER_ENGINE              Container CLI, default: docker
  OTEL_LOCAL_CONTAINER_NAME     Container name, default: eopf-cpm-jaeger
  OTEL_LOCAL_JAEGER_IMAGE       Jaeger image, default: cr.jaegertracing.io/jaegertracing/jaeger:2.18.0
  OTEL_LOCAL_JAEGER_UI_PORT     Host UI port, default: 16686
  OTEL_LOCAL_OTLP_GRPC_PORT     Host OTLP/gRPC port, default: 4317
  OTEL_LOCAL_OTLP_HTTP_PORT     Host OTLP/HTTP port, default: 4318

After start, configure CPM with:
  export OTEL_SERVICE_NAME=eopf-cpm-triggering-local
  export OTEL_TRACES_EXPORTER=otlp
  export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:${OTLP_GRPC_PORT}

Then open:
  http://localhost:${JAEGER_UI_PORT}
EOF
}

require_container_engine() {
    if ! command -v "${CONTAINER_ENGINE}" >/dev/null 2>&1; then
        echo "Container engine not found: ${CONTAINER_ENGINE}" >&2
        exit 1
    fi
}

container_exists() {
    "${CONTAINER_ENGINE}" container inspect "${CONTAINER_NAME}" >/dev/null 2>&1
}

container_running() {
    [ "$("${CONTAINER_ENGINE}" inspect -f '{{.State.Running}}' "${CONTAINER_NAME}" 2>/dev/null || true)" = "true" ]
}

start() {
    require_container_engine
    if container_running; then
        echo "OpenTelemetry trace viewer already running: ${CONTAINER_NAME}"
        echo "Jaeger UI: http://localhost:${JAEGER_UI_PORT}"
        return
    fi
    if container_exists; then
        "${CONTAINER_ENGINE}" rm "${CONTAINER_NAME}" >/dev/null
    fi

    "${CONTAINER_ENGINE}" run --rm -d \
        --name "${CONTAINER_NAME}" \
        -p "${JAEGER_UI_PORT}:16686" \
        -p "${OTLP_GRPC_PORT}:4317" \
        -p "${OTLP_HTTP_PORT}:4318" \
        "${JAEGER_IMAGE}" >/dev/null

    echo "OpenTelemetry trace viewer started: ${CONTAINER_NAME}"
    echo "Jaeger UI: http://localhost:${JAEGER_UI_PORT}"
    echo "OTLP/gRPC endpoint: http://localhost:${OTLP_GRPC_PORT}"
    echo "OTLP/HTTP endpoint: http://localhost:${OTLP_HTTP_PORT}"
}

stop() {
    require_container_engine
    if container_running; then
        "${CONTAINER_ENGINE}" stop "${CONTAINER_NAME}" >/dev/null
        echo "OpenTelemetry trace viewer stopped: ${CONTAINER_NAME}"
        return
    fi
    echo "OpenTelemetry trace viewer is not running: ${CONTAINER_NAME}"
}

status() {
    require_container_engine
    if container_running; then
        echo "running"
        echo "Jaeger UI: http://localhost:${JAEGER_UI_PORT}"
    else
        echo "stopped"
    fi
}

logs() {
    require_container_engine
    "${CONTAINER_ENGINE}" logs -f "${CONTAINER_NAME}"
}

case "${COMMAND}" in
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        stop
        start
        ;;
    status)
        status
        ;;
    logs)
        logs
        ;;
    -h|--help|help)
        usage
        ;;
    *)
        usage
        exit 2
        ;;
esac
