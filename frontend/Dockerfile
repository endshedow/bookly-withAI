FROM node:24-alpine AS build
WORKDIR /site/frontend
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
FROM nginx:alpine
COPY --from=build /site/static/app /usr/share/nginx/html/static/app
COPY --from=build /site/static/app/index.html /usr/share/nginx/html/index.html

