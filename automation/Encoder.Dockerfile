FROM python:3.11-slim
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.7.1 && \
    pip install --no-cache-dir sentence-transformers==5.1.2 transformers==4.57.3 && \
    useradd --create-home worker && mkdir /models && chown worker /models
COPY encoder.py /app/encoder.py
USER worker
CMD ["python", "/app/encoder.py"]
