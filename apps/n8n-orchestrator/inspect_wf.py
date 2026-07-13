import json
from pathlib import Path

p = Path('/Users/mainguyenbinhtan/Downloads/Project/personal-ai-platform/apps/n8n-orchestrator/workflows/workflows/Hunter/0420_Hunter_Form_Create_Triggered.json')
with open(p) as f: d = json.load(f)

nodes = {n.get('id'): n.get('name') for n in d.get('nodes', [])}
conn = d.get('connections', {})
print('Node ids:', list(nodes.keys())[:10])
print('Connection keys sample:', list(conn.keys())[:10])

# Find any connection referencing error-handler-55362e03...
bad_id = '55362e03-ca0b-4f5e-a7ff-02828522fc7d'
for k in conn.keys():
    if bad_id in k:
        print('BAD KEY:', k)
        print('Conn value:', json.dumps(conn[k], indent=2)[:500])
        break