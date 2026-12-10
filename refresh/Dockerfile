FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 BUILDCRAFT_RANK_BIND=0.0.0.0 PORT=8080
COPY scripts /app/scripts
COPY references /app/references
COPY refresh /app/refresh
USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/refresh/service.py"]
