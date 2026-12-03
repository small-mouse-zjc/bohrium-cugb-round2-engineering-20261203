FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-impress fonts-dejavu-core fonts-noto-cjk && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/sciencecraft
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY sciencecraft ./sciencecraft
ENV PYTHONPATH=/opt/sciencecraft
ENTRYPOINT ["python", "-m", "sciencecraft"]
