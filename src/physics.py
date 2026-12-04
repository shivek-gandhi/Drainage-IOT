from dataclasses import dataclass, replace
import numpy as np
import pandas as pd

@dataclass(frozen=True)
class Site:
    catchment_m2: float=1000
    ponding_m2: float=500
    runoff_C: float=.8
    drain_capacity: float=20
    crossing_capacity: float=30
    outlet_capacity: float=40
    blockage: float=.4
    pump_capacity: float=0
    def __post_init__(self):
        if not all(np.isfinite(list(vars(self).values()))) or min(self.catchment_m2,self.ponding_m2)<=0 or not 0<=self.runoff_C<=1 or not 0<=self.blockage<=1 or min(self.drain_capacity,self.crossing_capacity,self.outlet_capacity,self.pump_capacity)<0:
            raise ValueError('Invalid site parameters')

def step(storage,rain,s:Site,pump_on=False):
    if not np.isfinite([storage,rain]).all() or min(storage,rain)<0: raise ValueError('Invalid input')
    runoff=rain*s.catchment_m2*s.runoff_C/1000
    gravity=min(s.drain_capacity*(1-s.blockage),s.crossing_capacity,s.outlet_capacity)
    # Pump explicitly models a separate available discharge path, only if configured.
    out=min(storage+runoff,gravity+(s.pump_capacity if pump_on else 0))
    nxt=storage+runoff-out
    return dict(rain_mm_h=rain,inflow_m3=runoff,outflow_m3=out,storage_m3=nxt,depth_cm=100*nxt/s.ponding_m2,pump_on=pump_on,outlet_open=s.outlet_capacity>0)

def simulate(rains,s,initial_depth=0,recovery=0,pump_enabled=False):
    storage=initial_depth*s.ponding_m2/100; rows=[]; pump=False
    for i,rain in enumerate(list(rains)+[0.]*recovery):
        depth=100*storage/s.ponding_m2
        pump=pump_enabled and s.pump_capacity>0 and (depth>=15 or (pump and depth>=10))
        row=step(storage,float(rain),s,pump); storage=row['storage_m3']; rows.append(dict(hour=i,**row))
    return pd.DataFrame(rows)

def compare(rains,s,initial_depth=0,recovery=48):
    rains=list(rains)
    options={'Baseline':(s,False,'None'),'Cleaning':(replace(s,blockage=0),False,'Low'),'Crossing improvement':(replace(s,crossing_capacity=max(60,s.crossing_capacity)),False,'High'),'Outlet restoration':(replace(s,outlet_capacity=max(60,s.outlet_capacity)),False,'Medium'),'Drain enlargement':(replace(s,drain_capacity=s.drain_capacity*1.5),False,'High'),'Runoff reduction':(replace(s,runoff_C=s.runoff_C*.7),False,'Medium'),'Separate-outlet pump':(replace(s,pump_capacity=20),True,'Medium'),'Combined improvements':(replace(s,blockage=0,crossing_capacity=max(60,s.crossing_capacity),outlet_capacity=max(60,s.outlet_capacity),drain_capacity=s.drain_capacity*1.5),False,'High')}
    curves={}; rows=[]
    for name,(site,pump,effort) in options.items():
        d=simulate(rains,site,initial_depth,recovery,pump); curves[name]=d
        # First dry-period hour reaching zero, or censored at horizon.
        dry=d.iloc[len(rains):]; recovered=dry[dry.depth_cm<=1e-8]
        rows.append(dict(action=name,peak_cm=max(initial_depth,d.depth_cm.max()),hours_high=int((d.depth_cm>=15).sum()),end_storage_m3=d.storage_m3.iloc[-1],peak_storage_m3=d.storage_m3.max(),discharge_m3=d.outflow_m3.sum(),recovery_hours=(int(recovered.hour.iloc[0]-len(rains)+1) if len(recovered) else None),pump_hours=int(d.pump_on.sum()),effort=effort))
    m=pd.DataFrame(rows); m['peak_reduction_cm']=m.peak_cm.iloc[0]-m.peak_cm; m['hours_reduced']=m.hours_high.iloc[0]-m.hours_high
    m['effort_rank']=m.effort.map({'None':0,'Low':1,'Medium':2,'High':3})
    return m.sort_values(['peak_reduction_cm','hours_reduced','effort_rank'],ascending=[False,False,True]).drop(columns='effort_rank'),curves
