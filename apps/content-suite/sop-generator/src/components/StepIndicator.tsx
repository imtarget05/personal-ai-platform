"use client";

interface StepIndicatorProps {
  currentStep: number; // 1, 2, or 3
}

const steps = [
  { id: 1, label: "Nhập liệu", icon: "✏️" },
  { id: 2, label: "Xem & Chỉnh sửa", icon: "👁️" },
  { id: 3, label: "Hoàn thành", icon: "✅" },
];

export default function StepIndicator({ currentStep }: StepIndicatorProps) {
  return (
    <div className="step-indicator" role="navigation" aria-label="Tiến trình">
      {steps.map((step, index) => {
        const isActive = step.id === currentStep;
        const isCompleted = step.id < currentStep;

        return (
          <div
            key={step.id}
            className={`step-item ${isActive ? "active" : ""} ${isCompleted ? "completed" : ""}`}
            style={{ marginLeft: index > 0 ? "80px" : "0" }}
          >
            <div className="step-dot" aria-current={isActive ? "step" : undefined}>
              {isCompleted ? "✓" : isActive ? step.icon : step.id}
            </div>
            <span className="step-label">{step.label}</span>
          </div>
        );
      })}
    </div>
  );
}
