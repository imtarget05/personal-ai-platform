"use client";

import { useState } from "react";
import type { EditableSOP, SOPStep } from "@/types/sop";

interface SOPPreviewProps {
  sop: EditableSOP;
  onChange: (sop: EditableSOP) => void;
  onApprove: () => void;
  onBack: () => void;
  isSaving: boolean;
}

export default function SOPPreview({ sop, onChange, onApprove, onBack, isSaving }: SOPPreviewProps) {
  const [expandedSteps, setExpandedSteps] = useState<Set<number>>(new Set([1]));

  const toggleStep = (id: number) => {
    setExpandedSteps((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const updateField = <K extends keyof EditableSOP>(key: K, value: EditableSOP[K]) => {
    onChange({ ...sop, [key]: value });
  };

  const updateStep = (stepId: number, updates: Partial<SOPStep>) => {
    onChange({
      ...sop,
      steps: sop.steps.map((s) => (s.id === stepId ? { ...s, ...updates } : s)),
    });
  };

  const updateChecklist = (stepId: number, idx: number, value: string) => {
    const step = sop.steps.find((s) => s.id === stepId)!;
    const newChecklist = [...step.checklist];
    newChecklist[idx] = value;
    updateStep(stepId, { checklist: newChecklist });
  };

  const addChecklistItem = (stepId: number) => {
    const step = sop.steps.find((s) => s.id === stepId)!;
    updateStep(stepId, { checklist: [...step.checklist, ""] });
  };

  const removeChecklistItem = (stepId: number, idx: number) => {
    const step = sop.steps.find((s) => s.id === stepId)!;
    updateStep(stepId, { checklist: step.checklist.filter((_, i) => i !== idx) });
  };

  const updateListItem = (listKey: "risks" | "references", idx: number, value: string) => {
    const list = [...sop[listKey]];
    list[idx] = value;
    updateField(listKey, list);
  };

  const addListItem = (listKey: "risks" | "references") => {
    updateField(listKey, [...sop[listKey], ""]);
  };

  const removeListItem = (listKey: "risks" | "references", idx: number) => {
    updateField(listKey, sop[listKey].filter((_, i) => i !== idx));
  };

  return (
    <div className="glass-card sop-preview fade-in">
      {/* Header */}
      <div className="sop-preview__header">
        <div style={{ flex: 1 }}>
          <label className="form-label" htmlFor="sop-title-input" style={{ marginBottom: "6px" }}>
            📄 Tiêu đề SOP
          </label>
          <input
            id="sop-title-input"
            className="sop-title-input"
            value={sop.title}
            onChange={(e) => updateField("title", e.target.value)}
            aria-label="Tiêu đề SOP"
          />
          <div className="sop-meta-badges">
            <span className="sop-badge sop-badge--category">{sop.category}</span>
            {sop.tags.slice(0, 4).map((tag) => (
              <span key={tag} className="sop-badge sop-badge--tag">
                #{tag}
              </span>
            ))}
            <span className="sop-badge sop-badge--version">v{sop.version}</span>
            <span className="sop-badge sop-badge--status">{sop.status}</span>
          </div>
        </div>
      </div>

      {/* Basic Info */}
      <div className="sop-section">
        <div className="sop-section__title">ℹ️ Thông tin cơ bản</div>
        <div className="sop-info-grid">
          {[
            { label: "Phòng ban", key: "department" as const },
            { label: "Người phụ trách", key: "owner" as const },
            { label: "Ngày review", key: "reviewDate" as const },
            { label: "Người tạo", key: "createdBy" as const },
          ].map(({ label, key }) => (
            <div key={key} className="sop-info-item">
              <span className="sop-info-label">{label}</span>
              <input
                className="sop-info-value"
                value={sop[key] as string}
                onChange={(e) => updateField(key, e.target.value)}
                aria-label={label}
                type={key === "reviewDate" ? "date" : "text"}
              />
            </div>
          ))}
        </div>
      </div>

      {/* Purpose */}
      <div className="sop-section">
        <div className="sop-section__title">🎯 Mục đích</div>
        <textarea
          className="sop-text-block"
          value={sop.purpose}
          onChange={(e) => updateField("purpose", e.target.value)}
          aria-label="Mục đích SOP"
        />
      </div>

      {/* Scope */}
      <div className="sop-section">
        <div className="sop-section__title">📋 Phạm vi áp dụng</div>
        <textarea
          className="sop-text-block"
          value={sop.scope}
          onChange={(e) => updateField("scope", e.target.value)}
          aria-label="Phạm vi áp dụng"
          style={{ minHeight: "60px" }}
        />
      </div>

      {/* Steps */}
      <div className="sop-section">
        <div className="sop-section__title">📝 Các bước thực hiện ({sop.steps.length} bước)</div>
        <div className="steps-list">
          {sop.steps.map((step) => {
            const expanded = expandedSteps.has(step.id);
            return (
              <div key={step.id} className="step-card">
                <div
                  className="step-card__header"
                  onClick={() => toggleStep(step.id)}
                  role="button"
                  aria-expanded={expanded}
                  tabIndex={0}
                  onKeyDown={(e) => e.key === "Enter" && toggleStep(step.id)}
                >
                  <div className="step-card__number">{step.id}</div>
                  <input
                    className="step-card__title-input"
                    value={step.title}
                    onChange={(e) => {
                      e.stopPropagation();
                      updateStep(step.id, { title: e.target.value });
                    }}
                    onClick={(e) => e.stopPropagation()}
                    aria-label={`Tiêu đề bước ${step.id}`}
                  />
                  <div className="step-card__meta">
                    <span>⏱ {step.timeEstimate}</span>
                    <span style={{ color: "var(--color-text-subtle)", fontSize: "18px" }}>
                      {expanded ? "▲" : "▼"}
                    </span>
                  </div>
                </div>

                <div className={`step-card__body ${expanded ? "" : "collapsed"}`}>
                  {/* Description */}
                  <div className="step-field">
                    <span className="step-field-label">Mô tả</span>
                    <textarea
                      className="step-field-textarea"
                      value={step.description}
                      onChange={(e) => updateStep(step.id, { description: e.target.value })}
                      aria-label={`Mô tả bước ${step.id}`}
                    />
                  </div>

                  {/* Responsible & Time */}
                  <div className="step-field-row">
                    <div className="step-field">
                      <span className="step-field-label">Người phụ trách</span>
                      <input
                        className="step-field-input"
                        value={step.responsible}
                        onChange={(e) => updateStep(step.id, { responsible: e.target.value })}
                        aria-label={`Người phụ trách bước ${step.id}`}
                      />
                    </div>
                    <div className="step-field">
                      <span className="step-field-label">Thời gian ước tính</span>
                      <input
                        className="step-field-input"
                        value={step.timeEstimate}
                        onChange={(e) => updateStep(step.id, { timeEstimate: e.target.value })}
                        aria-label={`Thời gian bước ${step.id}`}
                      />
                    </div>
                  </div>

                  {/* Checklist */}
                  <div className="step-field">
                    <span className="step-field-label">✅ Checklist ({step.checklist.length} mục)</span>
                    <div className="checklist">
                      {step.checklist.map((item, idx) => (
                        <div key={idx} className="checklist-item">
                          <div className="checklist-item__check">
                            <span style={{ fontSize: "10px", color: "var(--color-primary)" }}>✓</span>
                          </div>
                          <input
                            className="checklist-item__input"
                            value={item}
                            onChange={(e) => updateChecklist(step.id, idx, e.target.value)}
                            placeholder="Mục checklist..."
                            aria-label={`Checklist mục ${idx + 1} bước ${step.id}`}
                          />
                          <button
                            className="checklist-item__remove"
                            onClick={() => removeChecklistItem(step.id, idx)}
                            aria-label="Xóa mục này"
                            type="button"
                          >
                            ×
                          </button>
                        </div>
                      ))}
                      <button
                        className="add-checklist-btn"
                        type="button"
                        onClick={() => addChecklistItem(step.id)}
                      >
                        + Thêm mục checklist
                      </button>
                    </div>
                  </div>

                  {/* Notes */}
                  <div className="step-field">
                    <span className="step-field-label">💡 Lưu ý (tùy chọn)</span>
                    <input
                      className="step-field-input"
                      value={step.notes || ""}
                      onChange={(e) => updateStep(step.id, { notes: e.target.value })}
                      placeholder="Cảnh báo hoặc lưu ý quan trọng..."
                      aria-label={`Lưu ý bước ${step.id}`}
                    />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Risks */}
      <div className="sop-section">
        <div className="sop-section__title">⚠️ Rủi ro & Lưu ý</div>
        <div className="tag-list">
          {sop.risks.map((risk, idx) => (
            <div key={idx} className="tag-item">
              <span className="tag-item__icon">⚠</span>
              <input
                className="tag-item__input"
                value={risk}
                onChange={(e) => updateListItem("risks", idx, e.target.value)}
                placeholder="Mô tả rủi ro..."
                aria-label={`Rủi ro ${idx + 1}`}
              />
              <button
                className="tag-item__remove"
                type="button"
                onClick={() => removeListItem("risks", idx)}
                aria-label="Xóa rủi ro này"
              >
                ×
              </button>
            </div>
          ))}
          <button
            className="add-tag-btn"
            type="button"
            onClick={() => addListItem("risks")}
          >
            + Thêm rủi ro
          </button>
        </div>
      </div>

      {/* References */}
      <div className="sop-section">
        <div className="sop-section__title">📚 Tài liệu tham khảo</div>
        <div className="tag-list">
          {sop.references.map((ref, idx) => (
            <div key={idx} className="tag-item">
              <span className="tag-item__icon">📄</span>
              <input
                className="tag-item__input"
                value={ref}
                onChange={(e) => updateListItem("references", idx, e.target.value)}
                placeholder="Tên tài liệu hoặc đường dẫn..."
                aria-label={`Tài liệu tham khảo ${idx + 1}`}
              />
              <button
                className="tag-item__remove"
                type="button"
                onClick={() => removeListItem("references", idx)}
                aria-label="Xóa tài liệu này"
              >
                ×
              </button>
            </div>
          ))}
          <button
            className="add-tag-btn"
            type="button"
            onClick={() => addListItem("references")}
          >
            + Thêm tài liệu tham khảo
          </button>
        </div>
      </div>

      {/* Action Bar */}
      <div className="sop-action-bar">
        <div className="sop-action-bar__left">
          <span>📊</span>
          <span>
            {sop.steps.length} bước ·{" "}
            {sop.steps.reduce((acc, s) => acc + s.checklist.length, 0)} checklist ·{" "}
            {sop.risks.length} rủi ro
          </span>
        </div>
        <div className="sop-action-bar__right">
          <button
            id="back-to-input-btn"
            className="btn btn-secondary"
            onClick={onBack}
            type="button"
            disabled={isSaving}
          >
            ← Chỉnh lại
          </button>
          <button
            id="approve-save-btn"
            className="btn btn-success btn-lg"
            onClick={onApprove}
            type="button"
            disabled={isSaving}
          >
            {isSaving ? (
              <>
                <span style={{ animation: "spin 1s linear infinite", display: "inline-block" }}>⟳</span>
                <span>Đang lưu...</span>
              </>
            ) : (
              <>
                <span>✅</span>
                <span>Phê duyệt & Lưu vào Notion</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
