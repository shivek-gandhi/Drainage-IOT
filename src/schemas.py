from pydantic import BaseModel,ConfigDict,Field,model_validator
from typing import Literal
class Telemetry(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True,allow_inf_nan=False)
    device_id:str=Field(min_length=1,max_length=100)
    session_id:str=Field(min_length=1,max_length=100)
    seq:int=Field(ge=0)
    virtual_hour:int=Field(ge=0)
    sample_mode:Literal['accelerated']
    depth_cm:float|None=Field(ge=0,le=100)
    rain_mm_h:float=Field(ge=0,le=120)
    flow_m3_h:float=Field(ge=0,le=100)
    outlet_open:bool
    pump_on:bool
    sensor_ok:bool
    @model_validator(mode='after')
    def check(self):
        if self.seq!=self.virtual_hour: raise ValueError('seq and virtual_hour must match')
        if self.sensor_ok and self.depth_cm is None: raise ValueError('valid sensor needs depth')
        if not self.sensor_ok and self.pump_on: raise ValueError('pump must be off on fault')
        return self
