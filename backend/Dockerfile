# syntax=docker/dockerfile:1
FROM python:3.12-slim

# mysqlclient (via flask-mysqldb) needs the MySQL/MariaDB client dev headers
# and a compiler to build its C extension. curl is used by the healthcheck.
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        default-libmysqlclient-dev \
        pkg-config \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /backend
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["python", "app.py"]
