FROM python:3.12-slim AS build

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      build-essential \
      python3-dev && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY requirements.txt setup.py setup.cfg MANIFEST.in ./
COPY skystream/ skystream/

RUN pip install --no-cache-dir setuptools wheel Cython && \
    pip install --no-cache-dir --no-build-isolation -r requirements.txt && \
    python setup.py build_ext --inplace

FROM python:3.12-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      tini && \
    rm -rf /var/lib/apt/lists/*

COPY --from=build /build /app
COPY --from=build /usr/local /usr/local

WORKDIR /app

EXPOSE 8000/tcp

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["gunicorn", "-b", "0.0.0.0:8000", "--worker-class", "gevent", "-w", "12", "skystream.api:app"]
