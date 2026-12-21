FROM python:3.14-slim

# uv installs the locked dependencies; the version matches local development.
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1
# Print each log line as it happens, not all at once when the job ends.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first, so a code-only change reuses this layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-dev

RUN useradd --system bg-news
USER bg-news

# Starts the job; arguments given to the container are passed on to it.
ENTRYPOINT ["/app/.venv/bin/job"]
