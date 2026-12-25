FROM python:3.12-alpine
WORKDIR /srv
COPY catalog/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common.py .
COPY catalog/ ./catalog/
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8080
CMD ["python","-m","catalog.app"]
