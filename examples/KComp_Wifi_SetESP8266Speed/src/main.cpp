#include "SoftwareSerial.h"

SoftwareSerial ESPSerial(7, 6); // RX, TX


void setup()
{
  // initialize serial for debugging
//  Serial.begin(9600);
  // initialize serial for ESP module
  ESPSerial.begin(115200);
  // initialize ESP module
  ESPSerial.write("AT+UART_DEF=9600,8,1,0,0\r\n"); 
  ESPSerial.flush();
}

void loop()
{
}


