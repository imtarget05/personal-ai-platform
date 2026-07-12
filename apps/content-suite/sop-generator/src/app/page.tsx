"use client";

import { useState, useEffect } from "react";
import StepIndicator from "@/components/StepIndicator";
import InputPanel from "@/components/InputPanel";
import SOPPreview from "@/components/SOPPreview";
import LoadingSpinner from "@/components/LoadingSpinner";
import SuccessModal from "@/components/SuccessModal";
import type { SOPInput, EditableSOP, GenerateResponse, SaveResponse } from "@/types/sop";

type AppState = "input" | "loading" | "preview" | "saving" | "done";

export default function Home() {
  const [appState, setAppState] = useState<AppState>("input");
  const [currentSOP, setCurrentSOP] = useState<EditableSOP | null>(null);
  const [savedResult, setSavedResult] = useState<{ notionUrl: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isDemo, setIsDemo] = useState(true);
  const [integrations, setIntegrations] = useState({ hasNotion: false, hasSheets: false });

  useEffect(() => {
    fetch("/api/status")
      .then((res) => res.json())
      .then((data) => {
        if (data.success) {
          setIsDemo(data.isDemo);
          setIntegrations({
            hasNotion: data.hasNotion,
            hasSheets: data.hasSheets,
          });
        }
      })
      .catch((err) => {
        console.error("Failed to fetch integration status:", err);
      });
  }, []);

  // Step 1 → 2: Generate SOP from raw input
  const handleGenerate = async (input: SOPInput) => {
    setError(null);
    setAppState("loading");

    try {
      const res = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
      });

      const data: GenerateResponse = await res.json();

      if (!res.ok || !data.success || !data.sop) {
        throw new Error(data.error || "Lỗi không xác định từ server");
      }

      const editableSOP: EditableSOP = {
        ...data.sop,
        createdBy: input.createdBy,
        rawInput: input.rawDescription,
      };

      setCurrentSOP(editableSOP);
      setAppState("preview");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Lỗi kết nối server";
      setError(msg);
      setAppState("input");
    }
  };

  // Step 2 → 3: Save to Notion + Sheets
  const handleSave = async () => {
    if (!currentSOP) return;
    setAppState("saving");
    setError(null);

    try {
      const res = await fetch("/api/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(currentSOP),
      });

      const data: SaveResponse = await res.json();

      if (!res.ok || !data.success) {
        throw new Error(data.error || "Lỗi khi lưu SOP");
      }

      setSavedResult({ notionUrl: data.notionUrl || "https://notion.so/demo-page" });
      setAppState("done");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Lỗi lưu dữ liệu";
      setError(msg);
      setAppState("preview");
    }
  };

  // Reset to start
  const handleReset = () => {
    setAppState("input");
    setCurrentSOP(null);
    setSavedResult(null);
    setError(null);
  };

  const currentStep = appState === "input" || appState === "loading" ? 1
    : appState === "preview" || appState === "saving" ? 2
    : 3;

  return (
    <div className="app-container">
      {/* Header */}
      <header className="app-header">
        <div className="app-header__logo">
          <div className="app-header__logo-icon" aria-hidden="true">📋</div>
          <span className="app-header__logo-text">AI SOP Generator</span>
        </div>
        <span className="app-header__badge">Beta v1.0</span>
      </header>

      {/* Main */}
      <main className="app-main" id="main-content">
        <StepIndicator currentStep={currentStep} />

        {/* Error banner */}
        {error && (
          <div
            role="alert"
            style={{
              background: "rgba(239,68,68,0.1)",
              border: "1px solid rgba(239,68,68,0.3)",
              borderRadius: "var(--radius-md)",
              padding: "12px 16px",
              color: "var(--color-danger)",
              fontSize: "14px",
              marginBottom: "24px",
              display: "flex",
              alignItems: "center",
              gap: "8px",
            }}
          >
            <span>❌</span>
            <span>{error}</span>
            <button
              onClick={() => setError(null)}
              style={{
                marginLeft: "auto",
                background: "none",
                border: "none",
                color: "inherit",
                cursor: "pointer",
                fontSize: "18px",
              }}
              aria-label="Đóng thông báo lỗi"
            >
              ×
            </button>
          </div>
        )}

        {/* Step 1: Input */}
        {(appState === "input") && (
          <InputPanel
            onSubmit={handleGenerate}
            isDemo={isDemo}
          />
        )}

        {/* Step 1 → 2: Loading */}
        {appState === "loading" && (
          <div className="glass-card fade-in" style={{ padding: "0" }}>
            <LoadingSpinner />
          </div>
        )}

        {/* Step 2: Preview & Edit */}
        {(appState === "preview" || appState === "saving") && currentSOP && (
          <SOPPreview
            sop={currentSOP}
            onChange={setCurrentSOP}
            onApprove={handleSave}
            onBack={() => setAppState("input")}
            isSaving={appState === "saving"}
          />
        )}

        {/* Step 3: Done */}
        {appState === "done" && savedResult && currentSOP && (
          <>
            <div
              className="glass-card fade-in"
              style={{ padding: "48px", textAlign: "center" }}
            >
              <p style={{ fontSize: "64px", marginBottom: "16px" }}>🎉</p>
              <h2 style={{ fontSize: "22px", fontWeight: 700, color: "var(--color-text)", marginBottom: "8px" }}>
                SOP đã được tạo thành công!
              </h2>
              <p style={{ color: "var(--color-text-muted)", marginBottom: "24px" }}>
                Đang hiển thị kết quả...
              </p>
            </div>
            <SuccessModal
              sopTitle={currentSOP.title}
              notionUrl={savedResult.notionUrl}
              stepCount={currentSOP.steps.length}
              onCreateNew={handleReset}
            />
          </>
        )}
      </main>

      {/* Footer */}
      <footer style={{
        textAlign: "center",
        padding: "24px",
        color: "var(--color-text-subtle)",
        fontSize: "12px",
        borderTop: "1px solid var(--color-border)",
      }}>
        AI SOP Generator · Powered by Claude AI · Notion · Google Sheets
      </footer>
    </div>
  );
}
