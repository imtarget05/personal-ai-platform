package main

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"time"
)

// HealthResponse represents the health check response
type HealthResponse struct {
	Status    string `json:"status"`
	Service   string `json:"service"`
	Version   string `json:"version"`
	Timestamp string `json:"timestamp"`
}

// AIResponse represents an AI processing response
type AIResponse struct {
	Model     string `json:"model"`
	Input     string `json:"input"`
	Output    string `json:"output"`
	LatencyMs int64  `json:"latency_ms"`
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8081"
	}

	mux := http.NewServeMux()

	// Health check endpoint
	mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(HealthResponse{
			Status:    "ok",
			Service:   "go-ai-bridge",
			Version:   "1.0.0",
			Timestamp: time.Now().UTC().Format(time.RFC3339),
		})
	})

	// AI processing endpoint (simulates calling Python AI service)
	mux.HandleFunc("/api/process", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}

		var req struct {
			Input string `json:"input"`
			Model string `json:"model"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, fmt.Sprintf("Invalid request: %v", err), http.StatusBadRequest)
			return
		}

		start := time.Now()

		// Simulate AI processing by calling Python backend
		// In production, this would call the Python LLM Router
		output := fmt.Sprintf("Go bridge processed: %s (via %s)", req.Input, req.Model)

		latency := time.Since(start).Milliseconds()

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(AIResponse{
			Model:     req.Model,
			Input:     req.Input,
			Output:    output,
			LatencyMs: latency,
		})
	})

	// REST API proxy endpoint (demonstrates Go understanding of REST/JSON)
	mux.HandleFunc("/api/proxy", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"method":     r.Method,
			"path":       r.URL.Path,
			"query":      r.URL.RawQuery,
			"headers":    r.Header,
			"timestamp":  time.Now().UTC().Format(time.RFC3339),
			"message":    "Go proxy bridge active - connected to Python AI services",
		})
	})

	log.Printf("Go AI Bridge starting on :%s", port)
	log.Printf("Endpoints:")
	log.Printf("  GET  /health      - Health check")
	log.Printf("  POST /api/process - Process AI request")
	log.Printf("  ANY  /api/proxy   - REST API proxy")

	if err := http.ListenAndServe(":"+port, mux); err != nil {
		log.Fatalf("Server failed: %v", err)
	}
}