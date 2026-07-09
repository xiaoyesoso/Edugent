FROM docker.m.daocloud.io/library/python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

COPY src/ ./src/
COPY tests/ ./tests/
COPY scripts/ ./scripts/
COPY Makefile .
COPY .env .

# 垂类数据资产持久化目录
RUN mkdir -p /app/data

ENV PYTHONPATH=/app/src
ENV CLASSMIND_DB_PATH=/app/data/classmind.db
EXPOSE 8765

CMD ["uvicorn", "classmind.web.main:app", "--host", "0.0.0.0", "--port", "8765"]
