import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';

/* ═══════════════════════════════════════════════════════════════
   Tracking Context — Records every AI interaction with metrics
   for detection & tracking per model and per feature.
   ═══════════════════════════════════════════════════════════════ */

const STORAGE_KEY = 'pap_tracking_data';

const TrackingContext = createContext();

export function useTracking() {
  const ctx = useContext(TrackingContext);
  if (!ctx) throw new Error('useTracking must be used within TrackingProvider');
  return ctx;
}

export function TrackingProvider({ children }) {
  const [interactions, setInteractions] = useState([]);

  // Load from localStorage on mount
  useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) setInteractions(JSON.parse(raw));
    } catch (e) { /* ignore parse errors */ }
  }, []);

  // Persist to localStorage on change
  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(interactions));
    } catch (e) { /* ignore write errors */ }
  }, [interactions]);

  const track = useCallback((entry) => {
    const interaction = {
      id: Date.now().toString(36) + Math.random().toString(36).slice(2, 8),
      timestamp: new Date().toISOString(),
      ...entry,
    };
    setInteractions((prev) => [interaction, ...prev].slice(0, 500));
  }, []);

  const clear = useCallback(() => {
    setInteractions([]);
    localStorage.removeItem(STORAGE_KEY);
  }, []);

  // ── Aggregated stats ──

  const getFeatureStats = useCallback(() => {
    const features = {};
    interactions.forEach((i) => {
      const f = i.feature;
      if (!features[f]) features[f] = { count: 0, latencySum: 0, tokenSum: 0, success: 0 };
      features[f].count += 1;
      features[f].latencySum += i.latencyMs || 0;
      features[f].tokenSum += i.tokens || 0;
      if (i.success) features[f].success += 1;
    });
    return Object.entries(features).map(([feature, s]) => ({
      feature,
      count: s.count,
      avgLatencyMs: s.count ? Math.round(s.latencySum / s.count) : 0,
      totalTokens: s.tokenSum,
      successRate: s.count ? Math.round((s.success / s.count) * 100) : 0,
    }));
  }, [interactions]);

  const getModelStats = useCallback(() => {
    const models = {};
    interactions.forEach((i) => {
      const key = `${i.provider}|${i.model || 'default'}`;
      if (!models[key]) models[key] = { count: 0, latencySum: 0, tokenSum: 0, success: 0 };
      models[key].count += 1;
      models[key].latencySum += i.latencyMs || 0;
      models[key].tokenSum += i.tokens || 0;
      if (i.success) models[key].success += 1;
    });
    return Object.entries(models).map(([key, s]) => {
      const [provider, model] = key.split('|');
      return {
        provider,
        model,
        count: s.count,
        avgLatencyMs: s.count ? Math.round(s.latencySum / s.count) : 0,
        totalTokens: s.tokenSum,
        successRate: s.count ? Math.round((s.success / s.count) * 100) : 0,
      };
    });
  }, [interactions]);

  const getProviderStats = useCallback(() => {
    const providers = {};
    interactions.forEach((i) => {
      const p = i.provider;
      if (!providers[p]) providers[p] = { count: 0, latencySum: 0, tokenSum: 0, success: 0 };
      providers[p].count += 1;
      providers[p].latencySum += i.latencyMs || 0;
      providers[p].tokenSum += i.tokens || 0;
      if (i.success) providers[p].success += 1;
    });
    return Object.entries(providers).map(([provider, s]) => ({
      provider,
      count: s.count,
      avgLatencyMs: s.count ? Math.round(s.latencySum / s.count) : 0,
      totalTokens: s.tokenSum,
      successRate: s.count ? Math.round((s.success / s.count) * 100) : 0,
    }));
  }, [interactions]);

  const totalInteractions = interactions.length;
  const totalTokens = interactions.reduce((sum, i) => sum + (i.tokens || 0), 0);
  const avgLatency = interactions.length
    ? Math.round(interactions.reduce((sum, i) => sum + (i.latencyMs || 0), 0) / interactions.length)
    : 0;
  const successRate = interactions.length
    ? Math.round((interactions.filter((i) => i.success).length / interactions.length) * 100)
    : 0;

  return (
    <TrackingContext.Provider value={{
      interactions,
      track,
      clear,
      getFeatureStats,
      getModelStats,
      getProviderStats,
      totalInteractions,
      totalTokens,
      avgLatency,
      successRate,
    }}>
      {children}
    </TrackingContext.Provider>
  );
}
