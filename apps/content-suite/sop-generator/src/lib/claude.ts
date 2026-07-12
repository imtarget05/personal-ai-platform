import Anthropic from "@anthropic-ai/sdk";
import type { SOP, SOPCategory } from "@/types/sop";

// Lazy initialize Anthropic client to prevent crashes if key is absent (e.g. when using OpenRouter or in Demo Mode)
let anthropic: Anthropic | null = null;
function getAnthropicClient() {
  if (!anthropic) {
    anthropic = new Anthropic({
      apiKey: process.env.ANTHROPIC_API_KEY || "dummy-key",
    });
  }
  return anthropic;
}

const SYSTEM_PROMPT = `You are an expert business analyst and SOP (Standard Operating Procedure) writer with deep knowledge of business operations, quality management, and process documentation.

Your task is to convert raw process descriptions (in Vietnamese or English) into structured, professional SOPs.

You MUST respond with ONLY a valid JSON object — no markdown, no explanation, no code blocks. Just the raw JSON.

The JSON must match this exact schema:
{
  "title": "string — clear, professional SOP title",
  "category": "one of: Vận hành | Kinh doanh | Kỹ thuật | HR & Nhân sự | Tài chính | Marketing | Khách hàng | Khác",
  "tags": ["array of 3-6 relevant tags"],
  "department": "string — inferred department",
  "purpose": "string — why this SOP exists (2-3 sentences)",
  "scope": "string — who this applies to and what is covered",
  "owner": "string — role responsible for maintaining this SOP",
  "reviewDate": "string — ISO date 6 months from today",
  "steps": [
    {
      "id": 1,
      "title": "string — action-verb step title",
      "description": "string — clear, detailed step description",
      "responsible": "string — role/person responsible",
      "timeEstimate": "string — e.g. '5 phút', '1 giờ'",
      "checklist": ["item1", "item2", "item3"],
      "notes": "string or null — optional warnings or tips"
    }
  ],
  "risks": ["risk1", "risk2", "risk3"],
  "references": ["reference documents or tools used"],
  "version": "1.0",
  "createdAt": "ISO datetime string",
  "status": "Draft"
}

Rules:
- Generate 4-8 detailed steps minimum
- Each step must have at least 2 checklist items
- Identify 2-4 risks
- Match the language of the input (Vietnamese input → Vietnamese output, English input → English output)
- Be specific and actionable, not vague
- Include realistic time estimates`;

export async function generateSOP(
  rawDescription: string,
  department: string,
  language: "vi" | "en"
): Promise<SOP> {
  const langNote =
    language === "vi"
      ? "The input is in Vietnamese. Generate the SOP in Vietnamese."
      : "The input is in English. Generate the SOP in English.";

  const userPrompt = `${langNote}

Department context: ${department || "Not specified"}

Raw process description:
"""
${rawDescription}
"""

Convert this into a complete, professional SOP JSON object. Today's date is ${new Date().toISOString().split("T")[0]}.`;

  let jsonText = "";

  if (process.env.ANTHROPIC_API_KEY) {
    const client = getAnthropicClient();
    const response = await client.messages.create({
      model: process.env.ANTHROPIC_MODEL || "claude-3-5-sonnet-latest",
      max_tokens: 4096,
      messages: [
        {
          role: "user",
          content: userPrompt,
        },
      ],
      system: SYSTEM_PROMPT,
    });

    const content = response.content[0];
    if (content.type !== "text") {
      throw new Error("Unexpected response type from Claude");
    }
    jsonText = content.text.trim();
  } else if (process.env.OPENROUTER_API_KEY) {
    const openRouterMaxTokens = Number(process.env.OPENROUTER_MAX_TOKENS || 4096);
    const response = await fetch("https://openrouter.ai/api/v1/chat/completions", {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${process.env.OPENROUTER_API_KEY}`,
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/mainguyenbinhtan/ai-sop-generator",
        "X-Title": "AI SOP Generator",
      },
      body: JSON.stringify({
        model: process.env.OPENROUTER_MODEL || "~anthropic/claude-haiku-latest",
        messages: [
          { role: "system", content: SYSTEM_PROMPT },
          { role: "user", content: userPrompt }
        ],
        max_tokens: openRouterMaxTokens,
        temperature: 0.3,
      })
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error?.message || "OpenRouter API error");
    }
    jsonText = data.choices[0].message?.content || "";
    jsonText = jsonText.trim();
  } else {
    throw new Error("Không cấu hình API Key nào để tạo SOP (cần ANTHROPIC_API_KEY hoặc OPENROUTER_API_KEY)");
  }
  if (jsonText.startsWith("```")) {
    jsonText = jsonText.replace(/^```(?:json)?\n?/, "").replace(/\n?```$/, "");
  }
  const jsonStart = jsonText.indexOf("{");
  const jsonEnd = jsonText.lastIndexOf("}");
  if (jsonStart !== -1 && jsonEnd !== -1 && jsonEnd > jsonStart) {
    jsonText = jsonText.slice(jsonStart, jsonEnd + 1);
  }

  let parsed: SOP;
  try {
    parsed = JSON.parse(jsonText) as SOP;
  } catch {
    throw new Error(`Failed to parse Claude response as JSON: ${jsonText.slice(0, 200)}`);
  }

  // Validate required fields
  if (!parsed.title || !parsed.steps || !Array.isArray(parsed.steps)) {
    throw new Error("Invalid SOP structure returned from Claude");
  }

  // Ensure category is valid
  const validCategories: SOPCategory[] = [
    "Vận hành", "Kinh doanh", "Kỹ thuật", "HR & Nhân sự",
    "Tài chính", "Marketing", "Khách hàng", "Khác",
  ];
  if (!validCategories.includes(parsed.category as SOPCategory)) {
    parsed.category = "Khác";
  }

  return parsed;
}
