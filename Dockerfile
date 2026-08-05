# Build stage (build wheel + export locked deps)
FROM python:3.13-bookworm AS build

WORKDIR /opt/eopf-cpm
COPY pyproject.toml uv.lock ./
COPY . .

# Install uv (recommended for containers)
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH=/root/.local/bin:/root/.cargo/bin:$PATH

# Build a wheel for the project (non-editable install later)
RUN uv build --wheel --out-dir /opt/dist

# Export locked, runtime-only requirements from uv.lock
RUN uv export \
    --frozen \
    --no-dev \
    --extra cluster-plugin \
    --no-editable \
    --no-emit-workspace \
    -o /opt/requirements.txt


# Final stage (install into system Python)
FROM python:3.13.12-bookworm

ARG CI_COMMIT_SHA
LABEL org.opencontainers.image.title="EOPF CPM Dask runtime"
LABEL org.opencontainers.image.description="Dask runtime environment including the EOPF CPM library"
LABEL org.opencontainers.image.source="https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/"
LABEL org.opencontainers.image.url="https://gitlab.eopf.copernicus.eu/cpm/eopf-cpm/-/blob/main/Dockerfile"
LABEL org.opencontainers.image.revision="$CI_COMMIT_SHA"
LABEL org.opencontainers.image.vendor="ESA"
LABEL org.opencontainers.image.authors="CS - SOPRA STERIA"
LABEL org.opencontainers.image.base.name="python:3.13.12-bookworm"

# Install uv (runtime only needed for install step; you can remove it after if you want)
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH=/root/.local/bin:/root/.cargo/bin:$PATH



# Install deps + install your wheel into system site-packages
COPY --from=build /opt/requirements.txt /opt/requirements.txt
COPY --from=build /opt/dist /opt/dist

WORKDIR /tmp
RUN set -eux; \
    uv pip install --system -r /opt/requirements.txt; \
    WHEEL="$(ls -1 /opt/dist/*.whl | head -n 1)"; \
    uv pip install --system --no-deps "$WHEEL"

# Some Dask launchers still call the legacy executable names directly.
RUN set -eux; \
    printf '%s\n' '#!/bin/sh' 'exec dask scheduler "$@"' > /usr/local/bin/dask-scheduler; \
    printf '%s\n' '#!/bin/sh' 'exec dask worker "$@"' > /usr/local/bin/dask-worker; \
    chmod +x /usr/local/bin/dask-scheduler /usr/local/bin/dask-worker
LABEL org.opencontainers.image.base.name="python:3.13.12-bookworm"

# Create a non-root user to run as
RUN useradd --create-home --user-group --uid 1000 dask
USER dask:dask
WORKDIR /home/dask/
