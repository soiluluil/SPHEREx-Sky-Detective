FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY pyproject.toml ./
COPY app ./app
COPY web ./web
RUN pip install --no-cache-dir --index-url https://pypi.org/simple .
RUN useradd --create-home --uid 10001 appuser && mkdir -p /srv/cache /srv/data && chown -R appuser:appuser /srv
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
