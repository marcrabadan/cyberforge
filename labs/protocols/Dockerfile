FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt pika==1.3.2
COPY cyberforge cyberforge
COPY labs/protocols/exercise.py .
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-u", "exercise.py"]
