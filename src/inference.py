import json
from datetime import datetime,timezone
import pandas as pd,joblib
from src.data import ROOT
from src.features import feature_row,FEATURES
from src.schemas import Telemetry

def load():
    meta=json.loads((ROOT/'models/metadata.json').read_text()); return joblib.load(ROOT/'models/model.joblib'),meta

def predict(history,site,model,meta,live=False):
    if len(history)<3: raise ValueError('Waiting for three virtual samples')
    recent=history[-3:]; identities={(x['device_id'],x['session_id']) for x in recent}
    if len(identities)!=1: raise ValueError('Mixed sessions')
    if live:
        if any(x.get('origin')!='mqtt' for x in recent): raise ValueError('Not MQTT telemetry')
        age=(datetime.now(timezone.utc)-datetime.fromisoformat(recent[-1]['received_at_utc'])).total_seconds()
        if not 0<=age<=20: raise ValueError('Stale data; start simulator')
    fields=Telemetry.model_fields; valid=[Telemetry.model_validate({k:v for k,v in x.items() if k in fields}).model_dump() for x in recent]; f=feature_row(valid,site)
    out=[k for k,v in f.items() if not meta['ranges'][k][0]-1e-8<=v<=meta['ranges'][k][1]+1e-8]
    y=max(0,float(model.predict(pd.DataFrame([f],columns=FEATURES))[0])); return {'depth_cm':y,'risk':'HIGH' if y>=15 else 'LOW' if y<10 else 'WATCH','out_of_range':out,'version':meta['version'],'features':f}


def replay_predictions(trajectory,site,model,meta):
    """Replay physics-generated signals; do not feed latent future target to model."""
    history=[]; out=[]
    for _,r in trajectory.iterrows():
        h=int(r.hour); valid=0<=r.depth_cm<=100 and 0<=r.rain_mm_h<=120 and 0<=r.outflow_m3<=100
        history.append(dict(device_id='physics-replay',session_id='replay',seq=h,virtual_hour=h,sample_mode='accelerated',depth_cm=float(r.depth_cm) if valid else None,rain_mm_h=float(min(120,r.rain_mm_h)),flow_m3_h=float(min(100,r.outflow_m3)),outlet_open=bool(r.outlet_open),pump_on=bool(r.pump_on) if valid else False,sensor_ok=bool(valid)))
        try:
            p=predict(history,site,model,meta); out.append(dict(hour=h+1,predicted_depth_cm=p['depth_cm'],risk=p['risk'],range_warning=','.join(p['out_of_range'])))
        except ValueError:
            out.append(dict(hour=h+1,predicted_depth_cm=None,risk='unavailable',range_warning='warm-up or sensor range'))
    return pd.DataFrame(out)
