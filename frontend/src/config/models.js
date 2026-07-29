/* ═══════════════════════════════════════════════════════════════
   AI Provider & Model Configuration
   ═══════════════════════════════════════════════════════════════ */

export const PROVIDER_MODELS = {
  'cloudflare-ai': [
    { value: '@cf/meta/llama-3.2-1b-instruct', label: 'Llama 3.2 1B (Fast)', size: '1B' },
    { value: '@cf/meta/llama-3.1-8b-instruct', label: 'Llama 3.1 8B (Balance)', size: '8B' },
    { value: '@cf/qwen/qwen2.5-7b-instruct', label: 'Qwen 2.5 7B (Balance)', size: '7B' },
    { value: '@cf/qwen/qwen2.5-14b-instruct', label: 'Qwen 2.5 14B (Quality)', size: '14B' },
    { value: '@cf/google/gemma-2-9b-it', label: 'Gemma 2 9B (Quality)', size: '9B' },
    { value: '@cf/google/gemma-2-2b-it', label: 'Gemma 2 2B (Fast)', size: '2B' },
    { value: '@cf/microsoft/phi-3.5-mini-instruct', label: 'Phi 3.5 Mini (Fast)', size: '3.8B' },
    { value: '@cf/deepseek-ai/deepseek-r1-1.5b-wasm', label: 'DeepSeek R1 1.5B (Reasoning)', size: '1.5B' },
    { value: '@cf/meta/llama-3.2-3b-instruct', label: 'Llama 3.2 3B', size: '3B' },
    { value: '@cf/defog/sqlcoder-7b-2', label: 'SQLCoder 7B (SQL)', size: '7B' },
  ],
  ollama: [
    { value: 'qwen3:8b', label: 'Qwen3 8B (Fast)', size: '8B' },
    { value: 'qwen2.5:14b', label: 'Qwen 2.5 14B', size: '14B' },
    { value: 'llama3.2:1b', label: 'Llama 3.2 1B', size: '1B' },
    { value: 'deepseek-coder-v2', label: 'DeepSeek Coder V2', size: '16B' },
  ],
  openai: [
    { value: 'gpt-4o', label: 'GPT-4o', size: '1T+' },
    { value: 'gpt-4o-mini', label: 'GPT-4o Mini', size: 'Fast' },
    { value: 'o3-mini', label: 'o3 Mini', size: 'Reasoning' },
    { value: 'o1', label: 'o1', size: 'Reasoning' },
  ],
  anthropic: [
    { value: 'claude-3-5-sonnet', label: 'Claude 3.5 Sonnet', size: 'Top' },
    { value: 'claude-3-opus', label: 'Claude 3 Opus', size: 'Top' },
    { value: 'claude-3-haiku', label: 'Claude 3 Haiku', size: 'Fast' },
  ],
  openrouter: [
    { value: 'anthropic/claude-3.5-sonnet', label: 'Claude 3.5 Sonnet', size: 'Top' },
    { value: 'deepseek/deepseek-chat', label: 'DeepSeek V3', size: 'Top' },
    { value: 'openai/gpt-4o', label: 'OpenAI GPT-4o (via OpenRouter)', size: '1T+' },
    { value: 'google/gemini-pro', label: 'Gemini Pro', size: 'Top' },
  ],
  groq: [
    { value: 'llama-3.3-70b-versatile', label: 'Llama 3.3 70B', size: '70B' },
    { value: 'mixtral-8x7b-32768', label: 'Mixtral 8x7B', size: '47B' },
  ],
  huggingface: [
    { value: 'meta-llama/Llama-2-70b-chat-hf', label: 'Llama 2 70B', size: '70B' },
    { value: 'mistralai/Mixtral-8x7B-Instruct-v0.1', label: 'Mixtral 8x7B', size: '47B' },
  ],
};

export const PROVIDER_LABELS = {
  'cloudflare-ai': 'Cloudflare AI',
  ollama: 'Ollama',
  openai: 'OpenAI',
  anthropic: 'Anthropic',
  openrouter: 'OpenRouter',
  groq: 'Groq',
  huggingface: 'HuggingFace',
};

export const PROVIDER_DEFAULT_MODELS = {
  'cloudflare-ai': '@cf/meta/llama-3.2-1b-instruct',
  ollama: 'qwen3:8b',
  openai: 'gpt-4o',
  anthropic: 'claude-3-5-sonnet',
  openrouter: 'anthropic/claude-3.5-sonnet',
  groq: 'llama-3.3-70b-versatile',
  huggingface: 'meta-llama/Llama-2-70b-chat-hf',
};

export const PROVIDER_INFO = {
  'cloudflare-ai': {
    label: 'Cloudflare AI',
    colorClass: 'ollama',
    icon: '☁️',
    description: 'Chạy trên Cloudflare Workers — không cần local, latency thấp',
    latency: '~500ms',
    quality: 'Tot',
  },
  ollama: {
    label: 'Ollama',
    colorClass: 'ollama',
    icon: '🏠',
    description: 'Chạy local trên máy bạn — không cần API key, chi phí = 0',
    latency: '~11s',
    quality: 'Tot',
  },
  openai: {
    label: 'OpenAI',
    colorClass: 'openai',
    icon: '🔵',
    description: 'Cần API key OpenAI',
    latency: '~800ms',
    quality: 'Top',
  },
  anthropic: {
    label: 'Anthropic',
    colorClass: 'openrouter',
    icon: '🟣',
    description: 'Claudefamily — cần API key Anthropic',
    latency: '~900ms',
    quality: 'Top',
  },
  openrouter: {
    label: 'OpenRouter',
    colorClass: 'openrouter',
    icon: '🟣',
    description: '1 key truy cập nhiều model (Claude, DeepSeek...)',
    latency: '~900ms',
    quality: 'Top',
  },
  groq: {
    label: 'Groq',
    colorClass: 'ollama',
    icon: '⚡',
    description: 'Ultra fast inference — cần API key Groq',
    latency: '~300ms',
    quality: 'Tot',
  },
  huggingface: {
    label: 'HuggingFace',
    colorClass: 'openai',
    icon: '🤗',
    description: 'Serverless inference — cần API token',
    latency: '~1s',
    quality: 'Tot',
  },
};
export const PROVIDER_LIST = Object.keys(PROVIDER_INFO);

export const FEATURE_CONFIG = {
  chat: { label: 'Chat', icon: '💬', color: '#2563eb', description: 'Trò chuyện với AI — streaming realtime' },
  'gen-code': { label: 'Gen Code', icon: '🛠️', color: '#7c3aed', description: 'Sinh code như Cline/Claude' },
  execute: { label: 'Execute Code', icon: '⚡', color: '#7c3aed', description: 'Tạo và thực thi code' },
  video: { label: 'Create Video', icon: '🎬', color: '#db2777', description: 'Tạo video từ chủ đề' },
  search: { label: 'Search', icon: '🔍', color: '#059669', description: 'Tìm kiếm kiến thức' },
  summarize: { label: 'Summarize', icon: '📝', color: '#d97706', description: 'Tóm tắt nội dung' },
  'api-settings': { label: 'API Keys', icon: '🔑', color: '#64748b', description: 'Quản lý API key OpenAI / OpenRouter' },
  providers: { label: 'Providers', icon: '🔌', color: '#64748b', description: 'Quản lý providers' },
  status: { label: 'Status', icon: '📊', color: '#475569', description: 'Trạng thái hệ thống' },
  analytics: { label: 'Analytics', icon: '📈', color: '#0891b2', description: 'Theo dõi metrics' },
  autonomous: { label: 'Autonomous', icon: '🤖', color: '#dc2626', description: 'Tự động sinh goal, chạy agents' },
  agents: { label: 'Agent Dashboard', icon: '🧠', color: '#b45309', description: 'Danh sách agents, stats' },
  workflows: { label: 'Workflows', icon: '🔁', color: '#4f46e5', description: 'Chạy YAML workflow' },
  knowledge: { label: 'Knowledge', icon: '📚', color: '#0d9488', description: 'Upload tài liệu vào knowledge base' },
  sessions: { label: 'Sessions', icon: '🗂️', color: '#475569', description: 'Xem/xoá session' },
  approvals: { label: 'Approvals', icon: '✅', color: '#15803d', description: 'Phê duyệt nội dung' },
  clarify: { label: 'Clarify', icon: '💡', color: '#9333ea', description: 'Câu hỏi làm rõ' },
  research: { label: 'Deep Research', icon: '🌐', color: '#0891b2', description: 'Nghiên cứu sâu web' },
  'streaming-chat': { label: 'Streaming Chat', icon: '📡', color: '#2563eb', description: 'Chat real-time qua SSE' },
};

