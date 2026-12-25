FROM python:3.12-slim
WORKDIR /app
COPY app.py planner.py ./
COPY static ./static
RUN useradd -r -u 10001 appuser
USER appuser
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
CMD ["python","app.py"]
