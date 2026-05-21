/*
  STEP4_arduino_predict.ino
  Live Runtime Calculator Engine
  Upload this during presentation day.
*/

#define NUM_SENSORS 4
#define TOTAL_SAMPLES 80
#define PRE_TRIGGER_SAMPLES 15

const int sensorPins[NUM_SENSORS] = {A0, A1, A2, A3}; 
const int TRIGGER_THRESHOLD = 80; // Keep identical to your collection setting

int ringBuffer[PRE_TRIGGER_SAMPLES][NUM_SENSORS];
int ringIndex = 0;
bool bufferFull = false;
int finalData[TOTAL_SAMPLES][NUM_SENSORS];

void setup() {
  Serial.begin(115200);
  ADCSRA = (ADCSRA & 0xF8) | 0x04; // High-speed ADC clock
  delay(1000);
  Serial.println("SYSTEM_READY");
}

void loop() {
  int currentReadings[NUM_SENSORS];
  currentReadings[0] = analogRead(sensorPins[0]);
  currentReadings[1] = analogRead(sensorPins[1]);
  currentReadings[2] = analogRead(sensorPins[2]);
  currentReadings[3] = analogRead(sensorPins[3]);
  
  bool triggered = false;
  for (int s = 0; s < NUM_SENSORS; s++) {
    if (currentReadings[s] > TRIGGER_THRESHOLD) {
      triggered = true;
      break;
    }
  }
  
  if (triggered && bufferFull) {
    int extractIndex = ringIndex;
    for (int i = 0; i < PRE_TRIGGER_SAMPLES; i++) {
      for (int s = 0; s < NUM_SENSORS; s++) {
        finalData[i][s] = ringBuffer[extractIndex][s];
      }
      extractIndex = (extractIndex + 1) % PRE_TRIGGER_SAMPLES;
    }
    
    for (int s = 0; s < NUM_SENSORS; s++) {
      finalData[PRE_TRIGGER_SAMPLES][s] = currentReadings[s];
    }
    
    for (int i = (PRE_TRIGGER_SAMPLES + 1); i < TOTAL_SAMPLES; i++) {
      finalData[i][0] = analogRead(sensorPins[0]);
      finalData[i][1] = analogRead(sensorPins[1]);
      finalData[i][2] = analogRead(sensorPins[2]);
      finalData[i][3] = analogRead(sensorPins[3]);
      delayMicroseconds(50);
    }
    
    Serial.println("TAP_START");
    for (int i = 0; i < TOTAL_SAMPLES; i++) {
      Serial.print(finalData[i][0]); Serial.print(",");
      Serial.print(finalData[i][1]); Serial.print(",");
      Serial.print(finalData[i][2]); Serial.print(",");
      Serial.println(finalData[i][3]);
    }
    Serial.println("TAP_END");
    
    delay(600); // Cool down
    ringIndex = 0;
    bufferFull = false;
    Serial.println("SYSTEM_READY");
  } else {
    for (int s = 0; s < NUM_SENSORS; s++) {
      ringBuffer[ringIndex][s] = currentReadings[s];
    }
    ringIndex = (ringIndex + 1) % PRE_TRIGGER_SAMPLES;
    if (ringIndex == 0) bufferFull = true;
    delayMicroseconds(100);
  }
}