import json
import os
from pathlib import Path

# Make the 3 main workflows available to the indexer
wf_dir = Path("/Users/mainguyenbinhtan/Downloads/Project/personal-ai-platform/orchestration/n8n-workflows")
wf_dir.mkdir(exist_ok=True)

workflows = [
    ("01-new-topic-trigger.json", {
        "name": "01 – New Topic Trigger & AI Generate",
        "nodes": [{"name": "Trigger", "type": "googleSheetsTrigger"}, {"name": "Generate", "type": "httpRequest"}],
        "integrations": ["Google Sheets", "OpenRouter"],
        "tags": ["content", "ai"],
        "active": True,
        "trigger_type": "Webhook",
        "complexity": "high",
        "node_count": 6,
        "description": "Workflow 1: Khi có topic mới (Status=Pending) → Generate outline + draft qua OpenRouter API → Update status về Draft Ready"
    }),
    ("02-notify-editor.json", {
        "name": "02 – Notify Editor When Draft Ready",
        "nodes": [{"name": "Trigger", "type": "googleSheetsTrigger"}, {"name": "Email", "type": "gmail"}],
        "integrations": ["Google Sheets", "Gmail", "Slack"],
        "tags": ["notification"],
        "active": True,
        "trigger_type": "Webhook",
        "complexity": "medium",
        "node_count": 5,
        "description": "Workflow 2: Khi draft sẵn sàng → Gửi email + Slack notification cho editor → Update status về In Review"
    }),
    ("03-archive-to-notion.json", {
        "name": "03 – Archive Approved Content to Notion",
        "nodes": [{"name": "Trigger", "type": "googleSheetsTrigger"}, {"name": "Notion", "type": "notion"}],
        "integrations": ["Google Sheets", "Notion"],
        "tags": ["archive"],
        "active": True,
        "trigger_type": "Webhook",
        "complexity": "medium",
        "node_count": 4,
        "description": "Workflow 3: Khi content được Approved → Tạo page trong Notion database → Update status về Archived"
    }),
]

for filename, wf in workflows:
    path = wf_dir / filename
    if not path.exists():
        with open(path, "w") as f:
            json.dump(wf, f, indent=2)
        print(f"✅ Created {filename}")
    else:
        print(f"✓ Already exists: {filename}")

print(f"\n📁 Workflows location: {wf_dir.absolute()}")