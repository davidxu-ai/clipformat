FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY clipformat ./clipformat
RUN useradd --system app
USER app
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
# Un solo proceso: las sesiones viven en memoria.
CMD ["python", "-m", "clipformat"]
