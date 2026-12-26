FROM python:3.13-slim
WORKDIR /app

# Libraries first: Docker reuses this layer when only our code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chmod=755 phisheye phisheye

# Not root, so a break-in can do less
USER nobody
EXPOSE 8000
# The load balancer keeps quiet connections for 60 seconds. We wait longer, so it
# always hangs up first and never sends a request on a line that we just closed
CMD ["uvicorn", "phisheye.web:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-keep-alive", "75"]
