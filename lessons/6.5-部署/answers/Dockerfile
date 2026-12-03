FROM python:3.12-slim
WORKDIR /app
COPY examples/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY answers/app.py answers/practice.py ./
USER 10001
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
