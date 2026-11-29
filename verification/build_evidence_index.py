"""Generate immutable GitHub links AFTER the evidence commit exists locally."""
from pathlib import Path
import hashlib
import json
from urllib.parse import quote
from verify_month1 import ROOT,DOCS,SOURCES,ARTIFACTS,git,write_text

BASE='https://github.com/brpuneet898/fedex-process-mining/blob/'
EVIDENCE=['execution.log','pytest.log','pytest.xml','environment.txt','SHA256SUMS.txt','run_manifest.json','verification_summary.md']


def main():
    if git('status','--porcelain').strip():raise SystemExit('Commit evidence first; working tree must be clean.')
    evidence_sha=git('rev-parse','HEAD').decode().strip()
    def blob(sha,path):return git('show',f'{sha}:{path}')
    manifest=json.loads(blob(evidence_sha,'verification/evidence/run_manifest.json'))
    source_sha=manifest['source_commit']
    if not manifest['synthetic_only'] or not manifest['byte_equal_non_pnml'] or any(manifest['test_counts'][k] for k in ['failures','errors','skipped']) or manifest['test_counts']['tests']<28:raise SystemExit('Verification not passed')
    import subprocess
    subprocess.run(['git','merge-base','--is-ancestor',source_sha,evidence_sha],cwd=ROOT,check=True)
    for path in manifest['source_paths']:
        if blob(source_sha,path)!=blob(evidence_sha,path):raise SystemExit(f'Source changed after run: {path}')
    expected={f'synthetic_smoke_test/{name}' for name in ARTIFACTS}
    if set(manifest['artifact_sha256'])!=expected:raise SystemExit('Artifact set mismatch')
    for path,h in manifest['artifact_sha256'].items():
        if hashlib.sha256(blob(evidence_sha,path)).hexdigest()!=h:raise SystemExit(f'Committed checksum mismatch: {path}')
    for name in EVIDENCE:blob(evidence_sha,'verification/evidence/'+name)
    def link(sha,p):return f'- [`{p}`]({BASE}{sha}/{quote(p,safe="/")})'
    lines=['# Month-1 commit-pinned scientific evidence index','','**Synthetic only. No empirical FedEx findings.**','','Professor-reviewed baseline: [`2d0fc508d2beb3e5f5766cd42885e391015b43dc`](https://github.com/brpuneet898/fedex-process-mining/commit/2d0fc508d2beb3e5f5766cd42885e391015b43dc)',f'- Executed source commit: [`{source_sha}`](https://github.com/brpuneet898/fedex-process-mining/commit/{source_sha})',f'- Generated evidence commit: [`{evidence_sha}`](https://github.com/brpuneet898/fedex-process-mining/commit/{evidence_sha})','','The index is committed separately so it can link to immutable existing commits, not its own unknown hash. All six preparatory deliverables are pinned to the exact executed source.','','## Six preparatory deliverables','']
    lines += [link(source_sha,p) for p in DOCS]
    lines += ['','## Executable source, dependency pins and tests','']+[link(source_sha,p) for p in manifest['source_paths'] if p not in DOCS]
    lines += ['','## Generated synthetic data and executable outputs','']+[link(evidence_sha,p) for p in sorted(expected)]
    lines += ['','## Clean-environment run evidence','']+[link(evidence_sha,'verification/evidence/'+n) for n in EVIDENCE]
    lines += ['','All artifact SHA-256 values were verified against the committed bytes before this index was generated. Technical completion does not authorize operational data access or close the scientific gate.','']
    write_text(ROOT/'Month1_Evidence_Index.md','\n'.join(lines))
    print('Created Month1_Evidence_Index.md. Commit it separately and push all three commits.')


if __name__=='__main__':main()
