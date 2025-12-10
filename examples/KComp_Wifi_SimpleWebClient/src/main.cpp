// Include the WiFiEsp library to communicate with the ESP-01 module using AT commands
#include <WiFiEsp.h>

// Include the SoftwareSerial library so we can use different pins for serial communication
#include "SoftwareSerial.h"

// Create a "SoftwareSerial" object named "SerialESP"
// This creates a second serial port on pins 7 (RX) and 6 (TX)
// RX = receive data, TX = transmit data
SoftwareSerial SerialESP(7, 6);

// WiFi network name (SSID) and password
// Replace these with the name and password of your own WiFi network
char ssid[] = "your-ssid";
char pass[] = "your-password";

// Variable to store the current connection status
int status = WL_IDLE_STATUS;

// The web address we want to connect to
char server[] = "httpforever.com";

// Create a client object that we will use to send and receive data over WiFi
WiFiEspClient client;

void printWifiStatus();

void setup()
{
  // Start the main serial connection to the computer (Serial Monitor)
  Serial.begin(9600);

  // Start the serial connection to the ESP-01 module via the SoftwareSerial pins
  SerialESP.begin(9600);

  // Initialize the WiFi library with the ESP serial port
  WiFi.init(&SerialESP);

  // Check if the WiFi module is detected
  if (WiFi.status() == WL_NO_SHIELD) {
    // If not detected, print an error and stop the program
    Serial.println("WiFi shield not present");
    while (true); // Endless loop to stop everything
  }

  // Try connecting to the WiFi network until it works
  while (status != WL_CONNECTED) {
    Serial.print("Attempting to connect to WPA SSID: ");
    Serial.println(ssid); // Print the name of the network
    delay(500); // Small delay before retry

    // Try to connect using the WiFi network name and password
    status = WiFi.begin(ssid, pass);

    // Print the status code (for debugging)
    Serial.println(status);
  }

  // Connection successful!
  Serial.println("You're connected to the network");

  // Show connection details like IP address and signal strength
  printWifiStatus();

  Serial.println();
  Serial.println("Starting connection to server...");

  // Try to connect to the web server on port 80 (HTTP)
  if (client.connect(server, 80)) {
    Serial.println("Connected to server");

    // Send a simple HTTP GET request to the server
    client.println("GET / HTTP/1.1");       // Ask the server for the root webpage
    client.println("Host: testhost");       // Provide a fake host name (not important here)
    client.println("Connection: close");    // Tell the server to close the connection after response
    client.println();                       // Blank line marks the end of the request
    delay(500);                             // Wait a bit for the response
  }
}

void loop()
{
  // Check if the server sent us any data
  while (client.available()) {
    // Read one character from the server's response
    char c = client.read();
    // Print that character to the Serial Monitor
    Serial.write(c);
  }

  // If the connection to the server has been closed
  if (!client.connected()) {
    Serial.println();
    Serial.println("Disconnecting from server...");
    // Stop the client (free up the connection)
    client.stop();

    // Stop everything by entering an endless loop
    while (true);
  }
}

// This function prints information about the current WiFi connection
void printWifiStatus()
{
  // Show the name of the WiFi network you're connected to
  Serial.print("SSID: ");
  Serial.println(WiFi.SSID());

  // Show the device's IP address on the network
  IPAddress ip = WiFi.localIP();
  Serial.print("IP Address: ");
  Serial.println(ip);

  // Show the signal strength (in dBm)
  long rssi = WiFi.RSSI();
  Serial.print("Signal strength (RSSI):");
  Serial.print(rssi);
  Serial.println(" dBm");
}