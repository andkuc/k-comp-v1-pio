#include "kcomp_MQ135.h"
#include "kcomp_button_start.h"

#define SENSOR_PIN  A3
#define EEPROM_ADDR 0 

unsigned long lastPrintTime = 0;

void onStartClicked() {
    Serial.println("\n[!] CALIBRATION STARTED...");
    calibrateMQ135();             
    saveCalibration(EEPROM_ADDR); 
    Serial.println("    Baseline set to 420 PPM.");
}

void setup() {
    Serial.begin(115200);
    Serial.println("K-Comp Air Monitor");

    initMQ135(SENSOR_PIN);
    initButtonStart();
    loadCalibration(EEPROM_ADDR);
    attachButtonStartClick(onStartClicked);
}

void loop() {
    pollStartButton();

    if (millis() - lastPrintTime > 1000) {
        lastPrintTime = millis();

        int raw     = getRawValue();
        float ppm   = getPPM();
        float score = getAirQualityScore();
        uint8_t status = getAirQualityStatus();

        Serial.print("Raw: ");
        Serial.print(raw);
        Serial.print("  |  PPM: ");
        Serial.print(ppm, 0);
        Serial.print("  |  Score: ");
        Serial.print(score, 0);
        Serial.print("%  |  Status: ");

        if (status == AIR_FRESH) Serial.println("FRESH");
        else if (status == AIR_MODERATE) Serial.println("MODERATE");
        else Serial.println("POOR");
    }
}