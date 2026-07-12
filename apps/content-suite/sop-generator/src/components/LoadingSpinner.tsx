"use client";

import { useState, useEffect } from "react";

export default function LoadingSpinner() {
  const [activeStep, setActiveStep] = useState(0);

  const loadingSteps = [
    "Đang phân tích mô tả quy trình...",
    "Claude AI đang chuẩn hóa SOP...",
    "Xác định các bước thực hiện...",
    "Tạo checklist và phân công trách nhiệm...",
    "Hoàn thiện cấu trúc SOP...",
  ];

  useEffect(() => {
    const timings = [0, 1500, 3000, 5000, 7000];
    const timers = timings.map((delay, i) =>
      setTimeout(() => setActiveStep(i), delay)
    );
    return () => timers.forEach(clearTimeout);
  }, []);

  return (
    <div className="loading-overlay" role="status" aria-label="Đang tạo SOP">
      <div className="loading-brain">
        <div className="loading-brain__ring" />
        <div className="loading-brain__ring" />
        <div className="loading-brain__ring" />
        <div className="loading-brain__center">🤖</div>
      </div>

      <div>
        <div className="loading-title">AI đang tạo SOP...</div>
        <p style={{ color: "var(--color-text-muted)", fontSize: "14px", textAlign: "center", marginTop: "8px" }}>
          Thường mất 10–20 giây
        </p>
      </div>

      <div className="loading-steps">
        {loadingSteps.map((step, i) => (
          <div
            key={i}
            className={`loading-step ${i === activeStep ? "active" : i < activeStep ? "done" : ""}`}
          >
            <div className="loading-step__dot" />
            <span>{i < activeStep ? "✓ " : ""}{step}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
