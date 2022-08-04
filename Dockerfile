FROM python:3.9.13-bullseye

# Install all CPM dependencies, both runtime and development tools
COPY . /opt/eopf-cpm
RUN pip install --user --no-cache-dir /opt/eopf-cpm /opt/eopf-cpm[dev]
