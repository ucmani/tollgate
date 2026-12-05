FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m app && mkdir /data && chown app /data
USER app
ENV KEYS_DB_PATH=/data/keys.db
EXPOSE 8080
CMD ["uvicorn", "tollgate.main:app", "--host", "0.0.0.0", "--port", "8080"]