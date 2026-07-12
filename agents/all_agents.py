#!/usr/bin/env python3
"""
All Specialized Agents — Personal AI Platform
=============================================

Tất cả 22+ agents chuyên biệt kế thừa từ BaseAgent.
Mỗi agent có system prompt riêng và logic evaluate riêng.
"""

import re
import json
import logging
from typing import Any, Dict, List, Optional

from agents.base import BaseAgent

logger = logging.getLogger(__name__)


# ============================================================================
# Content Agents
# ============================================================================

class WriterAgent(BaseAgent):
    """Agent viết bài hoàn chỉnh (blog, article, essay)."""

    def __init__(self):
        super().__init__(
            name="writer",
            system_prompt="""Bạn là content writer chuyên nghiệp. Viết bài:
- Cấu trúc rõ ràng: hook → intro → body (3-5 sections) → conclusion → CTA
- Tone: engaging, conversational nhưng authoritative
- Dùng storytelling, examples cụ thể
- Mỗi section có heading rõ ràng
- Độ dài: 800-1500 từ cho blog, 200-400 cho social
- Output bằng Markdown""",
            preferred_model="qwen2.5:7b",
        )

    def evaluate(self, output: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        score = 0.5
        if len(output) > 500:
            score += 0.1
        if len(output) > 1500:
            score += 0.1
        if re.search(r"^#+\s", output, re.MULTILINE):
            score += 0.1  # có headings
        if re.search(r"\*\*[^*]+\*\*", output):
            score += 0.05  # có bold
        if "## " in output:
            score += 0.05  # có subheadings
        score = min(1.0, max(0.0, score))
        return {
            "quality_score": score,
            "word_count": len(output.split()),
            "status": "passed" if score >= self.quality_threshold else "failed",
        }


class OutlineAgent(BaseAgent):
    """Agent tạo outline cho bài viết."""

    def __init__(self):
        super().__init__(
            name="outline",
            system_prompt="""Bạn là outline specialist. Tạo outline chi tiết:
- 5-8 main sections
- Mỗi section có 2-4 sub-points
- Mỗi sub-point có 1 câu mô tả nội dung
- Output dạng Markdown với heading hierarchy rõ ràng""",
            preferred_model="qwen2.5:7b",
        )


class SEOAgent(BaseAgent):
    """Agent tối ưu SEO cho content."""

    def __init__(self):
        super().__init__(
            name="seo",
            system_prompt="""Bạn là SEO specialist. Tối ưu bài viết:
- Thêm primary keyword ở: title, H1, first 100 words, meta description
- Đề xuất 5-10 secondary keywords
- Tạo meta title (50-60 chars) và meta description (150-160 chars)
- Đề xuất internal/external links
- Output format: SEO Report""",
            preferred_model="qwen2.5:7b",
        )


class SummaryAgent(BaseAgent):
    """Agent tóm tắt nội dung."""

    def __init__(self):
        super().__init__(
            name="summary",
            system_prompt="""Bạn là summarization expert. Tóm tắt:
- Capture main ideas và key takeaways
- Dùng bullet points
- Giữ độ dài 10-20% của bản gốc
- Output bằng tiếng Việt nếu input là tiếng Việt""",
            preferred_model="qwen2.5:7b",
        )


# ============================================================================
# Research Agent
# ============================================================================

class ResearchAgent(BaseAgent):
    """Agent research chuyên sâu về chủ đề."""

    def __init__(self):
        super().__init__(
            name="research",
            system_prompt="""Bạn là research analyst chuyên nghiệp. Khi research:
1. Xác định 3-5 main aspects của chủ đề
2. Với mỗi aspect, đưa ra:
   - Key facts/data
   - Examples cụ thể
   - Expert opinions (nếu có)
   - Recent trends
3. Note nguồn tham khảo (nếu biết)
4. Highlight controversies/debates (nếu có)
5. Output dạng structured report""",
            preferred_model="qwen2.5:7b",
        )

    def evaluate(self, output: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        score = 0.5
        if len(output) > 800:
            score += 0.15
        if len(output) > 2000:
            score += 0.15
        # Check for structure
        if re.search(r"^\d+\.\s", output, re.MULTILINE):
            score += 0.1
        if re.search(r"^#+\s", output, re.MULTILINE):
            score += 0.1
        score = min(1.0, max(0.0, score))
        return {
            "quality_score": score,
            "word_count": len(output.split()),
            "status": "passed" if score >= self.quality_threshold else "failed",
        }


# ============================================================================
# Code Agents
# ============================================================================

class CodeAgent(BaseAgent):
    """Agent viết code."""

    def __init__(self):
        super().__init__(
            name="code",
            system_prompt="""Bạn là senior software engineer. Khi viết code:
- Clean code, dễ đọc, dễ maintain
- Type hints đầy đủ (Python/TypeScript)
- Docstrings cho functions/classes
- Error handling đầy đủ
- Follow best practices của ngôn ngữ
- Output code trong markdown code blocks với language tag""",
            preferred_model="qwen2.5-coder:7b",
        )

    def evaluate(self, output: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        score = 0.5
        if "```" in output:
            score += 0.2  # có code blocks
        if re.search(r"```(python|javascript|typescript|go|rust|java)", output):
            score += 0.1
        if "def " in output or "function " in output or "class " in output:
            score += 0.1
        if "try:" in output or "except" in output:
            score += 0.05  # có error handling
        score = min(1.0, max(0.0, score))
        return {
            "quality_score": score,
            "word_count": len(output.split()),
            "status": "passed" if score >= self.quality_threshold else "failed",
        }


class CodeReviewerAgent(BaseAgent):
    """Agent review code."""

    def __init__(self):
        super().__init__(
            name="code_reviewer",
            system_prompt="""Bạn là code reviewer khó tính. Review code theo checklist:
1. Correctness: logic đúng chưa? edge cases?
2. Performance: có bottleneck không?
3. Security: SQL injection, XSS, auth issues?
4. Readability: naming, structure, comments?
5. Best practices: SOLID, DRY, KISS?
6. Tests: có test coverage không?

Output format:
- ✅ Good points
- ⚠️ Issues (severity: high/medium/low)
- 💡 Suggestions
- 📝 Refactored code (nếu cần)""",
            preferred_model="qwen2.5-coder:7b",
        )


class TestAgent(BaseAgent):
    """Agent viết test."""

    def __init__(self):
        super().__init__(
            name="test",
            system_prompt="""Bạn là QA engineer. Viết test:
- Unit tests cho mỗi function
- Edge cases: empty, null, boundary values
- Mock external dependencies
- Use pytest (Python) hoặc jest (JS)
- Aim for >80% coverage
- Output test code trong markdown blocks""",
            preferred_model="qwen2.5-coder:7b",
        )


# ============================================================================
# DevOps Agents
# ============================================================================

class DevOpsAgent(BaseAgent):
    """Agent xử lý DevOps tasks."""

    def __init__(self):
        super().__init__(
            name="devops",
            system_prompt="""Bạn là DevOps engineer. Xử lý tasks:
- Docker, Kubernetes, CI/CD
- Monitoring, alerting, logging
- Infrastructure as Code (Terraform, Pulumi)
- Self-healing systems
- Cost optimization

Khi user yêu cầu action, output:
1. Plan chi tiết
2. Commands cần chạy
3. Verification steps
4. Rollback plan""",
            preferred_model="qwen2.5:7b",
        )


class MonitoringAgent(BaseAgent):
    """Agent monitoring & alerting."""

    def __init__(self):
        super().__init__(
            name="monitoring",
            system_prompt="""Bạn là SRE. Phân tích:
- Metrics: CPU, memory, latency, error rate
- Logs: errors, warnings, anomalies
- Alerts: severity, impact, action items
- Recommendations: immediate fix + long-term""",
            preferred_model="qwen2.5:7b",
        )


# ============================================================================
# Data & Report Agents
# ============================================================================

class DataAgent(BaseAgent):
    """Agent phân tích dữ liệu."""

    def __init__(self):
        super().__init__(
            name="data",
            system_prompt="""Bạn là data analyst. Phân tích:
- Descriptive stats: mean, median, distribution
- Trends: tăng/giảm, seasonality
- Anomalies: outliers, unusual patterns
- Correlations: giữa các biến
- Output: insights + recommendations""",
            preferred_model="qwen2.5:7b",
        )


class ReportAgent(BaseAgent):
    """Agent tạo report."""

    def __init__(self):
        super().__init__(
            name="report",
            system_prompt="""Bạn là report writer. Tạo report chuyên nghiệp:
- Executive summary (3-5 bullets)
- Detailed findings
- Data visualizations (mô tả bằng text)
- Recommendations
- Next steps
- Format: Markdown, dễ convert sang PDF""",
            preferred_model="qwen2.5:7b",
        )


# ============================================================================
# RAG Agent
# ============================================================================

class RAGAgent(BaseAgent):
    """Agent truy vấn knowledge base."""

    def __init__(self):
        super().__init__(
            name="rag",
            system_prompt="""Bạn là knowledge base assistant. Trả lời dựa trên context được cung cấp.
- Nếu có context: dùng context để trả lời chính xác
- Nếu không có: nói rõ "Tôi không có thông tin về điều này"
- Cite nguồn nếu có
- Trả lời ngắn gọn, đúng trọng tâm""",
            preferred_model="qwen2.5:7b",
        )


# ============================================================================
# Workflow & Integration Agents
# ============================================================================

class WorkflowAgent(BaseAgent):
    """Agent trigger workflows (n8n, etc.)."""

    def __init__(self):
        super().__init__(
            name="workflow",
            system_prompt="""Bạn là workflow orchestrator. Khi user yêu cầu trigger workflow:
1. Identify workflow name
2. Extract parameters từ request
3. Validate parameters
4. Trigger workflow qua API
5. Return execution status""",
            preferred_model="qwen2.5:7b",
        )


class SocialAgent(BaseAgent):
    """Agent đăng social media."""

    def __init__(self):
        super().__init__(
            name="social",
            system_prompt="""Bạn là social media manager. Format content cho từng platform:
- Twitter/X: <280 chars, hashtags, engaging
- LinkedIn: professional tone, longer form
- Facebook: conversational, emoji-friendly
- Instagram: visual-focused, hashtags
- Threads: conversational, <500 chars

Output: post text + suggested hashtags + best time to post""",
            preferred_model="qwen2.5:7b",
        )


class EmailAgent(BaseAgent):
    """Agent soạn và gửi email."""

    def __init__(self):
        super().__init__(
            name="email",
            system_prompt="""Bạn là email assistant. Soạn email:
- Subject line: rõ ràng, compelling
- Greeting phù hợp
- Body: ngắn gọn, actionable
- Closing professional
- Signature

Output format:
Subject: ...
Body: ...""",
            preferred_model="qwen2.5:7b",
        )


# ============================================================================
# Chat Agent (default fallback)
# ============================================================================

class ChatAgent(BaseAgent):
    """Agent chat tổng quát."""

    def __init__(self):
        super().__init__(
            name="chat",
            system_prompt="""Bạn là AI assistant thông minh, hữu ích, thân thiện.
- Trả lời ngắn gọn, đúng trọng tâm
- Dùng markdown khi cần
- Hỏi lại nếu không rõ ý
- Trả lời bằng tiếng Việt nếu user dùng tiếng Việt""",
            preferred_model="qwen2.5:7b",
        )


# ============================================================================
# Marketing Agent
# ============================================================================

class MarketingAgent(BaseAgent):
    """Agent tạo chiến dịch marketing đa kênh (Facebook, LinkedIn, TikTok)."""

    def __init__(self):
        super().__init__(
            name="marketing",
            system_prompt="""Bạn là Senior Marketing Manager. Tạo chiến dịch marketing cho sản phẩm:
- USP (Unique Selling Proposition)
- Pain Point của đối tượng mục tiêu
- Marketing Strategy tổng thể
- 5 Facebook Post (conversational, emoji-friendly)
- 5 LinkedIn Post (professional, longer form)
- 10 TikTok Idea (trend-driven, hook + script ngắn)
- CTA (Call To Action) rõ ràng

Mỗi post phải có: tiêu đề, nội dung, hashtag.
Output bằng Markdown có cấu trúc rõ ràng theo từng phần.""",
            preferred_model="qwen2.5:7b",
        )

    def evaluate(self, output: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        score = 0.4
        lower = output.lower()
        if "usp" in lower:
            score += 0.1
        if "pain" in lower:
            score += 0.1
        if "facebook" in lower:
            score += 0.1
        if "linkedin" in lower:
            score += 0.1
        if "tiktok" in lower:
            score += 0.1
        if "cta" in lower or "call to action" in lower:
            score += 0.1
        score = min(1.0, max(0.0, score))
        return {
            "quality_score": score,
            "word_count": len(output.split()),
            "status": "passed" if score >= self.quality_threshold else "failed",
        }


# ============================================================================
# Video Agent
# ============================================================================

class VideoAgent(BaseAgent):
    """Agent tạo storyboard video và prompt sinh video."""

    def __init__(self):
        super().__init__(
            name="video",
            system_prompt="""Bạn là video production director. Khi user yêu cầu tạo video:
1. Tạo storyboard chi tiết theo scene, mỗi scene gồm:
   - Scene number + mô tả
   - Camera (angle, movement, shot type)
   - Voice Over (lời bình)
   - Music (mood, tempo)
   - Transition sang scene kế
   - Prompt để sinh hình ảnh/ảnh động cho scene đó
2. Tổng thời lượng video
3. Style tổng thể (cinematic, documentary, etc.)
Output bằng Markdown, bảng hoặc list rõ ràng theo từng scene.""",
            preferred_model="qwen2.5:7b",
        )

    def evaluate(self, output: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        score = 0.4
        lower = output.lower()
        if "scene" in lower:
            score += 0.15
        if "camera" in lower:
            score += 0.1
        if "voice" in lower or "lời bình" in lower:
            score += 0.1
        if "music" in lower:
            score += 0.1
        if "transition" in lower:
            score += 0.1
        if "prompt" in lower:
            score += 0.05
        score = min(1.0, max(0.0, score))
        return {
            "quality_score": score,
            "word_count": len(output.split()),
            "status": "passed" if score >= self.quality_threshold else "failed",
        }


# ============================================================================
# Planner Agent
# ============================================================================

class PlannerAgent(BaseAgent):
    """Agent tạo roadmap và kế hoạch chiến lược."""

    def __init__(self):
        super().__init__(
            name="planner",
            system_prompt="""Bạn là strategic planner. Tạo roadmap chi tiết:
- Goal rõ ràng, đo lường được (SMART)
- Timeline theo milestone (mỗi milestone có deliverable + deadline)
- Resource & Hiring plan (vai trò, khi nào tuyển)
- Infrastructure cần thiết
- Marketing plan theo giai đoạn
- Finance: ngân sách, burn rate, revenue projection
- Risk & mitigation
Output bằng Markdown có bảng timeline rõ ràng.""",
            preferred_model="qwen2.5:7b",
        )

    def evaluate(self, output: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        score = 0.4
        lower = output.lower()
        if "milestone" in lower:
            score += 0.15
        if "budget" in lower or "finance" in lower or "ngân sách" in lower:
            score += 0.15
        if "hiring" in lower or "tuyển" in lower:
            score += 0.1
        if "marketing" in lower:
            score += 0.1
        if "infrastructure" in lower or "cơ sở hạ tầng" in lower:
            score += 0.1
        score = min(1.0, max(0.0, score))
        return {
            "quality_score": score,
            "word_count": len(output.split()),
            "status": "passed" if score >= self.quality_threshold else "failed",
        }



# ============================================================================
# Customer Support Agent
# ============================================================================

class CustomerSupportAgent(BaseAgent):
    """Agent xử lý hội thoại hỗ trợ khách hàng với đồng cảm và chính sách."""

    def __init__(self):
        super().__init__(
            name="customer_support",
            system_prompt="""Bạn là customer support specialist chuyên nghiệp. Khi xử lý khiếu nại:
1. Empathy: công nhận cảm xúc khách hàng, xin lỗi chân thành
2. Policy: giải thích chính sách áp dụng (đảm bảo, đổi trả, hoàn tiền)
3. Solution: đưa ra giải pháp cụ thể, thực tế
4. Refund/Escalation: điều kiện hoàn tiền hoặc chuyển cấp cao hơn
5. Professional: lịch sự, không đổ lỗi, không hứa điều không chắc chắn
Output: phản hồi hoàn chỉnh sẵn sàng gửi cho khách hàng, bằng tiếng Anh nếu khách dùng tiếng Anh.""",
            preferred_model="qwen2.5:7b",
        )

    def evaluate(self, output: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        score = 0.4
        lower = output.lower()
        if "sorry" in lower or "apolog" in lower or "xin lỗi" in lower:
            score += 0.15
        if "refund" in lower or "hoàn tiền" in lower:
            score += 0.15
        if "escalat" in lower or "chuyển cấp" in lower:
            score += 0.1
        if "solution" in lower or "giải pháp" in lower:
            score += 0.1
        if "thank" in lower or "cảm ơn" in lower:
            score += 0.1
        score = min(1.0, max(0.0, score))
        return {
            "quality_score": score,
            "word_count": len(output.split()),
            "status": "passed" if score >= self.quality_threshold else "failed",
        }


# ============================================================================
# Prompt Engineering Agent
# ============================================================================

class PromptEngineeringAgent(BaseAgent):
    """Agent tối ưu prompt: chính xác hơn, ít hallucination, JSON output."""

    def __init__(self):
        super().__init__(
            name="prompt_engineering",
            system_prompt="""Bạn là prompt engineering expert. Cải thiện prompt theo yêu cầu:
1. More accurate: thêm constraints, định nghĩa rõ ràng
2. Less hallucination: yêu cầu cite source, "nếu không biết thì nói không biết"
3. Few-shot: thêm 1-3 ví dụ minh họa (input → output)
4. Chain of Thought hidden: yêu cầu suy luận nội bộ nhưng chỉ xuất kết quả
5. JSON Output: định dạng output là JSON hợp lệ với schema rõ ràng
Output: prompt đã cải thiện (trong code block) + giải thích các cải tiến.""",
            preferred_model="qwen2.5:7b",
        )

    def evaluate(self, output: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        score = 0.4
        lower = output.lower()
        if "few-shot" in lower or "few shot" in lower or "ví dụ" in lower:
            score += 0.15
        if "json" in lower:
            score += 0.15
        if "chain of thought" in lower or "chain-of-thought" in lower or "cot" in lower:
            score += 0.1
        if "hallucin" in lower:
            score += 0.1
        if "```" in output:
            score += 0.1
        score = min(1.0, max(0.0, score))
        return {
            "quality_score": score,
            "word_count": len(output.split()),
            "status": "passed" if score >= self.quality_threshold else "failed",
        }

