"""Run strict synthetic verification against a committed source snapshot.
No external input dataset, no operational data access, no repository network calls.
Only package installation accesses a package index. All evidence is produced by
actual commands; failure leaves the original repository evidence untouched.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv

ROOT=Path(__file__).resolve().parents[1]
DOCS=['Data_Readiness_Authorization_Matrix.md','Event_Schema_v0.1.csv',
      'FedEx_Scan_Code_Mapping_Questions.md','Data_Quality_Audit_Plan.md',
      'Month1_Checkpoint_Summary.md','Synthetic_PM4Py_Smoke_Test_Plan.md']
SOURCES=['.python-version','.gitattributes','requirements.txt',
         'synthetic_smoke_test/generate_synthetic_log.py',
         'synthetic_smoke_test/validate_and_build_log.py',
         'synthetic_smoke_test/prediction_prefixes.py',
         'synthetic_smoke_test/run_pm4py_smoke_test.py',
         'synthetic_smoke_test/useful_commands.md',
         'verification/verify_month1.py','verification/build_evidence_index.py','verification/README.md']
ARTIFACTS=['data/manifest.json','data/synthetic_events.csv','data/synthetic_ground_truth.csv',
           'outputs/clean_synthetic_events.csv','outputs/validation_summary.json',
           'outputs/smoke_test_results.json','outputs/smoke_test_results.md',
           'outputs/synthetic_dfg.csv','outputs/synthetic_inductive_model.pnml',
           'outputs/synthetic_variants.csv','outputs/prediction_features.csv','outputs/prediction_prefix_index.csv']


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_text(path,text):
    path.write_text(text,encoding='utf-8',newline='\n')


def run():
    if sys.version_info[:3]!=(3,13,7):
        raise SystemExit(f'Python 3.13.7 required; found {sys.version.split()[0]}')
    if git('status','--porcelain').strip():
        raise SystemExit('Commit source changes first; verification requires a clean git checkout.')
    sha=git('rev-parse','HEAD').decode().strip()
    tests=[p for p in git('ls-tree','-r','--name-only',sha,'synthetic_smoke_test/tests').decode().splitlines() if p.endswith('.py')]
    if not {'synthetic_smoke_test/tests/test_synthetic_pipeline.py','synthetic_smoke_test/tests/test_prediction_leakage.py'}<=set(tests):
        raise SystemExit('Required tests missing from source commit')
    paths=DOCS+SOURCES+tests
    tmp=Path(tempfile.mkdtemp(prefix='fedex-month1-'))
    work=tmp/'source';work.mkdir(); evidence=tmp/'evidence';evidence.mkdir()
    transcript=evidence/'execution.log'
    print(f'Isolated working directory: {tmp}',flush=True)
    env=dict(os.environ,PYTHONHASHSEED='0',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONUTF8='1',MPLBACKEND='Agg')
    # Remove external Python import overrides from the child environment.
    env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None);env.pop('PYTEST_ADDOPTS',None)
    def command(args,cwd=work,log=None):
        header='\n$ '+subprocess.list2cmdline([str(x) for x in args])+'\n'
        print(header,flush=True)
        with transcript.open('a',encoding='utf-8',newline='\n') as f:f.write(header)
        proc=subprocess.run([str(x) for x in args],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
        print(proc.stdout,end='',flush=True)
        with transcript.open('a',encoding='utf-8',newline='\n') as f:f.write(proc.stdout+f'\n[exit {proc.returncode}]\n')
        if log is not None:write_text(log,header+proc.stdout+f'\n[exit {proc.returncode}]\n')
        if proc.returncode:raise RuntimeError(f'Command failed ({proc.returncode}): {args}')
        return proc.stdout
    try:
        for name in paths:
            dest=work/name;dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(git('show',f'{sha}:{name}'))
        write_text(transcript,f'SYNTHETIC ONLY\nSource commit: {sha}\nFresh directory; committed allowlisted source files only.\n')
        # Use a brand-new venv; no site packages from the host.
        command([sys.executable,'-m','venv',tmp/'venv'])
        py=tmp/'venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        command([py,'-VV'])
        command([py,'-m','pip','install','--disable-pip-version-check','pip==25.2'])
        command([py,'-m','pip','install','--disable-pip-version-check','--only-binary=:all:','--no-deps','-r','requirements.txt'])
        command([py,'-m','pip','check'])
        freeze=command([py,'-m','pip','freeze','--all'])
        expected={line.split('==')[0].lower().replace('_','-'):line.split('==')[1] for line in (work/'requirements.txt').read_text().splitlines() if line and not line.startswith('#')}
        installed={line.split('==')[0].lower().replace('_','-'):line.split('==')[1] for line in freeze.splitlines() if '==' in line}
        if installed!=expected:raise RuntimeError(f'Environment differs from exact pins: {installed} vs {expected}')
        version=command([py,'-c','import sys,platform,pm4py; print(sys.version); print(platform.platform()); print(platform.machine()); print("PM4Py",pm4py.__version__)'])
        write_text(evidence/'environment.txt',version+'\n'+freeze)
        command([py,'-m','pytest','-v','-ra','--junitxml='+str(evidence/'pytest.xml'),'synthetic_smoke_test/tests'],log=evidence/'pytest.log')
        import xml.etree.ElementTree as ET
        suites=ET.parse(evidence/'pytest.xml').getroot()
        if suites.tag=='testsuite': suites=[suites]
        else:suites=suites.findall('testsuite')
        counts={k:sum(int(s.attrib.get(k,0)) for s in suites) for k in ['tests','failures','errors','skipped']}
        if counts['tests']<28 or any(counts[k] for k in ['failures','errors','skipped']):
            raise RuntimeError(f'Full suite must pass with no skipped tests: {counts}')
        # Two independent generations and PM4Py runs, both from the same source.
        smoke=work/'synthetic_smoke_test'
        for label in ['first','second']:
            run_dir=tmp/label;run_dir.mkdir()
            command([py,smoke/'generate_synthetic_log.py','--seed','42','--cases','200','--out',run_dir/'data'])
            command([py,smoke/'run_pm4py_smoke_test.py','--input',run_dir/'data'/'synthetic_events.csv','--out',run_dir/'outputs'])
        first=tmp/'first';second=tmp/'second'
        hashes={name:digest(first/name) for name in ARTIFACTS}
        second_hashes={name:digest(second/name) for name in ARTIFACTS}
        # PM4Py may use nondeterministic internal IDs in its PNML exporter.
        pnml='outputs/synthetic_inductive_model.pnml'
        differences=[p for p in ARTIFACTS if p!=pnml and hashes[p]!=second_hashes[p]]
        if differences:raise RuntimeError(f'Deterministic output mismatch: {differences}')
        for directory in [first,second]:
            if ET.parse(directory/pnml).getroot().tag.split('}')[-1]!='pnml':raise RuntimeError('Invalid PNML')
        result=json.loads((first/'outputs/smoke_test_results.json').read_text())
        if not result['synthetic_only'] or result['case_count']!=200 or result['valid_event_rows']!=1300 or result['dfg_edges']!=12 or result['variants']!=6 or result['pm4py_version']!='2.7.23.11' or result['audit']['prediction_prefix_cases']!={'P1':140,'P2':180,'P3':160}:raise RuntimeError(f'Unexpected synthetic smoke results: {result}')
        manifest={'synthetic_only':True,'source_commit':sha,'test_counts':counts,'seed':42,'cases':200,
                  'source_paths':paths,'artifact_sha256':{f'synthetic_smoke_test/{p}':h for p,h in hashes.items()},
                  'second_run_sha256':{f'synthetic_smoke_test/{p}':h for p,h in second_hashes.items()},
                  'byte_equal_non_pnml':True,'pnml_byte_equal':hashes[pnml]==second_hashes[pnml],
                  'prediction_prefix_cases':result['audit']['prediction_prefix_cases'],'python':'3.13.7','pm4py':result['pm4py_version']}
        write_text(evidence/'run_manifest.json',json.dumps(manifest,indent=2)+'\n')
        write_text(evidence/'SHA256SUMS.txt',''.join(f'{h}  synthetic_smoke_test/{p}\n' for p,h in sorted(hashes.items())))
        summary=f'''# Month-1 verification — synthetic only

Source commit: `{sha}`

- Clean Python 3.13.7 virtual environment; exact package pins verified against `pip freeze --all`; `pip check` passed; PM4Py {result['pm4py_version']}.
- Full pytest suite: {counts['tests']} passed, zero failures/errors/skips (see `pytest.log` and `pytest.xml`).
- Seed 42, 200 artificial cases, {result['valid_event_rows']} clean events, {result['dfg_edges']} DFG edges, {result['variants']} variants.
- Point-in-time eligible prediction prefixes: {manifest['prediction_prefix_cases']}. Counts may differ from historical occurrence-only counts because reporting delay is now enforced.
- Two independent executions: all non-PNML artifacts byte-identical. Both PNML files parsed; raw PNML hashes recorded independently, byte-equal = {manifest['pnml_byte_equal']}. No claim of canonical PNML equivalence if bytes differ.
- Explicit predictor allowlist and adversarial P1/P2/P3 tests; no outcome or final deadline input; as-of deadline snapshots and observed dwell only.
- No trained predictive model, empirical FedEx results, authorized real-data processing, or Month-2 feasibility determination.

Technical checks passed for this source snapshot. Scientific gate closure remains the professor's decision. Budget/data-request decisions unchanged.
'''
        write_text(evidence/'verification_summary.md',summary)
        # Copy only named generated artifacts after every check passes.
        for name in ARTIFACTS:
            dest=ROOT/'synthetic_smoke_test'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(first/name,dest)
        target=ROOT/'verification'/'evidence';target.mkdir(exist_ok=True)
        for f in evidence.iterdir():shutil.copyfile(f,target/f.name)
        print('PASS: commit generated data, outputs and verification/evidence; then generate the pinned index.')
    except BaseException:
        print(f'VERIFICATION NOT PASSED; diagnostics retained at {tmp}',file=sys.stderr)
        raise
    else:shutil.rmtree(tmp)


if __name__=='__main__':run()
