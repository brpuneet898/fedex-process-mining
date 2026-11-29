"""Point-in-time feature boundary for the fictional Month-1 smoke test only.

Occurrence and ingestion are distinct. Event receipt is the prediction clock.
No retrospective cleaning/dwell, truth table, case outcome or final deadline is
an input. Explicit snapshot versions are the only source of deadline features.
"""
import pandas as pd

STAGES = {'P1':'origin_sort','P2':'linehaul_departure','P3':'destination_arrival'}
LATER = {'P1':{'linehaul_departure','destination_arrival','destination_sort'},
         'P2':{'destination_arrival','destination_sort'}, 'P3':set()}
TERMINAL = {'onward_handoff','terminal_failure'}
ACTIVITIES = set(STAGES.values()) | TERMINAL | {'origin_arrival','load','destination_sort','exception_recorded','recovery_recorded'}
RAW_COLUMNS = ('case_id','event_id','raw_event_code','canonical_activity',
               'event_timestamp_utc','event_ingestion_timestamp_utc','facility_id','corridor_id',
               'deadline_snapshot_utc','deadline_snapshot_available_utc')
CONVENTIONAL_COLUMNS = ('current_facility','corridor_id','deadline_known','deadline_slack_minutes')
PROCESS_COLUMNS = ('current_activity','observed_events','elapsed_minutes','observed_dwell_minutes',
                   'last_event_age_minutes','repeated_sort_count','exception_count','recovery_count')
PREDICTOR_COLUMNS = CONVENTIONAL_COLUMNS + PROCESS_COLUMNS
METADATA_COLUMNS = ('case_id','stage','prediction_timestamp_utc','anchor_event_id','visible_event_ids')


def _time(values):
    return pd.to_datetime(values,utc=True,errors='coerce',format='mixed')


def prepare(events):
    """Project to an explicit input schema before looking at any rows."""
    missing=set(RAW_COLUMNS)-set(events.columns)
    if missing:
        raise ValueError(f'Missing as-of fields: {sorted(missing)}; regenerate synthetic log')
    x=events.loc[:,list(RAW_COLUMNS)].copy()
    if not x.case_id.astype(str).str.startswith('SIM_CASE_').all():
        raise ValueError('Synthetic case IDs only; do not supply operational data')
    x['occ']=_time(x.event_timestamp_utc)
    x['seen']=_time(x.event_ingestion_timestamp_utc)
    x['deadline']=_time(x.deadline_snapshot_utc)
    x['deadline_seen']=_time(x.deadline_snapshot_available_utc)
    valid=(x.occ.notna() & x.seen.notna() & x.seen.ge(x.occ)
           & x.event_id.notna() & x.event_id.astype(str).ne('')
           & x.canonical_activity.isin(ACTIVITIES)
           & x.raw_event_code.eq('SIM_'+x.canonical_activity.str.upper()))
    return x.loc[valid].copy()


def visible_events(case, cutoff):
    """Filter by both clocks BEFORE duplicate handling and feature computation."""
    x=case.loc[case.occ.le(cutoff)&case.seen.le(cutoff)].copy()
    # Conflicting duplicate IDs are not silently resolved. Exact projected copies
    # are safe to collapse; post-cutoff records cannot affect this decision.
    x=x.drop_duplicates(subset=list(RAW_COLUMNS))
    if x.event_id.duplicated().any():
        raise ValueError('Conflicting observable event IDs; quarantine before prediction')
    return x.sort_values(['occ','event_id'],kind='stable')


def known_deadline(prefix, cutoff):
    versions=prefix.loc[prefix.deadline.notna() & prefix.deadline_seen.notna()
                        & prefix.deadline_seen.le(cutoff)]
    if versions.empty:
        return pd.NaT
    latest=versions.loc[versions.deadline_seen.eq(versions.deadline_seen.max()),'deadline']
    if latest.nunique()!=1:
        raise ValueError('Conflicting deadline versions at same availability time')
    return latest.iloc[0]


def build_prediction_prefixes(events):
    """One row per eligible stage and case; no supervised labels are attached.

    Stage cutoffs: earliest receipt of a valid stage anchor. Reject if a later
    process stage or terminal event is already observable at that instant.
    Equal-clock records are treated as simultaneously observable. P1 is a toy
    origin-sort proxy; no planned departure field exists, so real P1 eligibility
    before scheduled departure is not established by this smoke test.
    """
    rows=[]
    for cid,case in prepare(events).groupby('case_id',sort=True):
        for stage,activity in STAGES.items():
            anchors=case.loc[case.canonical_activity.eq(activity)].sort_values(['seen','occ','event_id'],kind='stable')
            if anchors.empty:
                continue
            anchor=anchors.iloc[0]
            cutoff=anchor.seen
            prefix=visible_events(case,cutoff)
            acts=prefix.canonical_activity
            if acts.isin(LATER[stage]|TERMINAL).any():
                continue
            deadline=known_deadline(prefix,cutoff)
            first,last=prefix.iloc[0],prefix.iloc[-1]
            dwell=prefix.occ.diff().dt.total_seconds().div(60).dropna().sum()
            rows.append(dict(case_id=cid,stage=stage,prediction_timestamp_utc=cutoff.isoformat(),
                anchor_event_id=anchor.event_id,visible_event_ids='|'.join(prefix.event_id.astype(str)),
                current_facility=last.facility_id,corridor_id=last.corridor_id,
                deadline_known=int(pd.notna(deadline)),deadline_slack_minutes=(deadline-cutoff).total_seconds()/60 if pd.notna(deadline) else float('nan'),
                current_activity=last.canonical_activity,observed_events=len(prefix),
                elapsed_minutes=(cutoff-first.occ).total_seconds()/60,
                observed_dwell_minutes=float(dwell),last_event_age_minutes=(cutoff-last.occ).total_seconds()/60,
                repeated_sort_count=max(0,int(acts.eq('origin_sort').sum())-1),
                exception_count=int(acts.eq('exception_recorded').sum()),recovery_count=int(acts.eq('recovery_recorded').sum())))
    return pd.DataFrame(rows,columns=list(METADATA_COLUMNS+PREDICTOR_COLUMNS))


def predictor_frame(prefixes, process_aware=True):
    """The only supported feature-matrix interface; IDs and cutoff are metadata."""
    columns=PREDICTOR_COLUMNS if process_aware else CONVENTIONAL_COLUMNS
    return prefixes.loc[:,list(columns)].copy()
