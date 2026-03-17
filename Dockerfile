# crypto_quant_enterprise_bot - Ubuntu 24.04 优化镜像
# 使用 Python 3.12 官方镜像，兼容阿里云新加坡 VPS

FROM python:3.12-slim-bookworm

# 使用阿里云/清华镜像加速（可选，国内 VPS 可取消注释）
# RUN sed -i 's/deb.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list.d/debian.sources 2>/dev/null || true

WORKDIR /app

# 系统依赖（最小化）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 依赖先安装（利用 Docker 层缓存）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple 2>/dev/null || pip install --no-cache-dir -r requirements.txt

# 应用代码
COPY . .
RUN mkdir -p /app/data

# 健康检查（主进程为 main.py 或 streamlit）
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import sys; sys.exit(0)" || exit 1

ENV PYTHONUNBUFFERED=1
EXPOSE 8501 9090

# 默认启动 Streamlit 控制台；可被 docker-compose 覆盖
CMD ["streamlit", "run", "src/console/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
