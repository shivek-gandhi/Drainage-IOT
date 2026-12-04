import numpy as np
import pandas as pd
FEATURES=['rain_t','rain_roll3','depth_t','depth_change','flow_t','outlet_open','catchment_m2','ponding_m2','runoff_C','drain_capacity','crossing_capacity','pump_on']
def feature_row(history,site):
    if len(history)<3: raise ValueError('Need three consecutive virtual hours')
    a,b,c=history[-3:]
    if not all(x.get('sensor_ok',True) for x in (a,b,c)): raise ValueError('Invalid sensor reading in history')
    if all('virtual_hour' in x for x in (a,b,c)) and [a['virtual_hour']+1,a['virtual_hour']+2]!=[b['virtual_hour'],c['virtual_hour']]: raise ValueError('Nonconsecutive virtual hours')
    f=dict(rain_t=c['rain_mm_h'],rain_roll3=sum(x['rain_mm_h'] for x in (a,b,c)),depth_t=c['depth_cm'],depth_change=c['depth_cm']-b['depth_cm'],flow_t=c['flow_m3_h'],outlet_open=int(c['outlet_open']),catchment_m2=site.catchment_m2,ponding_m2=site.ponding_m2,runoff_C=site.runoff_C,drain_capacity=site.drain_capacity,crossing_capacity=site.crossing_capacity,pump_on=int(c['pump_on']))
    if not np.isfinite(list(f.values())).all(): raise ValueError('Nonfinite feature')
    return f

def physics_baseline(frame):
    storage=frame.depth_t*frame.ponding_m2/100
    runoff=frame.rain_t*frame.catchment_m2*frame.runoff_C/1000
    flow=np.where(frame.outlet_open.astype(bool) | frame.pump_on.astype(bool), frame.flow_t,0)
    return np.maximum(0,storage+runoff-flow)*100/frame.ponding_m2
