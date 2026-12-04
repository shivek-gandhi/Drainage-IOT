import argparse, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
SOURCE='https://nwdp.nwic.gov.in/en/dataset/rainfall-bihar-telemetry-hourlydata'

def demo_storms():
    rng=np.random.default_rng(2026); rows=[]
    for i in range(72):
        start=pd.Timestamp('2021-06-01')+pd.Timedelta(days=i*15)
        x=np.arange(24); peak=rng.uniform(15,100); center=rng.uniform(6,15); width=rng.uniform(1.5,4)
        rain=np.clip(peak*np.exp(-.5*((x-center)/width)**2)+rng.normal(0,3,24),0,120); rain[:2]=0; rain[-2:]=0
        for h,r in enumerate(rain): rows.append(dict(storm_id=f'SYN-{i:03}',timestamp=start+pd.Timedelta(hours=h),station_id='SYNTHETIC',rain_mm=round(r,3),source='synthetic demonstration rainfall'))
    return pd.DataFrame(rows)

def clean(raw,timestamp,station,rain,station_value,timezone,kind='incremental'):
    if kind!='incremental': raise ValueError('Convert cumulative rainfall with provider-documented reset rules before import.')
    d=raw[[timestamp,station,rain]].copy(); d.columns=['timestamp','station_id','rain_mm']; d=d[d.station_id.astype(str)==str(station_value)].copy()
    if d.empty: raise ValueError('Station not found')
    d['timestamp']=pd.to_datetime(d.timestamp,errors='coerce')
    d=d.dropna(subset=['timestamp']); d['timestamp']=d.timestamp.dt.tz_localize(timezone,ambiguous='NaT',nonexistent='NaT') if d.timestamp.dt.tz is None else d.timestamp.dt.tz_convert(timezone)
    d=d.dropna(subset=['timestamp'])
    if not (d.timestamp.dt.floor('h')==d.timestamp).all(): raise ValueError('Expected hourly-aligned local timestamps; inspect source interval/time zone')
    d['timestamp']=d.timestamp.dt.tz_convert('UTC')
    d['rain_mm']=pd.to_numeric(d.rain_mm,errors='coerce'); d.loc[(d.rain_mm<0)|(~np.isfinite(d.rain_mm)),'rain_mm']=np.nan
    duplicate_count=int(d.timestamp.duplicated(keep=False).sum()); d=d.drop_duplicates(['timestamp','rain_mm']); conflict=d.timestamp.duplicated(keep=False); d.loc[conflict,'rain_mm']=np.nan; d=d.drop_duplicates('timestamp').set_index('timestamp').sort_index().asfreq('h'); d['station_id']=str(station_value); d['quality_flag']=np.where(d.rain_mm.isna(),'missing_or_invalid','valid')
    d.attrs['duplicate_rows']=duplicate_count; return d.reset_index()

def events(cleaned):
    # Nonoverlapping 24h UTC windows; require full coverage, >=10 mm total.
    rows=[]
    for day,g in cleaned.groupby(cleaned.timestamp.dt.floor('D')):
        if len(g)==24 and g.rain_mm.notna().all() and g.rain_mm.sum()>=10:
            rows.append(g.assign(storm_id=day.strftime('OBS-%Y%m%d'),source='observed rainfall; complete wet-day window'))
    if len(rows)<20: raise ValueError(f'Only {len(rows)} complete wet-day windows; need >=20')
    return pd.concat(rows,ignore_index=True)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--raw',required=True); p.add_argument('--timestamp',required=True); p.add_argument('--station',required=True); p.add_argument('--rain',required=True); p.add_argument('--station-value',required=True); p.add_argument('--timezone',required=True); p.add_argument('--units',required=True,choices=['mm']); p.add_argument('--kind',required=True,choices=['incremental']); p.add_argument('--terms',required=True); a=p.parse_args()
    raw=pd.read_csv(a.raw,low_memory=False); d=clean(raw,a.timestamp,a.station,a.rain,a.station_value,a.timezone,a.kind); e=events(d); dest=ROOT/'data/processed'; d.to_csv(dest/'observed_hourly.csv',index=False); e.to_csv(dest/'observed_storms.csv',index=False)
    path=Path(a.raw); manifest=dict(source=SOURCE,provider='Bihar Water Department / NWDP',file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),station=a.station_value,timezone=a.timezone,stored_timezone='UTC',units=a.units,kind=a.kind,terms=a.terms,import_date_utc=pd.Timestamp.now(tz='UTC').isoformat(),coverage=[str(d.timestamp.min()),str(d.timestamp.max())],missing_hours=int(d.rain_mm.isna().sum()),events=e.storm_id.nunique()); (ROOT/'data/observed_manifest.json').write_text(json.dumps(manifest,indent=2)); print(manifest)
if __name__=='__main__': main()
