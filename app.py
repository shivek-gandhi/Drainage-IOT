import json
import pandas as pd
import streamlit as st
import plotly.express as px
from src.data import ROOT,clean,events
from src.physics import Site,simulate,compare
from src.collector import read_rows
from src.inference import load,predict,replay_predictions
from src.reporting import report_pdf
st.set_page_config(page_title='DrainSmart',page_icon='💧',layout='wide')
st.title('DrainSmart'); st.caption('ECE / Industrial IoT / machine learning • virtual drainage laboratory')
st.warning('Academic simulation. Depth, discharge and blockage are simulated or virtual sensor values, not field observations.')
page=st.sidebar.radio('Workspace',['Overview','Live IoT','Historical analytics','Virtual simulator','Intervention comparison','ML evaluation / reports'])
with st.sidebar.expander('Virtual site profile',expanded=False):
    s=Site(catchment_m2=st.number_input('Catchment m²',500,2000,1000),ponding_m2=st.number_input('Ponding m²',200,1000,500),runoff_C=st.slider('Runoff coefficient',.3,.9,.8),drain_capacity=st.slider('Drain m³/h',10,80,20),crossing_capacity=st.slider('Crossing m³/h',0,80,30),outlet_capacity=st.slider('Outlet m³/h',0,80,40),blockage=st.slider('Blockage fraction',0.,.8,.4))
try: model,meta=load()
except Exception as e: model=None;meta={};st.error(f'Model unavailable: {e}. Run python -m src.train.')
path=ROOT/'data/processed/observed_storms.csv'; observed=path.exists(); source_file=path if observed else ROOT/'examples/synthetic_storms.csv'; storms=pd.read_csv(source_file);source=str(storms.source.iloc[0]);st.sidebar.caption('Rain source: '+source)
if page=='Overview':
    st.subheader('System architecture');st.markdown('**Rainfall → water-balance simulation → training examples → ML model**\n\n**Wokwi sensors → MQTT → SQLite → ML inference → early warning**')
    c=st.columns(3);c[0].metric('Rainfall windows',storms.storm_id.nunique());c[1].metric('Model',meta.get('model','Unavailable'));c[2].metric('High-risk threshold','15 cm')
    st.write('Use Live IoT for hardware data or offline telemetry. Use Virtual simulator to replay rainfall and Intervention comparison to evaluate drainage improvements.')
    st.info('Model training source: '+meta.get('source','Unavailable'))
    g=storms[storms.storm_id==storms.storm_id.iloc[0]];st.plotly_chart(px.line(g,x='timestamp',y='rain_mm',title='Example rainfall window'),use_container_width=True)
if page=='Live IoT':
    mode=st.radio('Telemetry source',['Bundled example (offline)','SQLite serial replay (offline)','MQTT collector (live)']);st.button('Refresh readings')
    if mode.startswith('Bundled'): rows=[json.loads(x) for x in (ROOT/'examples/sample_telemetry.jsonl').read_text().splitlines()]
    else: rows=[r for r in read_rows() if r['origin']==('mqtt' if mode.startswith('MQTT') else 'offline')]
    if not rows: st.info('No messages. Start collector or import serial JSONL.');st.stop()
    sessions=sorted({(r['device_id'],r['session_id']) for r in rows}); session=st.selectbox('Device/session',sessions);hist=sorted([r for r in rows if (r['device_id'],r['session_id'])==session],key=lambda r:r['seq']);r=hist[-1]; c=st.columns(3);c[0].metric('Depth cm',r['depth_cm']);c[1].metric('Rain mm/h',r['rain_mm_h']);c[2].metric('Flow m³/h',r['flow_m3_h']);st.write('Sensor valid:',r['sensor_ok'],'Outlet open:',r['outlet_open'],'Virtual pump:',r['pump_on']);st.caption('Last received: '+r.get('received_at_utc','offline example; no real receipt timestamp'))
    st.plotly_chart(px.line(pd.DataFrame(hist),x='virtual_hour',y=['depth_cm','rain_mm_h','flow_m3_h'],title='Virtual-hour signals (different units)'),use_container_width=True)
    if model:
        try:
            p=predict(hist,s,model,meta,live=mode.startswith('MQTT'));st.metric('Next-hour estimated depth',f"{p['depth_cm']:.2f} cm");st.write('Risk:',p['risk'],'• Model:',p['version']);
            if p['out_of_range']:st.warning('Outside training range: '+', '.join(p['out_of_range'])+'. Do not rely on this estimate for risk decisions.')
            st.caption('Advisory only. Low discharge and high water can have several causes; inspect drain, crossing and outlet.')
        except ValueError as e:st.warning(str(e))
    st.dataframe(pd.DataFrame(hist),use_container_width=True)
if page=='Historical analytics':
    st.subheader('Rainfall source and quality');st.write(source);st.dataframe(storms.head(30)); st.plotly_chart(px.histogram(storms,x='rain_mm',nbins=30,title='Hourly rainfall distribution'),use_container_width=True)
    if observed:
        h=pd.read_csv(ROOT/'data/processed/observed_hourly.csv');st.metric('Missing or invalid hours',int(h.rain_mm.isna().sum())); h['month']=pd.to_datetime(h.timestamp,utc=True).dt.strftime('%Y-%m');st.plotly_chart(px.bar(h.groupby('month').rain_mm.sum(min_count=1).reset_index(),x='month',y='rain_mm',title='Monthly rainfall totals (may be partial)'),use_container_width=True)
    upload=st.file_uploader('Inspect a raw rainfall CSV',type='csv')
    if upload:
        try:
            d=pd.read_csv(upload);st.dataframe(d.head(30));st.write('Rows',len(d),'Missing cells',d.isna().sum().to_dict());st.info('Use documented CLI import to map columns, station, time zone and units before model training.')
        except Exception as e:st.error(str(e))
if page in ['Virtual simulator','Intervention comparison','ML evaluation / reports']:
    sid=st.selectbox('Rainfall window',storms.storm_id.unique());g=storms[storms.storm_id==sid].sort_values('timestamp');rains=g.rain_mm.to_list();initial=st.number_input('Initial depth (cm)',0.,100.,0.);m,curves=compare(rains,s,initial)
    if page=='Virtual simulator':
        st.plotly_chart(px.line(curves['Baseline'],x='hour',y='depth_cm',title='Baseline depth + 48-hour dry recovery'),use_container_width=True)
        if model:
            rp=replay_predictions(curves['Baseline'],s,model,meta); joined=curves['Baseline'][['hour','depth_cm']].merge(rp,on='hour',how='left');st.plotly_chart(px.line(joined,x='hour',y=['depth_cm','predicted_depth_cm'],title='Replay: simulated depth and causal next-hour prediction'),use_container_width=True);st.caption('Predictions use only current/past replay-generated sensors; gaps indicate warm-up or out-of-sensor-range.');st.dataframe(rp,use_container_width=True)
        st.plotly_chart(px.line(curves['Baseline'],x='hour',y=['inflow_m3','outflow_m3'],title='Hourly water balance'),use_container_width=True);st.dataframe(curves['Baseline']);st.download_button('Download trajectory CSV',curves['Baseline'].to_csv(index=False),'trajectory.csv','text/csv')
    if page=='Intervention comparison':
        selected=st.multiselect('Compare actions',list(curves),default=['Baseline','Cleaning','Outlet restoration']);d=pd.concat([curves[k].assign(action=k) for k in selected]) if selected else pd.DataFrame();
        if len(d):st.plotly_chart(px.line(d,x='hour',y='depth_cm',color='action',title='Same rainfall, same initial depth'),use_container_width=True)
        st.dataframe(m,use_container_width=True);best=m[(m.action!='Baseline')&(m.peak_reduction_cm>0)];st.write('Best simulated peak-depth reduction: '+(best.iloc[0].action if len(best) else 'No positive peak benefit'));st.caption('Recovery blank = not recovered within 48 dry hours. Effort qualitative; no rupee estimates. Pump assumes independent outlet.')
    if page=='ML evaluation / reports':
        if meta:
            metrics=json.loads((ROOT/'models/metrics.json').read_text());
            if sum(metrics['test'][meta['model']]['confusion_matrix'][1])==0: st.warning('No high-risk target examples in held-out data. Recall and F1 cannot establish high-risk detection performance; zeros in the metrics table are placeholders from zero_division=0.');
            st.write('Training source:',meta['source']);st.write('Validation winner including baselines:',meta['validation_best_including_baselines']);st.dataframe(pd.DataFrame(metrics['test']).T);st.json(meta['split']);st.json(metrics['by_scenario']);q=pd.read_csv(ROOT/'models/test_predictions.csv');st.plotly_chart(px.scatter(q.sample(min(1500,len(q)),random_state=42),x='target_depth_t1',y=meta['model'],color='scenario_type',title='Held-out simulated target vs prediction'),use_container_width=True);st.dataframe(q.assign(abs_error=(q.target_depth_t1-q[meta['model']]).abs()).nlargest(10,'abs_error'));st.download_button('Test predictions CSV',q.to_csv(index=False),'test_predictions.csv','text/csv')
    if page!='Virtual simulator':
        st.download_button('Intervention results CSV',m.to_csv(index=False),'interventions.csv','text/csv');st.download_button('Scenario report PDF',report_pdf(m,source,s),'scenario_report.pdf','application/pdf')
