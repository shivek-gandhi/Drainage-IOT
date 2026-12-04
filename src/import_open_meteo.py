"""Import an Open-Meteo single-location historical CSV, preserving provenance."""
import argparse, hashlib, json
from pathlib import Path
import pandas as pd
from src.data import ROOT, clean, events

def main():
    p=argparse.ArgumentParser(); p.add_argument('--raw',default='data/raw/khagaria_rainfall_2025.csv'); p.add_argument('--model',default='unconfirmed (not recorded in CSV)'); a=p.parse_args()
    path=Path(a.raw); meta=pd.read_csv(path,nrows=1).iloc[0].to_dict()
    if meta['utc_offset_seconds']!=0: raise ValueError('Expected GMT/UTC export')
    raw=pd.read_csv(path,skiprows=3); raw['station']='KHAGARIA_GRID_25.5_86.5'
    d=clean(raw,'time','station','rain (mm)','KHAGARIA_GRID_25.5_86.5','UTC'); e=events(d)
    e['storm_id']=e.storm_id.str.replace('OBS-','OM-',regex=False)
    e['source']='Open-Meteo historical gridded rainfall estimates; complete wet-day window'
    dest=ROOT/'data/processed'; dest.mkdir(parents=True,exist_ok=True)
    d.to_csv(dest/'observed_hourly.csv',index=False); e.to_csv(dest/'observed_storms.csv',index=False)
    manifest=dict(source='https://open-meteo.com/en/docs/historical-weather-api',provider='Open-Meteo',model=a.model,source_type='historical gridded estimates, not gauge observations',file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),grid=meta,timezone='UTC',units='mm per preceding hour',terms='CC BY 4.0; weather data by Open-Meteo.com; retain underlying model attribution once confirmed',coverage=[str(d.timestamp.min()),str(d.timestamp.max())],missing_hours=int(d.rain_mm.isna().sum()),events=int(e.storm_id.nunique()),rows=len(d),import_date_utc=pd.Timestamp.now(tz='UTC').isoformat())
    (ROOT/'data/observed_manifest.json').write_text(json.dumps(manifest,indent=2)); print(json.dumps(manifest,indent=2))
if __name__=='__main__': main()
