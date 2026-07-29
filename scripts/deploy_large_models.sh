#!/bin/bash
#####################################################################
# Deploy Large LLM Models — Personal AI Platform
# Pulls: Qwen 72B, DeepSeek R1 70B, Llama 3.3 70B, DeepSeek Coder 33B
# + Hugging Face integration setup
#####################################################################
set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🧠 Personal AI Platform — Large Model Deployment${NC}"
echo ""

# ─── Configuration ───
OLLAMA_HOST="${OLLAMA_HOST:-http://localhost:11434}"
HF_TOKEN="${HF_TOKEN:-$HUGGING_FACE_HUB_TOKEN}"

# Check Ollama
check_ollama() {
    echo -e "${YELLOW}Checking Ollama at ${OLLAMA_HOST}...${NC}"
    if curl -s "${OLLAMA_HOST}/api/tags" > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Ollama is running${NC}"
        return 0
    else
        echo -e "${RED}❌ Ollama is not running${NC}"
        echo -e "${YELLOW}Start with: docker run -d --gpus all -v ollama_data:/root/.ollama -p 11434:11434 --name ollama ollama/ollama${NC}"
        return 1
    fi
}

# Pull model with progress
pull_model() {
    local model_id=$1
    local model_name=$2
    local size_gb=$3
    
    echo ""
    echo -e "${BLUE}📦 Pulling ${model_name} (${size_gb}GB)...${NC}"
    
    # Try ollama CLI first, fallback to API
    if command -v ollama &> /dev/null; then
        ollama pull "${model_id}" 2>&1 | while read -r line; do
            echo -e "  ${line}"
        done
    else
        # Use API
        curl -X POST "${OLLAMA_HOST}/api/pull" \
            -H "Content-Type: application/json" \
            -d "{\"name\": \"${model_id}\"}" \
            --no-buffer 2>&1 | while read -r line; do
            status=$(echo "$line" | jq -r '.status // empty' 2>/dev/null)
            if [ -n "$status" ]; then
                echo -e "  ${status}"
            fi
        done
    fi
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ ${model_name} pulled successfully${NC}"
    else
        echo -e "${RED}❌ Failed to pull ${model_name}${NC}"
    fi
}

# ─── Large Models (70B+) ───
deploy_large_models() {
    echo ""
    echo -e "${BLUE}═══ Deploying Large Models (70B+) ═══${NC}"
    
    # Qwen 2.5 72B — Flagship (requires ~40GB disk with q4_k_m)
    pull_model "qwen2.5:72b" "Qwen 2.5 72B" "40"
    
    # DeepSeek R1 70B — Reasoning specialist
    pull_model "deepseek-r1:70b" "DeepSeek R1 70B" "40"
    
    # Llama 3.3 70B — General purpose
    pull_model "llama3.3:70b" "Llama 3.3 70B" "40"
}

# ─── Medium Models (30B) ───
deploy_medium_models() {
    echo ""
    echo -e "${BLUE}═══ Deploying Medium Models (30B+) ═══${NC}"
    
    # Qwen 2.5 32B
    pull_model "qwen2.5:32b" "Qwen 2.5 32B" "20"
    
    # DeepSeek Coder 33B
    pull_model "deepseek-coder:33b" "DeepSeek Coder 33B" "20"
}

# ─── Small Models (8-14B) ───
deploy_small_models() {
    echo ""
    echo -e "${BLUE}═══ Deploying Small Models (8-14B) ═══${NC}"
    
    # Qwen 2.5 14B
    pull_model "qwen2.5:14b" "Qwen 2.5 14B" "8"
    
    # DeepSeek Coder 8B
    pull_model "deepseek-coder:8b" "DeepSeek Coder 8B" "5"
    
    # Llama 3.2 8B
    pull_model "llama3.2" "Llama 3.2 8B" "5"
}

# ─── GPT-OSS Models (Apache 2.0) ───
# gpt-oss-20b: ~20B parameters - can run locally on 24GB RAM with quantization
# gpt-oss-120b: ~120B parameters - requires high-end GPU, skip for 24GB setup
deploy_gpt_oss_models() {
    echo ""
    echo -e "${BLUE}═══ Deploying GPT-OSS Models (Local - Apache 2.0) ═══${NC}"
    
    # Check if Ollama is available
    if curl -s "${OLLAMA_HOST}/api/tags" > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Ollama detected - checking for GPT-OSS support...${NC}"
        
        # Try to pull if GPT-OSS is available in Ollama library (future)
        # Currently GPT-OSS is available on Hugging Face
        echo -e "${YELLOW}Note: GPT-OSS is now available!${NC}"
        echo -e "${YELLOW}  - gpt-oss-20b: https://huggingface.co/openai/gpt-oss-20b${NC}"
        echo -e "${YELLOW}  - gpt-oss-120b: https://huggingface.co/openai/gpt-oss-120b${NC}"
        
        # Check GPU memory (optional)
        if command -v nvidia-smi &> /dev/null; then
            GPU_MEM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -1)
            if [ -n "$GPU_MEM" ] && [ "$GPU_MEM" -gt 20000 ]; then
                echo -e "${GREEN}GPU: ${GPU_MEM}MB - GPT-OSS-20B should run smoothly!${NC}"
            elif [ -n "$GPU_MEM" ]; then
                echo -e "${YELLOW}GPU: ${GPU_MEM}MB - GPT-OSS-20B will use CPU offloading${NC}"
            fi
        else
            echo -e "${YELLOW}No GPU - GPT-OSS-20B will run on CPU (slower but works)${NC}"
        fi
        
        echo ""
        echo -e "${BLUE}To download GPT-OSS-20B locally:${NC}"
        echo -e "  1. Install transformers: pip install transformers accelerate optimum"
        echo -e "  2. Download: huggingface-cli download openai/gpt-oss-20b"
        echo -e "  3. Or use with llama.cpp for better quantization"
    else
        echo -e "${RED}❌ Ollama not running. Start with: make up${NC}"
    fi
}

# ─── Hugging Face Setup ───
setup_huggingface() {
    echo ""
    echo -e "${BLUE}═══ Hugging Face Integration Setup ═══${NC}"
    
    if [ -z "$HF_TOKEN" ]; then
        echo -e "${YELLOW}⚠️  HF_TOKEN not set. Get one from: https://huggingface.co/settings/tokens${NC}"
        echo -e "${YELLOW}   Then add to .env: HF_TOKEN=hf_xxxxx${NC}"
    else
        echo -e "${GREEN}✅ HF_TOKEN is set${NC}"
        
        # Test HF API
        echo -e "${YELLOW}Testing Hugging Face API...${NC}"
        response=$(curl -s -w "%{http_code}" \
            -H "Authorization: Bearer ${HF_TOKEN}" \
            "https://huggingface.co/api/whoami-v2")
        
        http_code="${response: -3}"
        if [ "$http_code" = "200" ]; then
            echo -e "${GREEN}✅ Hugging Face API is working${NC}"
        else
            echo -e "${RED}❌ Hugging Face API test failed (HTTP ${http_code})${NC}"
        fi
    fi
    
    # Install transformers if not present
    if ! python3 -c "import transformers" 2>/dev/null; then
        echo -e "${YELLOW}Installing transformers...${NC}"
        pip3 install transformers torch --quiet 2>/dev/null || true
    fi
    
    if python3 -c "import transformers" 2>/dev/null; then
        echo -e "${GREEN}✅ transformers is installed${NC}"
    else
        echo -e "${YELLOW}⚠️  transformers not installed (optional for local HF models)${NC}"
    fi
}

# ─── Create Modelfiles for custom quantization ───
create_custom_modelfiles() {
    echo ""
    echo -e "${BLUE}═══ Creating Custom Modelfiles ═══${NC}"
    
    mkdir -p /tmp/ollama-modelfiles
    
    # Qwen 2.5 72B with optimized settings
    cat > /tmp/ollama-modelfiles/qwen2.5-72b-q5 << 'EOF'
FROM qwen2.5:72b
PARAMETER temperature 0.7
PARAMETER num_ctx 131072
PARAMETER num_gpu 35
PARAMETER top_p 0.9
PARAMETER repeat_penalty 1.1
SYSTEM "Bạn là trợ lý AI cá nhân của Mai Nguyễn Bỉnh Tấn. Trả lời bằng tiếng Việt trừ khi được yêu cầu ngôn ngữ khác."
EOF
    
    # DeepSeek R1 70B with reasoning focus
    cat > /tmp/ollama-modelfiles/deepseek-r1-70b-reasoning << 'EOF'
FROM deepseek-r1:70b
PARAMETER temperature 0.6
PARAMETER num_ctx 131072
PARAMETER num_gpu 35
PARAMETER top_p 0.95
SYSTEM "You are a reasoning-focused AI assistant. Think step by step before answering."
EOF
    
    echo -e "${GREEN}✅ Custom Modelfiles created in /tmp/ollama-modelfiles/${NC}"
    echo -e "${YELLOW}   To create custom models:${NC}"
    echo -e "${YELLOW}   ollama create qwen2.5-72b-personal -f /tmp/ollama-modelfiles/qwen2.5-72b-q5${NC}"
}

# ─── List all models ───
list_models() {
    echo ""
    echo -e "${BLUE}═══ Available Models ═══${NC}"
    
    if command -v ollama &> /dev/null; then
        ollama list
    else
        curl -s "${OLLAMA_HOST}/api/tags" | jq -r '.models[] | "\(.name) - \(.size // 0) bytes"' 2>/dev/null || \
        echo -e "${YELLOW}Cannot list models. Check Ollama connection.${NC}"
    fi
}

# ─── Main ───
main() {
    if ! check_ollama; then
        exit 1
    fi
    
    # Parse arguments
    case "${1:-all}" in
        large)
            deploy_large_models
            ;;
        medium)
            deploy_medium_models
            ;;
        small)
            deploy_small_models
            ;;
        gpt-oss|gpt-oss)
            deploy_gpt_oss_models
            ;;
        hf|huggingface)
            setup_huggingface
            ;;
        all)
            deploy_large_models
            deploy_medium_models
            deploy_small_models
            deploy_gpt_oss_models
            setup_huggingface
            create_custom_modelfiles
            ;;
        list)
            list_models
            ;;
        *)
            echo "Usage: $0 {large|medium|small|gpt-oss|hf|all|list}"
            echo ""
            echo "  large     Pull 70B+ models (Qwen 72B, DeepSeek R1 70B, Llama 3.3 70B)"
            echo "  medium    Pull 30B+ models (Qwen 32B, DeepSeek Coder 33B)"
            echo "  small     Pull 8-14B models (Qwen 14B, DeepSeek 8B, Llama 3.2)"
            echo "  gpt-oss   Setup GPT-OSS models (Apache 2.0 - works with 24GB RAM)"
            echo "  hf        Setup Hugging Face integration"
            echo "  all       Pull all models + setup GPT-OSS + HF (default)"
            echo "  list      List all available models"
            exit 1
            ;;
    esac
    
    echo ""
    echo -e "${GREEN}✅ Deployment complete!${NC}"
    echo ""
    echo -e "${BLUE}Next steps:${NC}"
    echo -e "  1. Test LLM Router: ${YELLOW}cd apps/ollama_bridge && python3 llm_router.py${NC}"
    echo -e "  2. Start API Gateway: ${YELLOW}uvicorn apps.ollama_bridge.llm_router:create_app --factory --port 8000${NC}"
    echo -e "  3. Check models: ${YELLOW}curl http://localhost:8000/models${NC}"
}

main "$@"