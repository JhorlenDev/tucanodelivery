FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.in .
RUN pip install --no-cache-dir -r requirements.in
COPY . .
RUN useradd --create-home appuser && mkdir -p /media && chown appuser:appuser /media
USER appuser
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
