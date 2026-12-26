FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY configs ./configs
ENV MAWJA_HOME=/app MAWJA_DATA=/data NUMBA_CACHE_DIR=/tmp/numba PYTHONUNBUFFERED=1
RUN useradd --create-home app && mkdir -p /data && chown -R app /app /data
USER app
VOLUME /data
EXPOSE 8000
CMD ["mawja", "serve", "--host", "0.0.0.0"]
