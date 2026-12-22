FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 STATE_FILE=/data/message_id
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY tests ./tests
RUN python -m unittest discover -s tests -t . \
 && useradd --system bot && install -d -o bot /data
USER bot
VOLUME /data
CMD ["python", "main.py"]
