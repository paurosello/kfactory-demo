FROM python:3.12.15-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-compile -r requirements.txt
COPY app/ app/

# Numeric user, so the kubelet can check runAsNonRoot without a passwd lookup.
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "app"]
