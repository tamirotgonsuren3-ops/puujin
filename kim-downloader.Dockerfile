FROM --platform=linux/amd64 continuumio/miniconda3:latest

ENV DEBIAN_FRONTEND=noninteractive

# Install wgrib2 via conda and other tools via apt
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    jq \
    curl \
    wget \
    ca-certificates \
    && \
    conda install -c conda-forge wgrib2 -y && \
    conda clean -ya && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /pipeline
COPY fetch_kim.sh .
COPY process_kim.sh .
COPY kim-downloader-entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]