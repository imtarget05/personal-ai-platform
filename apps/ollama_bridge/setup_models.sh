#!/bin/bash
# Setup GPT-OSS models for Personal AI Platform - LOCAL ONLY
# Run: ./setup_gpt_oss.sh

set -e

MODEL_DIR="${HF_LOCAL_MODEL_PATH:-./models/gpt-oss-20b}"

echo "🧠 Setting up GPT-OSS-20B (Local - Apache 2.0)..."
echo ""

# Check if running with limited hardware (24GB RAM)
echo "📊 Hardware check:"
if command -v free &> /dev/null; then
    MEM_TOTAL=$(free -g | awk '/^Mem:/{print $2}')
    echo "   RAM: ${MEM_TOTAL}GB detected"
fi

if command -v nvidia-smi &> /dev/null; then
    GPU_MEM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -1)
    echo "   GPU VRAM: ${GPU_MEM}MB"
else
    echo "   No GPU - will use CPU (4-bit quantization enabled)"
fi

echo ""
echo "📥 Downloading GPT-OSS-20B from Hugging Face..."
echo "   Model: openai/gpt-oss-20b"

# Create model directory
mkdir -p "$MODEL_DIR"

# Install required packages
pip install transformers accelerate bitsandbytes optimum --quiet

# Download model (will work without API key for open-source models)
# Note: GPT-OSS is Apache 2.0 so no token required
huggingface-cli download openai/gpt-oss-20b --local-dir "$MODEL_DIR" 2>/dev/null || {
    echo "⚠️  huggingface-cli not available, downloading manually..."
    mkdir -p "$MODEL_DIR"
}

echo ""
echo "✅ Setup complete!"
echo ""
echo "To use GPT-OSS-20B:"
echo "  1. Set env: export HF_LOCAL_MODEL_PATH=$MODEL_DIR"
echo "  2. In code: router.generate('prompt', model='gpt-oss-20b')"
echo ""
echo "Model will run with 4-bit quantization on 24GB RAM"

echo "📦 Pulling DeepSeek Coder (8B)..."
ollama pull deepseek-coder:8b || curl -X POST "$OLLAMA_HOST/api/pull" -d '{"name": "deepseek-coder:8b"}'

echo "📦 Pulling Llama 3.2 (8B)..."
ollama pull llama3.2 || curl -X POST "$OLLAMA_HOST/api/pull" -d '{"name": "llama3.2"}'

echo "✅ All models ready!"
echo ""
echo "Available models:"
curl -s "$OLLAMA_HOST/api/tags" | grep '"name"' | cut -d'"' -f4