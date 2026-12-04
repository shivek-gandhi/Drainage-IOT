#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
// Disposable public demo only. Change DEMO_ID to a long random value; never publish private data.
#define USE_TLS 0
const char* HOST="broker.hivemq.com";
const int PORT=1883;
const char* DEMO_ID="ds-12ba8a18d0bf465a8f59df4e14981fdb";
const char* USER=""; const char* PASS=""; const char* ROOT_CA="";
const bool PUMP_ENABLE=true; // virtual indicator only; set false to disable
const int TRIG=5,ECHO=18,RAIN=34,FLOW=35,OUTLET=19,GREEN=25,RED=26,BUZZ=27,RELAY=23;
// Wokwi default npn relay: low connects COM to NO. Verify in simulator.
const int RELAY_ON=LOW,RELAY_OFF=HIGH;
#if USE_TLS
WiFiClientSecure net;
#else
WiFiClient net;
#endif
PubSubClient mqtt(net); Adafruit_SSD1306 oled(128,64,&Wire,-1);
bool displayOK=false,pump=false; unsigned long lastSample=0,lastAttempt=0,backoff=1000; uint32_t seq=0; String session,topic;
float readDistance(){
  float a[3];
  for(int i=0;i<3;i++){
    digitalWrite(TRIG,LOW);delayMicroseconds(2);digitalWrite(TRIG,HIGH);delayMicroseconds(10);digitalWrite(TRIG,LOW);
    unsigned long us=pulseIn(ECHO,HIGH,25000);if(!us)return NAN;a[i]=us/58.0;delay(60);
  }
  if(a[0]>a[1]){float t=a[0];a[0]=a[1];a[1]=t;} if(a[1]>a[2]){float t=a[1];a[1]=a[2];a[2]=t;} if(a[0]>a[1]){float t=a[0];a[0]=a[1];a[1]=t;}
  return a[1];
}
void setup(){
  Serial.begin(115200);pinMode(TRIG,OUTPUT);pinMode(ECHO,INPUT);pinMode(OUTLET,INPUT_PULLUP);pinMode(GREEN,OUTPUT);pinMode(RED,OUTPUT);pinMode(BUZZ,OUTPUT);pinMode(RELAY,OUTPUT);digitalWrite(RELAY,RELAY_OFF);analogReadResolution(12);
  Wire.begin(21,22);displayOK=oled.begin(SSD1306_SWITCHCAPVCC,0x3c); if(displayOK){oled.clearDisplay();oled.setTextColor(SSD1306_WHITE);oled.setTextSize(1);}
  session=String((uint32_t)esp_random(),HEX)+String((uint32_t)esp_random(),HEX);topic=String("drainsmart/")+DEMO_ID+"/telemetry";
  WiFi.mode(WIFI_STA);WiFi.begin("Wokwi-GUEST","",6);
#if USE_TLS
  net.setCACert(ROOT_CA);
#endif
  mqtt.setServer(HOST,PORT);mqtt.setBufferSize(768);mqtt.setSocketTimeout(2);lastSample=millis();
}
void network(){
  if(mqtt.connected()){mqtt.loop();return;}
  if(millis()-lastAttempt<backoff)return;lastAttempt=millis();backoff=min(backoff*2,30000UL);
  if(WiFi.status()!=WL_CONNECTED){WiFi.reconnect();return;}
  if(String(DEMO_ID).startsWith("YOUR_"))return; // serial mode until configured
#if !USE_TLS
  if(strlen(USER)>0)return; // no cleartext credentials
#endif
  String clientId="ds-"+session;
  bool ok=strlen(USER)?mqtt.connect(clientId.c_str(),USER,PASS):mqtt.connect(clientId.c_str());
  if(ok){backoff=1000;Serial.println("# MQTT connected");}else Serial.println("# MQTT retry");
}
void loop(){
  network();if(millis()-lastSample<5000)return;lastSample=millis();
  float distance=readDistance(); bool valid=isfinite(distance)&&distance>=1.9&&distance<=102.1;
  float depth=valid?constrain(102-distance,0.0f,100.0f):NAN;
  float rain=analogRead(RAIN)*120.0/4095.0,flow=analogRead(FLOW)*100.0/4095.0;bool outlet=digitalRead(OUTLET)==HIGH;
  pump=valid&&outlet&&PUMP_ENABLE&&(depth>=15||(pump&&depth>=10));digitalWrite(RELAY,pump?RELAY_ON:RELAY_OFF);
  bool alarm=!valid||depth>=15;digitalWrite(RED,alarm);digitalWrite(GREEN,!alarm);if(alarm)tone(BUZZ,1000,200);else noTone(BUZZ);
  if(displayOK){oled.clearDisplay();oled.setCursor(0,0);oled.println("DrainSmart / virtual");if(valid)oled.printf("Depth %.1f cm\n",depth);else oled.println("SENSOR FAULT");oled.printf("Rain %.1f mm/h\nFlow %.1f m3/h\n",rain,flow);oled.printf("Outlet %s Pump %s\n",outlet?"open":"closed",pump?"ON":"OFF");oled.println(mqtt.connected()?"MQTT online":"Serial / offline");oled.display();}
  JsonDocument doc;doc["device_id"]="node-01";doc["session_id"]=session;doc["seq"]=seq;doc["virtual_hour"]=seq++;doc["sample_mode"]="accelerated";if(valid)doc["depth_cm"]=depth;else doc["depth_cm"]=nullptr;doc["rain_mm_h"]=rain;doc["flow_m3_h"]=flow;doc["outlet_open"]=outlet;doc["pump_on"]=pump;doc["sensor_ok"]=valid;
  String payload;serializeJson(doc,payload);Serial.println(payload);if(mqtt.connected()){if(!mqtt.publish(topic.c_str(),payload.c_str()))Serial.println("# publish failed");}else Serial.println("# offline sample");
}
