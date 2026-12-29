FROM python:3.12-slim AS build
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
RUN --mount=type=secret,id=build_ca,target=/etc/ssl/certs/ca-certificates.crt pip install --no-cache-dir uv==0.13.9
ARG WITH_OCR=0
# Read only the source allowlist in .dockerignore. Never copy a user's working tree.
RUN --mount=type=bind,target=/src \
    --mount=type=secret,id=build_ca,target=/etc/ssl/certs/ca-certificates.crt \
    set -eu; \
    export UV_PROJECT_ENVIRONMENT=/app/.venv UV_SYSTEM_CERTS=true UV_NO_CACHE=1; \
    cd /src; \
    if [ "$WITH_OCR" = "1" ]; then \
        uv sync --frozen --no-dev --no-editable --extra ocr; \
        /app/.venv/bin/python -I tools/setup_ocr.py; \
    else \
        uv sync --frozen --no-dev --no-editable; \
    fi; \
    cd /app; \
    mkdir examples; \
    cp -R /src/examples/live examples/; \
    cp /src/LICENSE /src/THIRD_PARTY_NOTICES.md .; \
    chmod -R a+rX examples LICENSE THIRD_PARTY_NOTICES.md

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/home/fundradar
RUN useradd --create-home --uid 10001 fundradar && mkdir /app/.fundradar && chown 10001 /app/.fundradar
COPY --from=build /app/ /app/
USER 10001
ENTRYPOINT ["/app/.venv/bin/fundradar"]
CMD ["demo"]
