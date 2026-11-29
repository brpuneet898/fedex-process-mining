import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from generate_synthetic_log import generate, write
from validate_and_build_log import validate, partitions, prefix_checks


def test_repeatability():
    a,t=generate(42,200);b,u=generate(42,200)
    pd.testing.assert_frame_equal(a,b)
    pd.testing.assert_frame_equal(t,u)


def test_fixed_seed_differs():
    assert not generate(42,200)[0].equals(generate(43,200)[0])


def test_scenarios_present():
    _,truth=generate(42,200)
    assert truth.scenario.nunique()==10
    assert truth.scenario.value_counts().eq(20).all()


def test_injected_anomalies_and_cleaning():
    events,truth=generate(42,200)
    clean,audit=validate(events)
    assert audit['duplicate_event_id_rows']==20
    assert audit['missing_or_invalid_event_times']==20
    assert audit['unknown_codes']==20
    assert audit['censored_cases']==20
    assert audit['recovered_cases']==20
    assert len(clean)==len(events)-60


def test_rehandling_retained():
    cleaned,_=validate(generate(42,200)[0])
    assert sum((g.canonical_activity=='origin_sort').sum()>1 for _,g in cleaned.groupby('case_id'))==20


def test_partition_disjoint_and_chronological():
    cleaned,_=validate(generate(42,200)[0]); splits=partitions(cleaned)
    assert set(splits.values())=={'train','validation','test'}
    starts=cleaned.groupby('case_id').parsed_time.min().sort_values()
    sequence=[splits[cid] for cid in starts.index]
    assert sequence==sorted(sequence,key={'train':0,'validation':1,'test':2}.get)
    assert [sequence.count(s) for s in ['train','validation','test']]==[120,40,40]


def test_prefix_cutoffs():
    events,_=generate(42,200)
    results=prefix_checks(events)
    assert results['P1']==140 # 40 invalid P1 scans and 20 late anchors received after departure.
    assert results['P2']==180
    assert results['P3']==160


def test_incomplete_not_labelled_success():
    events,_=generate(42,200)
    censored=events[events.completion_status=='incomplete']
    assert not censored.terminal_event_flag.any()
    assert censored.case_id.nunique()==20


def test_recovery_not_failure():
    events,truth=generate(42,200)
    ids=set(truth.loc[truth.scenario=='recovered_exception','case_id'])
    recovered=events[events.case_id.isin(ids)]
    assert recovered.completion_status.eq('recovered_exception').all()
    assert recovered.recovery_flag.sum()==20


def test_file_manifest(tmp_path):
    import hashlib
    m=write(42,200,tmp_path)
    assert m['synthetic_only'] and m['cases']==200
    assert (tmp_path/'synthetic_ground_truth.csv').exists()
    assert hashlib.sha256((tmp_path/'synthetic_events.csv').read_bytes()).hexdigest()==m['event_sha256']


def test_pm4py_inductive_and_dfg(tmp_path):
    # Required dependency: no importorskip and no silent omission.
    import pm4py
    import xml.etree.ElementTree as ET
    from run_pm4py_smoke_test import main
    from prediction_prefixes import PREDICTOR_COLUMNS
    dat=tmp_path/'data';write(42,200,dat)
    out=tmp_path/'outputs';main(dat/'synthetic_events.csv',out)
    assert ET.parse(out/'synthetic_inductive_model.pnml').getroot().tag.endswith('pnml')
    assert (out/'smoke_test_results.md').is_file()
    assert pd.read_csv(out/'synthetic_dfg.csv').shape[0]==12
    features=pd.read_csv(out/'prediction_features.csv')
    index=pd.read_csv(out/'prediction_prefix_index.csv')
    assert tuple(features.columns)==PREDICTOR_COLUMNS
    assert len(features)==len(index)>0
    assert not index.duplicated(['case_id','stage']).any()
    assert index.groupby('case_id').partition.nunique().eq(1).all()
