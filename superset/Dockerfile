FROM apache/superset:4.1.1
USER root
RUN pip install --no-cache-dir pymysql cryptography
COPY superset_config.py sentrix_api.py /app/pythonpath/
USER superset
