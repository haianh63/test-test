FROM node:20-alpine AS builder

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# VITE_BASE_URL và VITE_WS_BASE_URL sẽ được inject lúc build qua ARG
ARG VITE_BASE_URL
ARG VITE_WS_BASE_URL
ENV VITE_BASE_URL=$VITE_BASE_URL
ENV VITE_WS_BASE_URL=$VITE_WS_BASE_URL

RUN npm run build

# Stage 2: serve static bằng nginx
FROM nginx:alpine

COPY --from=builder /app/dist /usr/share/nginx/html

# Config nginx để React Router hoạt động + proxy /api về backend
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
