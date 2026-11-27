FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY cyberforge cyberforge
RUN useradd --uid 10001 --create-home app && mkdir -p /data && chown 10001:10001 /data
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1 CYBERFORGE_DB=/data/cyberforge.db
EXPOSE 8000
CMD ["uvicorn","cyberforge.api:app","--host","0.0.0.0","--port","8000","--no-access-log","--timeout-graceful-shutdown","30"]
