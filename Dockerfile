# Interactive Python with the tradingeconomics package built from this
# repository's code, plus the examples from
# https://github.com/tradingeconomics/tradingeconomics.

# --- Stage 1: build the package from the code in this repository
FROM python:3.14-slim AS package

WORKDIR /src
# Only the files the package needs: never the whole folder, which can hold
# local files such as API keys (see also .dockerignore).
COPY setup.py setup.cfg README.rst MANIFEST.in ./
COPY tradingeconomics ./tradingeconomics
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /dist .

# --- Stage 2: fetch the newest examples (git stays out of the final image)
FROM python:3.14-slim AS examples

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN git clone -q --depth 1 https://github.com/tradingeconomics/tradingeconomics /examples \
    && rm -rf /examples/.git

# --- Stage 3: the image people run
FROM python:3.14-slim

COPY --from=package /dist /tmp/dist
RUN pip install --no-cache-dir /tmp/dist/*.whl && rm -rf /tmp/dist

# Run as an ordinary user, not root. The user owns the working folder so
# examples can save files there.
RUN useradd --create-home --uid 1000 te \
    && install -d -o te -g te /tradingeconomics

WORKDIR /tradingeconomics
COPY --from=examples --chown=te:te /examples ./

USER te

CMD ["python"]

# Build
# docker build -t tradingeconomics/python:latest .

# run
# docker run -it --name te-python tradingeconomics/python:latest

# push
# docker push tradingeconomics/python:latest
