"use client";

import { useState } from "react";
import type { SOPInput } from "@/types/sop";

interface InputPanelProps {
  onSubmit: (input: SOPInput) => void;
  isDemo: boolean;
}

const SAMPLE_PROMPTS = [
  "Quy trình xử lý đơn hàng bị lỗi",
  "Quy trình onboarding nhân viên mới",
  "Quy trình phê duyệt ngân sách",
  "Quy trình xử lý khiếu nại khách hàng",
  "Quy trình backup dữ liệu hàng ngày",
];

const DEPARTMENTS = [
  "Vận hành",
  "Kinh doanh & Bán hàng",
  "Kỹ thuật & IT",
  "HR & Nhân sự",
  "Tài chính & Kế toán",
  "Marketing",
  "Chăm sóc khách hàng",
  "Pháp lý & Tuân thủ",
  "Khác",
];

const MAX_CHARS = 2000;

export default function InputPanel({ onSubmit, isDemo }: InputPanelProps) {
  const [rawDescription, setRawDescription] = useState("");
  const [createdBy, setCreatedBy] = useState("");
  const [department, setDepartment] = useState("");
  const [language, setLanguage] = useState<"vi" | "en">("vi");
  const [errors, setErrors] = useState<Record<string, string>>({});

  const charCount = rawDescription.length;
  const charWarning = charCount > MAX_CHARS * 0.85;
  const charDanger = charCount >= MAX_CHARS;

  const validate = () => {
    const newErrors: Record<string, string> = {};
    if (!rawDescription.trim()) {
      newErrors.rawDescription = "Vui lòng nhập mô tả quy trình";
    } else if (rawDescription.trim().length < 20) {
      newErrors.rawDescription = "Mô tả cần ít nhất 20 ký tự";
    }
    if (!createdBy.trim()) {
      newErrors.createdBy = "Vui lòng nhập tên của bạn";
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;
    onSubmit({ rawDescription: rawDescription.trim(), createdBy: createdBy.trim(), department, language });
  };

  const applySamplePrompt = (prompt: string) => {
    setRawDescription(prompt);
    setErrors((prev) => ({ ...prev, rawDescription: "" }));
  };

  return (
    <div className="glass-card input-panel fade-in">
      {isDemo && (
        <div className="demo-banner" role="alert">
          <span>⚠️</span>
          <span>
            <strong>Chế độ Demo</strong> — Không tìm thấy ANTHROPIC_API_KEY.
            SOP mẫu sẽ được sử dụng thay thế. Xem <code>.env.example</code> để cấu hình.
          </span>
        </div>
      )}

      <div className="input-panel__header">
        <h1 className="input-panel__title">✨ Tạo SOP từ mô tả thô</h1>
        <p className="input-panel__subtitle">
          Nhập mô tả quy trình bằng ngôn ngữ tự nhiên — AI sẽ tự động chuẩn hóa thành SOP có cấu trúc
        </p>
      </div>

      <form className="input-panel__form" onSubmit={handleSubmit} noValidate>
        {/* Raw description */}
        <div className="form-group">
          <label className="form-label" htmlFor="raw-description">
            📝 Mô tả quy trình <span className="required">*</span>
          </label>
          <textarea
            id="raw-description"
            className={`form-textarea ${errors.rawDescription ? "error" : ""}`}
            placeholder={`Ví dụ: "Khi có đơn hàng bị lỗi, nhân viên CSKH cần liên hệ khách hàng trong vòng 2 tiếng, xác nhận tình trạng, sau đó báo cáo lên quản lý để quyết định hoàn tiền hoặc giao lại hàng..."`}
            value={rawDescription}
            onChange={(e) => {
              if (e.target.value.length <= MAX_CHARS) {
                setRawDescription(e.target.value);
                if (errors.rawDescription) setErrors((p) => ({ ...p, rawDescription: "" }));
              }
            }}
            aria-describedby="raw-description-hint"
            style={{ minHeight: "160px" }}
          />
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            {errors.rawDescription ? (
              <span style={{ fontSize: "12px", color: "var(--color-danger)" }}>
                ⚠ {errors.rawDescription}
              </span>
            ) : (
              <span id="raw-description-hint" style={{ fontSize: "12px", color: "var(--color-text-subtle)" }}>
                Càng chi tiết, SOP càng chính xác
              </span>
            )}
            <span className={`char-count ${charDanger ? "danger" : charWarning ? "warning" : ""}`}>
              {charCount}/{MAX_CHARS}
            </span>
          </div>
        </div>

        {/* Quick prompts */}
        <div className="form-group">
          <span className="form-label">💡 Gợi ý nhanh</span>
          <div className="input-panel__tips">
            {SAMPLE_PROMPTS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="tip-chip"
                onClick={() => applySamplePrompt(prompt)}
                aria-label={`Dùng mẫu: ${prompt}`}
              >
                {prompt}
              </button>
            ))}
          </div>
        </div>

        {/* User info row */}
        <div className="input-panel__row">
          <div className="form-group">
            <label className="form-label" htmlFor="created-by">
              👤 Người tạo <span className="required">*</span>
            </label>
            <input
              id="created-by"
              type="text"
              className="form-input"
              placeholder="Nguyễn Văn A"
              value={createdBy}
              onChange={(e) => {
                setCreatedBy(e.target.value);
                if (errors.createdBy) setErrors((p) => ({ ...p, createdBy: "" }));
              }}
              aria-invalid={!!errors.createdBy}
            />
            {errors.createdBy && (
              <span style={{ fontSize: "12px", color: "var(--color-danger)" }}>
                ⚠ {errors.createdBy}
              </span>
            )}
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="department">
              🏢 Phòng ban
            </label>
            <select
              id="department"
              className="form-select"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
            >
              <option value="">— Chọn phòng ban —</option>
              {DEPARTMENTS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Language toggle */}
        <div className="form-group">
          <span className="form-label">🌐 Ngôn ngữ đầu ra</span>
          <div className="lang-toggle" role="group" aria-label="Chọn ngôn ngữ">
            <button
              type="button"
              id="lang-vi"
              className={`lang-toggle__btn ${language === "vi" ? "active" : ""}`}
              onClick={() => setLanguage("vi")}
              aria-pressed={language === "vi"}
            >
              🇻🇳 Tiếng Việt
            </button>
            <button
              type="button"
              id="lang-en"
              className={`lang-toggle__btn ${language === "en" ? "active" : ""}`}
              onClick={() => setLanguage("en")}
              aria-pressed={language === "en"}
            >
              🇺🇸 English
            </button>
          </div>
        </div>

        {/* Submit */}
        <button
          type="submit"
          id="generate-sop-btn"
          className="btn btn-primary btn-lg w-full"
          style={{ marginTop: "8px" }}
        >
          <span>🤖</span>
          <span>Tạo SOP với AI</span>
        </button>
      </form>
    </div>
  );
}
