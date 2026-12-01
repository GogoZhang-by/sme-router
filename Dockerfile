# 复现环境：无 GPU 依赖，纯 CPU 即可跑通全流程（约 15 秒）。
FROM python:3.12-slim

WORKDIR /app

# 数据（data/processed、data/graph）随仓库提交，构建期无需重新生成。
COPY . .
RUN pip install --no-cache-dir -e .

CMD ["python", "-m", "sme_router.pipeline", "--stage", "all"]
