# Stage 1 (Build stage): Node 20 ka lightweight Alpine Linux image use kar rahe hain React app build karne ke liye; is stage ka naam "build" rakha
FROM node:20-alpine AS build

# Container ke andar working directory /app set karta hai
WORKDIR /app

# Sirf package.json aur package-lock.json pehle copy karte hain taaki Docker layer cache use ho sake
COPY package*.json ./

# package-lock.json ke exact versions ke hisab se clean dependencies install karta hai (CI/Docker ke liye npm install se faster aur reliable)
RUN npm ci

# Frontend ka poora source code (src/, index.html, vite.config.js, etc.) container ke /app mein copy karta hai
COPY . .

# Vite build ke time API base URL /api/v1 set karte hain taaki browser Nginx Reverse Proxy ke through backend ko call kare
ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=$VITE_API_URL

# Vite se production build banata hai -> /app/dist folder mein optimized HTML/CSS/JS files generate hoti hain
RUN npm run build

# Stage 2 (Serve stage): npm run build sirf static HTML/CSS/JS files banata hai (khud server nahi hota), isliye Nginx static files ko fast serve karne ke liye use hota hai
# Laptop par Nginx installed hone ki zaroorat nahi hai — Docker khud Docker Hub se nginx:alpine image download karke container mein chalayega
FROM nginx:alpine

# Stage 1 ("build") se sirf /app/dist folder ko Nginx ke default web-serving folder (/usr/share/nginx/html) mein copy karta hai
COPY --from=build /app/dist /usr/share/nginx/html

# Custom Nginx reverse proxy config (/api/ -> backend:8000 aur React Router SPA fallback) copy karta hai
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Batata hai ki Nginx container port 80 par web traffic serve karega
EXPOSE 80
