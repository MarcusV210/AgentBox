FROM python:3.12-slim
COPY src/agentbox/worker.py /opt/worker.py
WORKDIR /workspace
USER 65534:65534
CMD ["sleep", "infinity"]
