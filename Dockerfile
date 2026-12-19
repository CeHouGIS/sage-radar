FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=Asia/Shanghai
WORKDIR /app
COPY app ./app
RUN mkdir -p /app/data
EXPOSE 8000
CMD ["python", "app/server.py"]
