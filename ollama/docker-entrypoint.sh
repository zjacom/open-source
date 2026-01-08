#!/bin/sh
set -e

# Ollama 서버를 백그라운드로 시작
ollama serve &

# Ollama 서버가 준비될 때까지 대기
echo "Waiting for Ollama server to be ready..."
until curl -f http://localhost:11434/api/tags > /dev/null 2>&1; do
  sleep 1
done

echo "Ollama server is ready. Pulling model gpt-oss:20b..."

# 모델 pull
ollama pull gpt-oss:20b

echo "Model pull completed. Keeping Ollama server running..."

# 포그라운드로 전환하여 컨테이너가 계속 실행되도록 함
wait

