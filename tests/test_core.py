import json,sqlite3
from dataclasses import replace
import numpy as np,pandas as pd,pytest
from src.physics import Site,step,simulate,compare
from src.data import clean,demo_storms,ROOT,events
from src.features import FEATURES,feature_row
from src.collector import connect,ingest,read_rows
from src.inference import load,predict
from src.reporting import report_pdf

def sample():return [json.loads(x) for x in (ROOT/'examples/sample_telemetry.jsonl').read_text().splitlines()]
def test_worked_example():assert step(0,50,Site())['depth_cm']==pytest.approx(5.6)
def test_zero_rain():assert step(0,0,Site())['storage_m3']==0
def test_closed_outlet():assert step(0,50,replace(Site(),outlet_capacity=0))['storage_m3']==40
@pytest.mark.parametrize('rain',[0,5,50,120])
def test_mass_balance(rain):
    d=step(17,rain,Site());assert d['storage_m3']>=0;assert d['storage_m3']==pytest.approx(17+d['inflow_m3']-d['outflow_m3'])
def test_cleaning():
    s=Site();a=simulate([50]*8,s);b=simulate([50]*8,replace(s,blockage=0));assert (b.depth_cm<=a.depth_cm).all()
def test_outlet_bottleneck():
    s=replace(Site(),outlet_capacity=0);m,_=compare([50]*8,s);m=m.set_index('action');assert m.loc['Cleaning','peak_reduction_cm']==0;assert m.loc['Outlet restoration','peak_reduction_cm']>0
    assert m.loc['Baseline','recovery_hours']!=m.loc['Baseline','recovery_hours']
def test_data_quality():
    r=pd.DataFrame({'t':['2021-01-01 00:00','2021-01-01 02:00','2021-01-01 02:00','2021-01-01 03:00'],'s':['A']*4,'r':[3,2,4,-1]});d=clean(r,'t','s','r','A','Asia/Kolkata');assert d.rain_mm.isna().sum()==3
    assert d.rain_mm.iloc[0]==3

def test_events():
    d=demo_storms();d['timestamp']=pd.to_datetime(d.timestamp,utc=True); assert events(d).storm_id.nunique()>=20

def test_telemetry(tmp_path):
    p=tmp_path/'db.sqlite';c=connect(p);r=sample()[0];assert ingest(c,json.dumps(r),'offline');assert not ingest(c,json.dumps(r),'offline');assert not ingest(c,json.dumps(dict(r,seq=1,virtual_hour=1,depth_cm=101)),'offline');assert len(read_rows(p))==1;assert c.execute('select count(*) from rejected').fetchone()[0]==2

def test_fault_and_gap():
    rows=sample();model,meta=load();r=rows[:3];r[-1]=dict(r[-1],sensor_ok=False,depth_cm=None); 
    with pytest.raises(ValueError):predict(r,Site(),model,meta)
    with pytest.raises(ValueError):predict([rows[0],rows[2],rows[3]],Site(),model,meta)

def test_live_stale():
    from datetime import datetime,timezone
    model,meta=load();rows=[dict(r,origin='mqtt',received_at_utc='2000-01-01T00:00:00+00:00') for r in sample()]
    with pytest.raises(ValueError,match='Stale'):predict(rows,Site(),model,meta,live=True)

def test_model_inference():
    model,meta=load();r=predict(sample(),Site(),model,meta);assert r['depth_cm']>=0;assert list(r['features'])==FEATURES

def test_split_and_features():
    d=pd.read_csv(ROOT/'data/synthetic/training_examples.csv.gz');assert d.groupby('storm_id').split.nunique().max()==1
    assert pd.to_datetime(d[d.split=='train'].timestamp,utc=True).max()<pd.to_datetime(d[d.split=='test'].timestamp,utc=True).min()
    assert 'target_depth_t1' not in FEATURES and 'blockage' not in FEATURES

def test_pdf():
    m,_=compare([50]*6,Site());assert report_pdf(m,'synthetic',Site()).startswith(b'%PDF')

def test_physics_replay_predictions():
    from src.inference import replay_predictions
    model,meta=load();d=simulate([20]*6,Site());r=replay_predictions(d,Site(),model,meta)
    assert r.predicted_depth_cm.iloc[:2].isna().all()
    assert r.predicted_depth_cm.iloc[2:].notna().all()
    assert r.hour.iloc[2]==3
