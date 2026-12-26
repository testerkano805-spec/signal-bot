# EarnPilot production runtime is Cloudflare Workers (wrangler.toml).
# This Dockerfile is only for running the unit tests locally.
FROM node:22-alpine
WORKDIR /app
COPY package.json ./
COPY src ./src
COPY tests ./tests
CMD ["npm", "test"]
