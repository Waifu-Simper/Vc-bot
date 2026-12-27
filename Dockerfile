FROM python:3.13-slim
WORKDIR /app
COPY requirements-lock.txt ./
RUN pip install --no-cache-dir -r requirements-lock.txt
COPY patch_voice_resume.py ./
RUN python patch_voice_resume.py
COPY bot.py ./
RUN useradd --create-home bot
USER bot
CMD ["python", "-u", "bot.py"]
