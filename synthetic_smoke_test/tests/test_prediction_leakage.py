"""Adversarial point-in-time tests of the actual exported predictor interface."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import pytest
from generate_synthetic_log import generate
from prediction_prefixes import build_prediction_prefixes, predictor_frame, PREDICTOR_COLUMNS, CONVENTIONAL_COLUMNS, STAGES

BASE=pd.Timestamp('2026-01-01T00:00:00Z')


def ts(minutes):
    return (BASE+pd.Timedelta(minutes=minutes)).isoformat()


def event(i, activity, occurrence, received, deadline='', published=''):
    return dict(case_id='SIM_CASE_TEST',event_id=f'E{i}',canonical_activity=activity,
        raw_event_code='SIM_'+activity.upper(),event_timestamp_utc=ts(occurrence),
        event_ingestion_timestamp_utc=ts(received),facility_id='HUB_A',corridor_id='CORRIDOR_X',
        deadline_snapshot_utc=deadline,deadline_snapshot_available_utc=published,
        service_deadline_utc=ts(900),completion_status='successful')


def fixture():
    return pd.DataFrame([event(0,'origin_arrival',0,1,ts(600),ts(1)),
        event(1,'origin_sort',10,12),event(2,'load',20,21),
        event(3,'linehaul_departure',30,32),event(4,'destination_arrival',60,62),
        event(5,'destination_sort',70,71,ts(900),ts(71)),event(6,'onward_handoff',80,81)])


def one(data,stage):
    rows=build_prediction_prefixes(data)
    row=rows.loc[rows.stage.eq(stage)].reset_index(drop=True)
    assert len(row)==1
    return row


@pytest.mark.parametrize('stage,cutoff,last,count,dwell',[('P1',12,10,2,10),('P2',32,30,4,30),('P3',62,60,5,60)])
def test_asof_oracle(stage,cutoff,last,count,dwell):
    data=fixture(); result=one(data,stage).iloc[0]
    assert result.prediction_timestamp_utc==ts(cutoff)
    assert result.current_activity==STAGES[stage]
    assert result.observed_events==count
    assert result.deadline_known==1
    assert result.deadline_slack_minutes==600-cutoff
    assert result.observed_dwell_minutes==dwell
    assert result.elapsed_minutes==cutoff
    assert result.last_event_age_minutes==cutoff-last
    assert result.exception_count==result.recovery_count==result.repeated_sort_count==0
    assert result.visible_event_ids=='|'.join(f'E{i}' for i in range(count))


@pytest.mark.parametrize('stage,cutoff',[('P1',12),('P2',32),('P3',62)])
def test_future_mutation_and_truncation(stage,cutoff):
    data=fixture(); baseline=one(data,stage)
    visible=data.loc[pd.to_datetime(data.event_ingestion_timestamp_utc).le(pd.Timestamp(ts(cutoff)))].copy()
    pd.testing.assert_frame_equal(baseline,one(visible,stage))
    poison=data.copy(); future=pd.to_datetime(poison.event_ingestion_timestamp_utc).gt(pd.Timestamp(ts(cutoff)))
    poison.loc[future,'canonical_activity']='terminal_failure'
    poison.loc[future,'raw_event_code']='SIM_TERMINAL_FAILURE'
    poison.loc[future,'facility_id']='FUTURE_FACILITY'
    poison.loc[future,'deadline_snapshot_utc']=ts(9999)
    poison.loc[future,'deadline_snapshot_available_utc']=ts(cutoff-1) # still unavailable via event receipt
    # Change retrospective information on ALL records, even those in the prefix.
    poison['completion_status']='failed';poison['service_deadline_utc']=ts(9999)
    for field in ['terminal_event_flag','outcome_observed_at_utc','generated_outcome','scenario','case_maturity_flag','retrospective_next_time','next_time','dwell_minutes','retrospective_dwell_minutes','actual_milestone','future_feature']:
        poison[field]='LEAK'
    pd.testing.assert_frame_equal(baseline,one(poison,stage))
    pd.testing.assert_frame_equal(predictor_frame(baseline),predictor_frame(one(poison,stage)))


@pytest.mark.parametrize('stage,cutoff',[('P1',12),('P2',32),('P3',62)])
def test_late_missing_and_future_events(stage,cutoff):
    data=fixture(); baseline=one(data,stage)
    late=event(20,'exception_recorded',cutoff-3,cutoff+1,ts(1000),ts(cutoff+1))
    missing=event(21,'recovery_recorded',cutoff-2,cutoff-1);missing['event_ingestion_timestamp_utc']=''
    invalid=event(22,'recovery_recorded',cutoff-2,cutoff-1);invalid['event_ingestion_timestamp_utc']='bad'
    future=event(23,'exception_recorded',cutoff+1,cutoff-1) # invalid, premature receipt
    same_id=dict(late,event_id='E0') # conflict that is not visible yet
    altered=pd.concat([pd.DataFrame([late,missing,invalid,future,same_id]),data],ignore_index=True)
    # Use the as-of relevant rows only for stage extraction; later observable
    # conflicting duplicates would correctly fail closed at later stages.
    later_anchors=set(STAGES.values())-{STAGES[stage]}
    altered=altered.loc[~(altered.canonical_activity.isin(later_anchors)&pd.to_datetime(altered.event_timestamp_utc,errors='coerce').gt(pd.Timestamp(ts(cutoff))))]
    pd.testing.assert_frame_equal(baseline,one(altered,stage))


@pytest.mark.parametrize('stage,cutoff',[('P1',12),('P2',32),('P3',62)])
def test_deadline_version_availability(stage,cutoff):
    data=fixture()
    revised=event(20,'exception_recorded',2,3,ts(750),ts(cutoff+1))
    altered=pd.concat([data,pd.DataFrame([revised])],ignore_index=True)
    assert one(altered,stage).deadline_slack_minutes.iloc[0]==600-cutoff
    altered.loc[altered.event_id.eq('E20'),'deadline_snapshot_available_utc']=ts(cutoff)
    assert one(altered,stage).deadline_slack_minutes.iloc[0]==750-cutoff
    altered['deadline_snapshot_available_utc']=''
    row=one(altered,stage).iloc[0]
    assert row.deadline_known==0 and pd.isna(row.deadline_slack_minutes)


def test_late_anchor_and_terminal_eligibility():
    data=fixture()
    data.loc[data.event_id.eq('E1'),'event_ingestion_timestamp_utc']=ts(40)
    assert set(build_prediction_prefixes(data).stage)=={'P2','P3'}
    terminal=event(21,'terminal_failure',5,6)
    assert build_prediction_prefixes(pd.concat([fixture(),pd.DataFrame([terminal])])).empty


def test_same_cutoff_included_and_known_signal_changes():
    data=fixture(); extra=event(20,'exception_recorded',11,12)
    a=one(data,'P1'); b=one(pd.concat([data,pd.DataFrame([extra])]),'P1')
    assert b.exception_count.iloc[0]==a.exception_count.iloc[0]+1
    assert b.observed_events.iloc[0]==a.observed_events.iloc[0]+1
    assert b.observed_dwell_minutes.iloc[0]==11


def test_conflicting_visible_duplicates_fail_closed():
    data=fixture(); duplicate=data.iloc[0].copy();duplicate['facility_id']='OTHER'
    with pytest.raises(ValueError,match='Conflicting observable'):
        build_prediction_prefixes(pd.concat([data,pd.DataFrame([duplicate])]))


def test_allowlists_are_exact_and_nested():
    p=build_prediction_prefixes(fixture());p['completion_status']='failed';p['future_feature']=100
    assert tuple(predictor_frame(p).columns)==PREDICTOR_COLUMNS
    assert tuple(predictor_frame(p,False).columns)==CONVENTIONAL_COLUMNS
    assert set(CONVENTIONAL_COLUMNS)<set(PREDICTOR_COLUMNS)
    with pytest.raises(ValueError,match='Missing as-of fields'):
        build_prediction_prefixes(fixture().drop(columns='deadline_snapshot_available_utc'))


def test_generated_revision_not_backfilled_into_predictors():
    events,truth=generate(42,20)
    cid=truth.loc[truth.scenario.eq('revised_deadline'),'case_id'].iloc[0]
    case=events.loc[events.case_id.eq(cid)]
    p=build_prediction_prefixes(case)
    assert set(p.stage)==set(STAGES)
    initial=pd.Timestamp(case.iloc[0].deadline_snapshot_utc)
    final=pd.Timestamp(case.iloc[0].service_deadline_utc)
    assert final-initial==pd.Timedelta(hours=2)
    for row in p.itertuples():
        assert row.deadline_slack_minutes==(initial-pd.Timestamp(row.prediction_timestamp_utc)).total_seconds()/60
