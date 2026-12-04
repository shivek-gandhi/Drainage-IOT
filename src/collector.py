import argparse,json,os,sqlite3,logging
from datetime import datetime,timezone
from pathlib import Path
from src.schemas import Telemetry
from src.data import ROOT
DB=ROOT/'data/telemetry.sqlite'
def connect(path=DB):
    c=sqlite3.connect(path,timeout=10); c.execute('PRAGMA journal_mode=WAL'); c.execute('CREATE TABLE IF NOT EXISTS telemetry(device TEXT, session TEXT, seq INTEGER, received_at_utc TEXT, payload TEXT, origin TEXT, PRIMARY KEY(device,session,seq,origin))'); c.execute('CREATE TABLE IF NOT EXISTS rejected(received_at_utc TEXT,reason TEXT,payload TEXT)'); return c

def ingest(c,raw,origin='mqtt'):
    now=datetime.now(timezone.utc).isoformat()
    try:
        t=Telemetry.model_validate_json(raw); last=c.execute('SELECT MAX(seq) FROM telemetry WHERE device=? AND session=? AND origin=?',(t.device_id,t.session_id,origin)).fetchone()[0]
        if last is not None and t.seq<=last: raise ValueError('duplicate or out-of-order sequence')
        c.execute('INSERT INTO telemetry VALUES (?,?,?,?,?,?)',(t.device_id,t.session_id,t.seq,now,t.model_dump_json(),origin)); c.commit(); return True
    except Exception as e:
        c.execute('INSERT INTO rejected VALUES (?,?,?)',(now,str(e)[:500],str(raw)[:3000])); c.commit(); return False

def read_rows(path=DB):
    if not Path(path).exists(): return []
    with connect(path) as c:
        rows=c.execute('SELECT received_at_utc,payload,origin FROM telemetry ORDER BY received_at_utc').fetchall()
    return [dict(**json.loads(p),received_at_utc=t,origin=o) for t,p,o in rows]

def main():
    p=argparse.ArgumentParser(); p.add_argument('--replay'); p.add_argument('--db',default=str(DB)); a=p.parse_args(); c=connect(a.db)
    if a.replay:
        with open(a.replay) as f:
            for line in f:
                if line.lstrip().startswith('{'): print('accepted' if ingest(c,line,'offline') else 'rejected')
        return
    import paho.mqtt.client as mqtt
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env'); host=os.getenv('MQTT_HOST','broker.hivemq.com'); port=int(os.getenv('MQTT_PORT','1883')); topic=os.getenv('MQTT_TOPIC',''); tls=os.getenv('MQTT_TLS','false').lower()=='true'
    if not topic.startswith('drainsmart/') or not topic.endswith('/telemetry') or 'YOUR' in topic: raise SystemExit('Set a unique MQTT_TOPIC in .env')
    client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2); client.reconnect_delay_set(1,30)
    if os.getenv('MQTT_USER'): client.username_pw_set(os.environ['MQTT_USER'],os.getenv('MQTT_PASSWORD'))
    if tls: client.tls_set(ca_certs=os.getenv('MQTT_CA') or None)
    elif os.getenv('MQTT_USER'): raise SystemExit('Credentials require TLS')
    def on_connect(client,userdata,flags,reason_code,properties):
        if not reason_code.is_failure: client.subscribe(topic,qos=0); print('Subscribed',topic,flush=True)
        else: print('Connection refused',reason_code,flush=True)
    def on_message(client,userdata,msg):
        print('accepted' if ingest(c,msg.payload) else 'rejected',msg.payload.decode(errors='replace')[:300],flush=True)
    client.on_connect=on_connect; client.on_message=on_message; client.connect_async(host,port,60); client.loop_forever(retry_first_connection=True)
if __name__=='__main__': main()
