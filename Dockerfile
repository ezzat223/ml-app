# syntax=docker/dockerfile:1
ARG BASE_REGISTRY=docker.io
FROM ${BASE_REGISTRY}/library/python:3.13-slim AS build
ARG PIP_INDEX_URL=https://pypi.org/simple
ARG PIP_TRUSTED_HOST=
COPY requirements.txt /tmp/
RUN python -m venv /venv && /venv/bin/pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt

FROM ${BASE_REGISTRY}/library/python:3.13-slim
# pip is not needed at run time, and leaving it out removes a source of CVE findings.
RUN pip uninstall -y pip && useradd --uid 10001 --no-create-home app
COPY --from=build /venv /venv
COPY src/mlapp /app/mlapp
ENV PATH=/venv/bin:$PATH PYTHONPATH=/app PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8000
HEALTHCHECK CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
CMD ["uvicorn", "--factory", "mlapp.app:from_env", "--host", "0.0.0.0", "--port", "8000"]
