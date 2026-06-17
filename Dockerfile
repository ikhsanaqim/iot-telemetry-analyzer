FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src/ ./src/
COPY app.py .

# Create directory for SQLite
RUN mkdir -p data/

# Expose ports for API and Streamlit
EXPOSE 8000 8501
