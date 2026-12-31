# Build from the repository root: docker build -f docker/Dockerfile -t fastui-mcp .
ARG PYTHON_IMAGE=python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

FROM ${PYTHON_IMAGE} AS dependencies
COPY requirements.txt /tmp/constraints.txt
# Resolve only the offline server's dependency tree using the repository pins.
RUN python -m pip install --no-cache-dir --no-compile --only-binary=:all: \
    --prefix=/install -c /tmp/constraints.txt mcp python-dotenv

FROM ${PYTHON_IMAGE} AS app
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FASTUI_MODE=demo FASTUI_SCENARIO=infrastructure
COPY --from=dependencies /install/ /usr/local/
COPY server.py ./
COPY fastui_mcp/__init__.py fastui_mcp/config.py fastui_mcp/server.py ./fastui_mcp/
COPY fastui_mcp/fixtures/demo.json ./fastui_mcp/fixtures/
USER 10001:10001

FROM app AS verify
COPY verify.py ./
COPY tests/__init__.py tests/verify.py ./tests/
RUN --network=none python -m pip --no-cache-dir check && python verify.py

FROM app AS runtime
LABEL org.opencontainers.image.title="FastUI MCP" \
      org.opencontainers.image.description="Synthetic incident investigation tools over MCP stdio" \
      org.opencontainers.image.source="https://github.com/AbdaCharrade/FastUI-MCP"
CMD ["python", "server.py"]
