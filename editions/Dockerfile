FROM node:22-bookworm-slim AS build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
ENV VITE_EDITION=cloud
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
COPY cloud/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY cloud/app.py .
COPY --from=build /build/dist /app/frontend/dist
ENV PRIVATEMIND_FRONTEND_DIST=/app/frontend/dist
ENV PRIVATEMIND_CLOUD_DB=/data/cloud.sqlite3
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000","--workers","1","--no-access-log"]
