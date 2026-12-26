"""Verify the Studio-derived offline files. No credentials or learner data."""
from pathlib import Path
from hashlib import sha256
import json

root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'studio-release.json').read_text(encoding='utf-8'))
folder=root/'kaikou'
paths={p.relative_to(folder).as_posix():sha256(p.read_bytes()).hexdigest()
       for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
assert manifest['publisher']=='Speaking Studio' and paths==manifest['files']
text=(folder/'SKILL.md').read_text(encoding='utf-8')
assert manifest['version'] in text and manifest['rulesHash'] in text
assert 'resume_practice' in text and 'archiveLessonId' in text
assert 'KAIKOU-progress' not in text and 'libfile_' not in text
assert '唯一正式档案' in text and '版本差异' in text
print('Studio client verified',manifest['version'],len(paths),manifest['rulesHash'])
