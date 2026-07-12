"use client";

interface SuccessModalProps {
  sopTitle: string;
  notionUrl: string;
  stepCount: number;
  onCreateNew: () => void;
}

export default function SuccessModal({
  sopTitle,
  notionUrl,
  stepCount,
  onCreateNew,
}: SuccessModalProps) {
  const isDemoUrl = notionUrl === "https://notion.so/demo-page";

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-label="SOP đã được lưu thành công">
      <div className="modal-card">
        <div className="modal-success-icon" aria-hidden="true">🎉</div>

        <h2 className="modal-title">SOP đã được lưu!</h2>
        <p className="modal-subtitle">
          <strong style={{ color: "var(--color-text)" }}>&ldquo;{sopTitle}&rdquo;</strong>
          <br />
          đã được chuẩn hóa và lưu vào Notion thành công.
        </p>

        <div className="modal-stats">
          <div className="modal-stat">
            <div className="modal-stat__label">Số bước SOP</div>
            <div className="modal-stat__value">{stepCount}</div>
          </div>
          <div className="modal-stat">
            <div className="modal-stat__label">Phiên bản</div>
            <div className="modal-stat__value">v1.0</div>
          </div>
          <div className="modal-stat">
            <div className="modal-stat__label">Trạng thái</div>
            <div className="modal-stat__value" style={{ fontSize: "14px", color: "var(--color-warning)" }}>
              Draft
            </div>
          </div>
          <div className="modal-stat">
            <div className="modal-stat__label">Log Sheets</div>
            <div className="modal-stat__value" style={{ fontSize: "14px", color: "var(--color-success)" }}>
              ✓ Đã ghi
            </div>
          </div>
        </div>

        <div className="modal-actions">
          {!isDemoUrl ? (
            <a
              id="view-notion-btn"
              href={notionUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-primary btn-lg w-full"
            >
              <span>📄</span>
              <span>Xem trong Notion</span>
              <span style={{ fontSize: "12px" }}>↗</span>
            </a>
          ) : (
            <div
              style={{
                padding: "12px 16px",
                background: "rgba(245,158,11,0.1)",
                border: "1px solid rgba(245,158,11,0.3)",
                borderRadius: "var(--radius-md)",
                fontSize: "13px",
                color: "var(--color-warning)",
                textAlign: "center",
              }}
            >
              ⚠ Demo mode — Cấu hình NOTION_API_KEY để lưu thực sự
            </div>
          )}

          <button
            id="create-new-sop-btn"
            className="btn btn-secondary w-full"
            onClick={onCreateNew}
            type="button"
          >
            <span>✨</span>
            <span>Tạo SOP mới</span>
          </button>
        </div>

        <p style={{ fontSize: "12px", color: "var(--color-text-subtle)", marginTop: "16px" }}>
          📊 Lịch sử tạo SOP đã được log vào Google Sheets
        </p>
      </div>
    </div>
  );
}
