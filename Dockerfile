FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY profile.example.json ./
RUN pip install --no-cache-dir --no-deps .

ENTRYPOINT ["job-scout"]
CMD ["scan", "--demo", "--dry-run"]
