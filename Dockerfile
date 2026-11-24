FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CYBERFORGE_DATA=/data CYBERFORGE_BIND=0.0.0.0
RUN mkdir /data && chown 10001:10001 /data
COPY cyberforge ./cyberforge
COPY web ./web
COPY scenarios ./scenarios
COPY missions ./missions
USER 10001:10001
EXPOSE 8080
CMD ["python","-m","cyberforge"]
