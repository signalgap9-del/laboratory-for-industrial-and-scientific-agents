FROM python:3.12-slim
WORKDIR /app
RUN useradd --system --create-home app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 8080
USER app
CMD ["python","app.py"]
