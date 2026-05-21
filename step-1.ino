/*
  STEP1_arduino_collect.ino
  High-Speed Acoustic Ring-Buffer Firmware for 4x4 Grid Calculator
  
  Physical Mapping (Verified):
  - A0: Bottom-Left (BL)
  - A1: Bottom-Right (BR)
  - A2: Top-Right (TR)
  - A3: Top-Left (TL)
*/

#define NUM_SENSORS 4
#define TOTAL_SAMPLES 80
#define PRE_TRIGGER_SAMPLES 15
#define POST_TRIGGER_SAMPLES (TOTAL_SAMPLES - PRE_TRIGGER_SAMPLES)

// Pin definitions based on your verified hardware setup
const int sensorPins[NUM_SENSORS] = {A0, A1, A2, A3}; 

// Dynamic threshold: adjustments can be made based on your striker's impact force
const int TRIGGER_THRESHOLD = 80; 

// Ring buffer structures for pre-trigger data extraction
int ringBuffer[PRE_TRIGGER_SAMPLES][NUM_SENSORS];
int ringIndex = 0;
bool bufferFull = false;

// Storage array for the final window to export over serial
int finalData[TOTAL_SAMPLES][NUM_SENSORS];

void setup() {
  // Maximize baud rate to clear the serial transmission bottleneck quickly
  Serial.begin(115200);
  
  // Configure ADC prescaler to 16 for high-speed sequential analog sampling (~60kHz)
  ADCSRA = (ADCSRA & 0xF8) | 0x04; 
  
  // Initialize ring buffer values to zero
  for (int i = 0; i < PRE_TRIGGER_SAMPLES; i++) {
    for (int s = 0; s < NUM_SENSORS; s++) {
      ringBuffer[i][s] = 0;
    }
  }
  
  delay(1000);
  Serial.println("SYSTEM_READY");
}

void loop() {
  int currentReadings[NUM_SENSORS];
  
  // 1. High-speed burst reads across all 4 analog channels
  currentReadings[0] = analogRead(sensorPins[0]); // A0 (BL)
  currentReadings[1] = analogRead(sensorPins[1]); // A1 (BR)
  currentReadings[2] = analogRead(sensorPins[2]); // A2 (TR)
  currentReadings[3] = analogRead(sensorPins[3]); // A3 (TL)
  
  // 2. Evaluate if any sensor reading crosses the baseline threshold
  bool triggered = false;
  for (int s = 0; s < NUM_SENSORS; s++) {
    if (currentReadings[s] > TRIGGER_THRESHOLD) {
      triggered = true;
      break;
    }
  }
  
  if (triggered && bufferFull) {
    // 3. Immediately freeze history and transfer pre-trigger samples from ring buffer
    int extractIndex = ringIndex; 
    for (int i = 0; i < PRE_TRIGGER_SAMPLES; i++) {
      for (int s = 0; s < NUM_SENSORS; s++) {
        finalData[i][s] = ringBuffer[extractIndex][s];
      }
      extractIndex = (extractIndex + 1) % PRE_TRIGGER_SAMPLES;
    }
    
    // 4. Record current triggering frame right at index 15
    for (int s = 0; s < NUM_SENSORS; s++) {
      finalData[PRE_TRIGGER_SAMPLES][s] = currentReadings[s];
    }
    
    // 5. High-speed streaming capture of the remaining post-trigger window frames
    for (int i = (PRE_TRIGGER_SAMPLES + 1); i < TOTAL_SAMPLES; i++) {
      finalData[i][0] = analogRead(sensorPins[0]);
      finalData[i][1] = analogRead(sensorPins[1]);
      finalData[i][2] = analogRead(sensorPins[2]);
      finalData[i][3] = analogRead(sensorPins[3]);
      delayMicroseconds(50); // Micro-delay anchors a stable sample rate across channels
    }
    
    // 6. Format and stream the completely aligned tap frame data package over serial
    Serial.println("TAP_START");
    for (int i = 0; i < TOTAL_SAMPLES; i++) {
      Serial.print(finalData[i][0]); Serial.print(",");
      Serial.print(finalData[i][1]); Serial.print(",");
      Serial.print(finalData[i][2]); Serial.print(",");
      Serial.println(finalData[i][3]);
    }
    Serial.println("TAP_END");
    
    // 7. Cool down period allows the board's acoustic vibrations to settle completely
    delay(600); 
    
    // Clear and reset ring buffer status tracking variables
    ringIndex = 0;
    bufferFull = false;
    for (int i = 0; i < PRE_TRIGGER_SAMPLES; i++) {
      for (int s = 0; s < NUM_SENSORS; s++) { ringBuffer[i][s] = 0; }
    }
    
    Serial.println("SYSTEM_READY");
  } else {
    // Commit the streaming measurements back into the circular ring buffer
    for (int s = 0; s < NUM_SENSORS; s++) {
      ringBuffer[ringIndex][s] = currentReadings[s];
    }
    
    ringIndex = (ringIndex + 1) % PRE_TRIGGER_SAMPLES;
    if (ringIndex == 0) {
      bufferFull = true; 
    }
    delayMicroseconds(100); 
  }
}