# The Ubuntu-built wheel needs a recent glibc.
FROM python:3.11-slim-trixie AS core

ENV PYTHONUNBUFFERED=1 \
    PATHWAY_THREADS=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1

RUN apt-get update && apt-get install -y --no-install-recommends libmagic1t64 libpq5 \
    && rm -rf /var/lib/apt/lists/*

# PyPI can publish the deltalake source archive before its platform wheels.
# This image has no Rust toolchain or linker. Pick the latest compatible wheel.
RUN --mount=type=bind,target=/wheels \
    pip install --no-cache-dir uv \
    && set -- /wheels/pathway-*.whl && test "$#" -eq 1 \
    && uv pip install --system --no-cache --only-binary deltalake "${1}[tests-core]"

WORKDIR /tests

FROM mcr.microsoft.com/azure-storage/azurite:3.35.0 AS azurite
RUN apk add --no-cache openssl

FROM core AS wordcount
RUN uv pip install --system --no-cache 'azure-storage-blob>=12,<13'

FROM core AS db-connectors
# The db_connectors conftest imports the common SQL and MongoDB clients.
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 openssl \
    && rm -rf /var/lib/apt/lists/*
RUN uv pip install --system --no-cache psycopg2-binary pymongo mysql-connector-python lz4 pymssql \
    'chromadb-client>=0.5,<2' 'qdrant-client>=1.9,<2' 'weaviate-client>=4.9,<4.19' 'pinecone>=5,<10' \
    'pymilvus>=2.6.19,<3' 'milvus-lite>=2.4.2,<3'

# Build the CPU model layer only for the last phase, after removing database containers.
FROM db-connectors AS db-leann
RUN uv pip install --system --no-cache --torch-backend cpu \
        'leann-core==0.3.7' 'leann-backend-hnsw==0.3.7' 'transformers>=4.53,<5' 'pydantic<2.14' \
    && python -c 'from huggingface_hub import snapshot_download; snapshot_download("facebook/contriever", allow_patterns=["*.json", "*.txt", "pytorch_model.bin", "model.safetensors"])'
ENV HF_HUB_OFFLINE=1

FROM core AS common
# The CLI example installs Pathway again with pip in its own virtualenv.
ENV PIP_ONLY_BINARY=deltalake
# The CLI repository test clones the example and checks the upstream commit count.
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

FROM core AS iceberg
# The merge-on-read tests construct manifests using PyIceberg's internal API.
RUN uv pip install --system --no-cache 'pyiceberg==0.9.1'

FROM core AS xpack
# MCP and the splitter need a tokenizer, but no inference framework.
RUN uv pip install --system --no-cache 'fastmcp>=2.12,<2.13' 'pydantic<2.14' \
        'transformers>=4.53,<5' 'langchain-text-splitters>=0.3,<0.4' \
    && python -c 'from transformers import AutoTokenizer; AutoTokenizer.from_pretrained("bert-base-uncased")'
ENV HF_HUB_OFFLINE=1

FROM core AS xpack-models
# A fresh child per test releases the previous model's memory.
RUN uv pip install --system --no-cache --torch-backend cpu \
        'sentence-transformers>=5.6' 'transformers>=4.53,<5' pytest-forked

FROM core AS xpack-parsers
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 libglib2.0-0t64 libgomp1 poppler-utils \
    && rm -rf /var/lib/apt/lists/*
ENV NLTK_DATA=/opt/nltk_data
# Only text and PDF formats are needed here.
RUN uv pip install --system --no-cache --torch-backend cpu \
        'docling>=2.159.2,<3' 'docling-core>=2.98,<3' 'paddlepaddle>=3.2,<3.3' \
        'paddleocr[doc-parser]>=3.3.1,<4' 'opencv-python<5' 'opencv-python-headless<5' \
        'unstructured~=0.18.18' 'pypdf>=6.21.4' pdf2image 'transformers>=4.53,<5' \
    && python -m nltk.downloader -d /opt/nltk_data punkt_tab averaged_perceptron_tagger_eng
