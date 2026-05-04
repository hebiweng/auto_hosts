FROM python:3.13-slim

LABEL maintainer="auto_hosts"
LABEL description="多源 DNS 聚合解析 · 智能 Hosts 管理工具"

RUN apt-get update && \
    apt-get install -y --no-install-recommends openssh-client && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 5678

CMD ["python", "-c", "from auto_hosts.app import run_dev_server; run_dev_server(host='0.0.0.0', open_browser=False)"]
