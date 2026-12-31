FROM python:3.12-slim
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright
WORKDIR /app
COPY pyproject.toml .
COPY app/ app/
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1
RUN pip install --no-cache-dir . && python -m playwright install --with-deps chromium && useradd --create-home appuser
USER appuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
