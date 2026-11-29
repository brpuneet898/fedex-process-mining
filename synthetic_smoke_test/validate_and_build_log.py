"""Retrospective descriptive audit and a separate point-in-time predictor export."""
import json
from pathlib import Path
import pandas as pd
from prediction_prefixes import build_prediction_prefixes, predictor_frame, METADATA_COLUMNS, STAGES

P1='origin_sort';P2='linehaul_departure';P3='destination_arrival'


def validate(events):
    x=events.copy()
    if not x.case_id.astype(str).str.startswith('SIM_CASE_').all():
        raise ValueError('Synthetic case IDs only; no operational data')
    x['parsed_time']=pd.to_datetime(x['event_timestamp_utc'],utc=True,errors='coerce',format='mixed')
    x['parsed_ingestion']=pd.to_datetime(x['event_ingestion_timestamp_utc'],utc=True,errors='coerce',format='mixed')
    x['duplicate_id']=x.duplicated(['case_id','event_id'],keep='first')
    x['mapped']=x.raw_event_code.eq('SIM_'+x.canonical_activity.str.upper())
    audit={'raw_rows':len(x),'distinct_cases':int(x.case_id.nunique()),'duplicate_event_id_rows':int(x.duplicate_id.sum()),'missing_or_invalid_event_times':int(x.parsed_time.isna().sum()),'unknown_codes':int((~x.mapped).sum()),'censored_cases':int(x.loc[x.completion_status.eq('incomplete'),'case_id'].nunique()),'recovered_cases':int(x.loc[x.completion_status.eq('recovered_exception'),'case_id'].nunique())}
    cleaned=x.loc[(~x.duplicate_id)&x.parsed_time.notna()&x.mapped].copy()
    cleaned=cleaned.sort_values(['case_id','parsed_time','event_id'],kind='stable')
    # Full-trace descriptions ONLY. Never pass this table to a predictor.
    cleaned['retrospective_next_time']=cleaned.groupby('case_id').parsed_time.shift(-1)
    cleaned['retrospective_dwell_minutes']=(cleaned.retrospective_next_time-cleaned.parsed_time).dt.total_seconds()/60
    assert cleaned.retrospective_dwell_minutes.dropna().ge(0).all()
    return cleaned,audit


def partitions(cleaned):
    starts=cleaned.groupby('case_id').parsed_time.min().sort_values(kind='stable')
    n=len(starts);assert n>=20
    names=['train']*int(n*.6)+['validation']*(int(n*.8)-int(n*.6))+['test']*(n-int(n*.8))
    return dict(zip(starts.index,names))


def prefix_checks(events):
    prefixes=build_prediction_prefixes(events)
    return {s:int(prefixes.stage.eq(s).sum()) for s in STAGES}


def run(input_path='data/synthetic_events.csv',output='outputs'):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    events=pd.read_csv(input_path,keep_default_na=False)
    cleaned,audit=validate(events)
    assignment=partitions(cleaned)
    audit['split_case_counts']={s:list(assignment.values()).count(s) for s in ['train','validation','test']}
    prefixes=build_prediction_prefixes(events) # RAW records, not retrospective table
    audit['prediction_prefix_cases']={s:int(prefixes.stage.eq(s).sum()) for s in STAGES}
    audit['prediction_clock']='anchor ingestion time; occurrence AND ingestion <= cutoff'
    audit['clean_rows']=len(cleaned)
    audit['synthetic_only']=True
    index=prefixes.loc[:,list(METADATA_COLUMNS)].copy()
    index['partition']=index.case_id.map(assignment)
    index.to_csv(output/'prediction_prefix_index.csv',index=False,lineterminator='\n')
    predictor_frame(prefixes).to_csv(output/'prediction_features.csv',index=False,lineterminator='\n')
    cleaned[['case_id','event_id','canonical_activity','parsed_time','facility_id','retrospective_dwell_minutes']].rename(columns={'parsed_time':'time:timestamp','canonical_activity':'concept:name','case_id':'case:concept:name'}).to_csv(output/'clean_synthetic_events.csv',index=False,lineterminator='\n')
    (output/'validation_summary.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8',newline='\n')
    return cleaned,audit


if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--input',default='data/synthetic_events.csv');a.add_argument('--out',default='outputs');v=a.parse_args();print(json.dumps(run(v.input,v.out)[1],indent=2))
