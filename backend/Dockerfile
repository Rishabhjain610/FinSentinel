# Base image: Python 3.12 ka lightweight (slim) Linux version use kar rahe hain taaki image size chhota rahe
FROM python:3.12-slim

# Container ke andar working directory /app set karta hai (aage ke saare commands isi folder mein chalenge)
WORKDIR /app

# Sirf requirements.txt pehle copy karte hain taaki Docker layer cache use ho aur har code change par packages dubara install na hon
COPY backend/requirements.txt .

# CPU-only PyTorch (~180MB) pehle install karte hain taaki sentence-transformers 3GB+ GPU CUDA libraries download na kare
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# requirements.txt se saare Python packages install karta hai; --no-cache-dir se extra .whl cache save nahi hota (image chhoti rehti hai)
RUN pip install --no-cache-dir -r requirements.txt

# FastAPI application ka poora source code container ke /app/app folder mein copy karta hai
COPY backend/app ./app

# Trained XGBoost model file ko container mein copy karta hai taaki scorer.py runtime par load kar sake
COPY ml_training/artifacts /ml_training/artifacts

# Batata hai ki container port 8000 par traffic listen karega (documentation + Docker networking ke liye)
EXPOSE 8000

# Container start hote hi FastAPI server chalata hai; 0.0.0.0 zaroori hai taaki container ke bahar (browser/frontend) se access ho sake
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]

