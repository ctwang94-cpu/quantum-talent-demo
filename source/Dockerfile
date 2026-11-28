FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY 系统程序 /app/系统程序
COPY 系统配置 /app/系统配置
COPY 数据文件 /app/数据文件
COPY 模拟数据_500人 /app/模拟数据_500人
COPY 能力模型研究 /app/能力模型研究
EXPOSE 8765
CMD ["python3", "系统程序/app.py", "--host", "0.0.0.0", "--port", "8765"]
