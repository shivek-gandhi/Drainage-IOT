import argparse,json
from pathlib import Path
import joblib,numpy as np,pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error,mean_squared_error,r2_score,precision_recall_fscore_support,confusion_matrix
from src.physics import Site,simulate
from src.features import FEATURES,feature_row,physics_baseline
from src.data import demo_storms,ROOT

def make_examples(storms,variants=20):
    rng=np.random.default_rng(77); rows=[]
    storms=storms.copy(); storms['timestamp']=pd.to_datetime(storms.timestamp,utc=True)
    ids=storms.groupby('storm_id').timestamp.min().sort_values().index.tolist(); n=len(ids)
    if n<20: raise ValueError('Need at least 20 events')
    for i,sid in enumerate(ids):
        split='train' if i<int(.7*n) else 'validation' if i<int(.85*n) else 'test'
        g=storms[storms.storm_id==sid].sort_values('timestamp'); rains=g.rain_mm.to_numpy();
        for j in range(variants):
            s=Site(rng.uniform(500,2000),rng.uniform(200,1000),rng.uniform(.3,.9),rng.uniform(10,80),rng.uniform(5,80),0 if j%5==0 else rng.uniform(5,80),rng.uniform(0,.8),20 if j%7==0 else 0)
            # Profiles independently sampled for each storm; held-out profiles never expanded in train.
            d=simulate(rains,s,initial_depth=rng.uniform(0,4),pump_enabled=s.pump_capacity>0)
            history=[]
            for h,r in d.iterrows():
                depth=float(r.depth_cm+rng.normal(0,.35)); rain=float(r.rain_mm_h+rng.normal(0,.7)); flow=float(r.outflow_m3+rng.normal(0,.4)); ok=0<=r.depth_cm<=100 and r.rain_mm_h<=120 and r.outflow_m3<=100
                history.append(dict(virtual_hour=h,depth_cm=float(np.clip(depth,0,100)),rain_mm_h=float(np.clip(rain,0,120)),flow_m3_h=float(np.clip(flow,0,100)),outlet_open=bool(r.outlet_open),pump_on=bool(r.pump_on),sensor_ok=bool(ok)))
                if h>=2 and h<len(d)-1 and all(x['sensor_ok'] for x in history[-3:]):
                    rows.append(dict(**feature_row(history,s),target_depth_t1=float(d.depth_cm.iloc[h+1]),storm_id=sid,scenario_id=f'{sid}-{j}',scenario_type='closed outlet' if s.outlet_capacity==0 else 'pump enabled' if s.pump_capacity else 'gravity drainage',timestamp=str(g.timestamp.iloc[h]),split=split))
    return pd.DataFrame(rows)

def scores(y,p):
    y=np.asarray(y); p=np.maximum(0,np.asarray(p)); a,b,c,_=precision_recall_fscore_support(y>=15,p>=15,average='binary',zero_division=0)
    return dict(MAE_cm=float(mean_absolute_error(y,p)),RMSE_cm=float(np.sqrt(mean_squared_error(y,p))),R2=float(r2_score(y,p)),precision=float(a),recall=float(b),F1=float(c),confusion_matrix=confusion_matrix(y>=15,p>=15,labels=[False,True]).tolist())

def pipe(est,scale=False):
    return Pipeline([('features',ColumnTransformer([('numeric',StandardScaler() if scale else 'passthrough',FEATURES)],remainder='drop')),('model',est)])

def train(storms,source):
    d=make_examples(storms); d.to_csv(ROOT/'data/synthetic/training_examples.csv.gz',index=False,compression='gzip'); t,v,q=[d[d.split==s].copy() for s in ['train','validation','test']]; y='target_depth_t1'
    ridge=pipe(Ridge(alpha=10),True).fit(t[FEATURES],t[y]); candidates=[]
    for depth,leaf in [(10,3),(18,2),(None,4)]:
        rf=pipe(RandomForestRegressor(n_estimators=80,max_depth=depth,min_samples_leaf=leaf,random_state=42,n_jobs=2)).fit(t[FEATURES],t[y]); candidates.append((scores(v[y],rf.predict(v[FEATURES]))['MAE_cm'],rf,depth,leaf))
    _,rf,depth,leaf=min(candidates,key=lambda a:a[0]); estimators={'Persistence':lambda x:x.depth_t,'Physics persistence':physics_baseline,'Ridge':lambda x:ridge.predict(x[FEATURES]),'Random Forest':lambda x:rf.predict(x[FEATURES])}
    val={k:scores(v[y],f(v)) for k,f in estimators.items()}; metrics={k:scores(q[y],f(q)) for k,f in estimators.items()}; best=min(val,key=lambda k:val[k]['MAE_cm']); chosen='Random Forest' if val['Random Forest']['MAE_cm']<=val['Ridge']['MAE_cm'] else 'Ridge'; model=rf if chosen=='Random Forest' else ridge
    for k,f in estimators.items(): q[k]=np.maximum(0,f(q));
    q.to_csv(ROOT/'models/test_predictions.csv',index=False); joblib.dump(model,ROOT/'models/model.joblib',compress=3)
    meta=dict(version='1.0',model=chosen,validation_best_including_baselines=best,source=source,labels='synthetic water-balance labels; not field validated',features=FEATURES,units=dict(depth='cm',rain='mm/h',flow='m3/h',area='m2'),ranges={c:[float(t[c].min()),float(t[c].max())] for c in FEATURES},split={s:{'rows':len(g),'storms':int(g.storm_id.nunique())} for s,g in [('train',t),('validation',v),('test',q)]},rf_parameters=dict(max_depth=depth,min_samples_leaf=leaf,n_estimators=80),threshold_cm=15)
    scenario={k:scores(g[y],g[chosen]) for k,g in q.groupby('scenario_type')}; out=dict(test=metrics,validation=val,by_scenario=scenario); (ROOT/'models/metadata.json').write_text(json.dumps(meta,indent=2)); (ROOT/'models/metrics.json').write_text(json.dumps(out,indent=2)); print(json.dumps({'meta':meta,'test':metrics},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--storms'); a=p.parse_args(); storms=pd.read_csv(a.storms) if a.storms else demo_storms(); source='; '.join(storms.source.astype(str).unique())+'; synthetic depth labels' if a.storms else 'synthetic demonstration rainfall and depth labels'; train(storms,source)
