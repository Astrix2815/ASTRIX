FROM python:3.11-slim
WORKDIR /app
# CJK font coverage prevents server-specific Unicode nicknames rendering as tofu boxes.
RUN apt-get update && apt-get install -y --no-install-recommends fonts-noto-cjk fonts-noto-core fonts-noto-extra \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PORT=7860
EXPOSE 7860
CMD ["python", "bot.py"]
