# Google Tag Manager & GA4 Tracking Integration Demo

**Cho JD1: Thực Tập Sinh IT Biết Dùng AI (Frontend + Tracking)**

## 📊 Tích hợp Google Tag Manager & GA4

### 1. Google Tag Manager Script (Frontend)

```html
<!-- Google Tag Manager -->
<script>
(function(w,d,s,l,i){
  w[l]=w[l]||[];w[l].push({'gtm.start': new Date().getTime(),event:'gtm.js'});
  var f=d.getElementsByTagName(s)[0],
      j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';
  j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;
  f.parentNode.insertBefore(j,f);
})(window,document,'script','dataLayer','GTM-XXXXXXX');
</script>
<!-- End Google Tag Manager -->

<!-- Google Tag Manager (noscript) -->
<noscript>
  <iframe src="https://www.googletagmanager.com/ns.html?id=GTM-XXXXXXX"
  height="0" width="0" style="display:none;visibility:hidden"></iframe>
</noscript>
<!-- End Google Tag Manager (noscript) -->
```

### 2. GA4 Event Tracking trong React App

```typescript
// src/lib/analytics.ts
// GA4 event tracking utility for Smart Document Chatbot

const GA_MEASUREMENT_ID = import.meta.env.VITE_GA4_MEASUREMENT_ID || 'G-XXXXXXXXXX';

// Google Analytics 4 - Page View Tracking
export function trackPageView(pageTitle: string, pagePath: string) {
  if (typeof window !== 'undefined' && typeof window.gtag === 'function') {
    window.gtag('config', GA_MEASUREMENT_ID, {
      page_title: pageTitle,
      page_path: pagePath,
    });
  }
}

// GA4 - Custom Event Tracking
export function trackEvent(
  eventName: string,
  eventParams?: Record<string, any>
) {
  if (typeof window !== 'undefined' && typeof window.gtag === 'function') {
    window.gtag('event', eventName, eventParams);
  }
}

// Chat-specific events
export function trackChatQuery(query: string, documentCount: number) {
  trackEvent('chat_query', {
    query_length: query.length,
    document_count: documentCount,
    search_type: 'rag',
  });
}

// Document upload events
export function trackDocumentUpload(fileType: string, fileSize: number) {
  trackEvent('document_upload', {
    file_type: fileType,
    file_size_bytes: fileSize,
    upload_status: 'success',
  });
}

// AI Response Quality tracking
export function trackAIResponse(
  responseTimeMs: number,
  confidenceScore: number,
  strategyUsed: string
) {
  trackEvent('ai_response', {
    response_time_ms: responseTimeMs,
    confidence_score: confidenceScore,
    rag_strategy: strategyUsed,
  });
}

// Error tracking
export function trackError(errorType: string, errorMessage: string) {
  trackEvent('app_error', {
    error_type: errorType,
    error_message: errorMessage,
  });
}
```

### 3. Omnichannel Tracking Events

```typescript
// src/lib/omnichannel.ts
// Omnichannel event tracking cho Facebook Pixel, TikTok, LinkedIn

// Facebook Pixel
export function trackFacebookEvent(eventName: string, params?: Record<string, any>) {
  if (typeof window !== 'undefined' && typeof window.fbq === 'function') {
    window.fbq('track', eventName, params);
  }
}

// TikTok Pixel
export function trackTikTokEvent(eventName: string, params?: Record<string, any>) {
  if (typeof window !== 'undefined' && typeof window.ttq === 'function') {
    window.ttq.track(eventName, params);
  }
}
```

### 4. GTM DataLayer Integration

```typescript
// src/lib/datalayer.ts
// Push data events to Google Tag Manager DataLayer

export function pushToDataLayer(data: Record<string, any>) {
  if (typeof window !== 'undefined') {
    window.dataLayer = window.dataLayer || [];
    window.dataLayer.push(data);
  }
}

// Track user interactions for GTM
export function trackInteraction(
  category: string,
  action: string,
  label?: string,
  value?: number
) {
  pushToDataLayer({
    event: 'user_interaction',
    interaction_category: category,
    interaction_action: action,
    interaction_label: label,
    interaction_value: value,
  });
}
```

---

## 📈 PageSpeed & SEO Technical Optimization

### Frontend Optimization (Vite + React)

```typescript
// vite.config.ts optimizations
export default defineConfig({
  plugins: [react()],
  build: {
    // Chunk splitting for faster loading
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom'],
          ui: ['@tanstack/react-query', 'react-router-dom'],
        },
      },
    },
    // Minification
    minify: 'terser',
    terserOptions: {
      compress: {
        drop_console: true,
        drop_debugger: true,
      },
    },
    // CSS optimization
    cssCodeSplit: true,
    // Source maps for production
    sourcemap: false,
  },
  // Image optimization
  assetsInlineLimit: 4096, // Inline images < 4KB as base64
});
```

### SEO Meta Tags Implementation

```tsx
// src/components/SEOHead.tsx
import { Helmet } from 'react-helmet-async';

interface SEOProps {
  title: string;
  description: string;
  canonicalUrl?: string;
  ogImage?: string;
  ogType?: string;
}

export function SEOHead({
  title,
  description,
  canonicalUrl,
  ogImage = '/og-default.png',
  ogType = 'website',
}: SEOProps) {
  const siteName = 'Smart Document Chatbot';
  const fullTitle = `${title} | ${siteName}`;

  return (
    <Helmet>
      <title>{fullTitle}</title>
      <meta name="description" content={description} />
      <link rel="canonical" href={canonicalUrl} />

      {/* Open Graph */}
      <meta property="og:title" content={fullTitle} />
      <meta property="og:description" content={description} />
      <meta property="og:image" content={ogImage} />
      <meta property="og:type" content={ogType} />
      <meta property="og:site_name" content={siteName} />

      {/* Twitter Card */}
      <meta name="twitter:card" content="summary_large_image" />
      <meta name="twitter:title" content={fullTitle} />
      <meta name="twitter:description" content={description} />
      <meta name="twitter:image" content={ogImage} />

      {/* SEO Technical */}
      <meta name="robots" content="index, follow" />
      <meta name="viewport" content="width=device-width, initial-scale=1.0" />
      <meta httpEquiv="X-UA-Compatible" content="IE=edge" />
    </Helmet>
  );
}
```

### PageSpeed Monitoring

```typescript
// src/lib/pagespeed.ts
// Google PageSpeed Insights API integration

const PAGESPEED_API = 'https://www.googleapis.com/pagespeedonline/v5/runPagespeed';

export async function checkPageSpeed(url: string, strategy: 'mobile' | 'desktop' = 'mobile') {
  const apiKey = import.meta.env.VITE_PAGESPEED_API_KEY;
  
  const params = new URLSearchParams({
    url,
    strategy,
    key: apiKey || '',
  });

  try {
    const response = await fetch(`${PAGESPEED_API}?${params}`);
    const data = await response.json();
    
    return {
      performance: data.lighthouseResult?.categories?.performance?.score * 100,
      seo: data.lighthouseResult?.categories?.seo?.score * 100,
      accessibility: data.lighthouseResult?.categories?.accessibility?.score * 100,
      bestPractices: data.lighthouseResult?.categories?.['best-practices']?.score * 100,
      metrics: {
        fcp: data.lighthouseResult?.audits?.['first-contentful-paint']?.numericValue,
        lcp: data.lighthouseResult?.audits?.['largest-contentful-paint']?.numericValue,
        tti: data.lighthouseResult?.audits?.['interactive']?.numericValue,
        cls: data.lighthouseResult?.audits?.['cumulative-layout-shift']?.numericValue,
      },
    };
  } catch (error) {
    console.error('PageSpeed check failed:', error);
    return null;
  }
}
```

---

## 🔄 n8n Workflow Automation Demo

### Workflow 1: AI Content Auto-Poster

```json
{
  "name": "AI Content Auto-Poster",
  "nodes": [
    {
      "name": "Schedule Trigger",
      "type": "n8n-nodes-base.scheduleTrigger",
      "parameters": {
        "rule": {
          "interval": 360  // Every 6 hours
        }
      }
    },
    {
      "name": "Generate Content with AI",
      "type": "n8n-nodes-base.httpRequest",
      "parameters": {
        "url": "http://localhost:8000/api/agent/invoke",
        "method": "POST",
        "sendBody": true,
        "bodyParameters": {
          "parameters": [
            {"name": "query", "value": "Generate a social media post about AI technology trends"},
            {"name": "sessionId", "value": "={{ $json.sessionId || 'auto-post' }}"}
          ]
        }
      }
    },
    {
      "name": "Post to Facebook",
      "type": "n8n-nodes-base.facebookGraphApi",
      "parameters": {
        "resource": "page",
        "operation": "create",
        "message": "={{ $json.content }}"
      }
    },
    {
      "name": "Post to LinkedIn",
      "type": "n8n-nodes-base.linkedIn",
      "parameters": {
        "resource": "post",
        "operation": "create",
        "content": "={{ $json.content }}"
      }
    }
  ],
  "connections": {
    "Schedule Trigger": {"main": [[{"node": "Generate Content with AI", "type": "main", "index": 0}]]},
    "Generate Content with AI": {
      "main": [
        [{"node": "Post to Facebook", "type": "main", "index": 0}],
        [{"node": "Post to LinkedIn", "type": "main", "index": 0}]
      ]
    }
  }
}
```

### Workflow 2: Document Processing Pipeline

```json
{
  "name": "Auto Document Ingestion",
  "nodes": [
    {
      "name": "Webhook Trigger",
      "type": "n8n-nodes-base.webhook",
      "parameters": {
        "path": "document-ingest",
        "responseMode": "onReceived"
      }
    },
    {
      "name": "Download Document",
      "type": "n8n-nodes-base.httpRequest",
      "parameters": {
        "url": "={{ $json.downloadUrl }}",
        "method": "GET"
      }
    },
    {
      "name": "Call RAG Ingestion API",
      "type": "n8n-nodes-base.httpRequest",
      "parameters": {
        "url": "http://localhost:8080/api/documents/upload",
        "method": "POST",
        "sendBody": true,
        "bodyParameters": {
          "parameters": [{"name": "file", "value": "={{ $binary.data }}"}]
        }
      }
    }
  ]
}
```

---

## 🚀 Apply JD1 - Câu chuyện cho CV

> "Tôi đã xây dựng Smart Document Chatbot (React + Vite) với tích hợp Google Analytics 4, tracking events cho user interactions, và cấu hình SEO technical (meta tags, Open Graph, canonical URLs). Tôi triển khai n8n workflow tự động hóa posting content lên Facebook/LinkedIn sau khi AI generate. Frontend được tối ưu PageSpeed với chunk splitting, lazy loading, và image optimization. Ngoài ra tôi còn có Go microservice bridge để kết nối các hệ thống."