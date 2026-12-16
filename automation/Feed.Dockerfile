FROM node:22-bookworm-slim
WORKDIR /app/pilot
COPY pilot/package*.json ./
RUN npm ci --omit=dev --ignore-scripts
COPY pilot/src/papers.mjs pilot/src/http.mjs ./src/
WORKDIR /app/automation
COPY automation/package*.json ./
RUN npm ci --omit=dev --ignore-scripts
COPY automation/*.mjs ./
USER node
CMD ["node", "feed.mjs"]
