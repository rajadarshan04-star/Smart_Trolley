#include <ESP8266WiFi.h>
#include <ESP8266WebServer.h>

// --- CONFIGURATION ---
// IMPORTANT: Use your phone's hotspot or a home Wi-Fi, NOT a guest network.
const char* ssid = "Excitel_Bhavana";      // <-- CHANGE THIS
const char* password = "Darshan@2004";    // <-- CHANGE THIS

// --- PIN DEFINITIONS for L298N Motor Driver ---
// Speed Control Pins (Enable Pins)
const int ENA = 5;  // D1
const int ENB = 15; // D8

// Direction Control Pins for Left Motor (A)
const int motorA_IN1 = 4;  // D2
const int motorA_IN2 = 14; // D5

// Direction Control Pins for Right Motor (B)
const int motorB_IN3 = 12; // D6
const int motorB_IN4 = 13; // D7

// Variable to store the current motor speed (0-1023 for ESP8266)
int motorSpeed = 800; // Default to a strong speed

// Create a web server object on port 80
ESP8266WebServer server(80);

// --- MOTOR CONTROL FUNCTIONS ---
void stopMotors() {
  digitalWrite(motorA_IN1, LOW);
  digitalWrite(motorA_IN2, LOW);
  digitalWrite(motorB_IN3, LOW);
  digitalWrite(motorB_IN4, LOW);
  // Set speed to 0
  analogWrite(ENA, 0);
  analogWrite(ENB, 0);
  Serial.println("Command: Stop");
}

void moveForward() {
  // Set motor directions for forward
  digitalWrite(motorA_IN1, HIGH);
  digitalWrite(motorA_IN2, LOW);
  digitalWrite(motorB_IN3, HIGH);
  digitalWrite(motorB_IN4, LOW);
  // Set motor speed
  analogWrite(ENA, motorSpeed);
  analogWrite(ENB, motorSpeed);
  Serial.println("Command: Forward");
}

void moveBackward() {
  // Set motor directions for backward
  digitalWrite(motorA_IN1, LOW);
  digitalWrite(motorA_IN2, HIGH);
  digitalWrite(motorB_IN3, LOW);
  digitalWrite(motorB_IN4, HIGH);
  // Set motor speed
  analogWrite(ENA, motorSpeed);
  analogWrite(ENB, motorSpeed);
  Serial.println("Command: Backward");
}

void turnLeft() {
  // Left motor backwards, Right motor forwards
  digitalWrite(motorA_IN1, LOW);
  digitalWrite(motorA_IN2, HIGH);
  digitalWrite(motorB_IN3, HIGH);
  digitalWrite(motorB_IN4, LOW);
  // Set motor speed
  analogWrite(ENA, motorSpeed);
  analogWrite(ENB, motorSpeed);
  Serial.println("Command: Left");
}

void turnRight() {
  // Left motor forwards, Right motor backwards
  digitalWrite(motorA_IN1, HIGH);
  digitalWrite(motorA_IN2, LOW);
  digitalWrite(motorB_IN3, LOW);
  digitalWrite(motorB_IN4, HIGH);
  // Set motor speed
  analogWrite(ENA, motorSpeed);
  analogWrite(ENB, motorSpeed);
  Serial.println("Command: Right");
}


// --- WEB SERVER HANDLERS ---
void handleForward() {
  moveForward();
  server.send(200, "text/plain", "OK: Forward");
}

void handleBackward() {
  moveBackward();
  server.send(200, "text/plain", "OK: Backward");
}

void handleLeft() {
  turnLeft();
  server.send(200, "text/plain", "OK: Left");
}

void handleRight() {
  turnRight();
  server.send(200, "text/plain", "OK: Right");
}

void handleStop() {
  stopMotors();
  server.send(200, "text/plain", "OK: Stop");
}

void handleNotFound() {
  server.send(404, "text/plain", "Not found");
}

// --- SETUP ---
void setup() {
  Serial.begin(115200);
  
  // Initialize all motor pins as outputs
  pinMode(ENA, OUTPUT);
  pinMode(ENB, OUTPUT);
  pinMode(motorA_IN1, OUTPUT);
  pinMode(motorA_IN2, OUTPUT);
  pinMode(motorB_IN3, OUTPUT);
  pinMode(motorB_IN4, OUTPUT);

  // Stop motors initially
  stopMotors();

  // Connect to Wi-Fi
  Serial.println();
  Serial.print("Connecting to ");
  Serial.println(ssid);
  WiFi.begin(ssid, password);

  // Wait for connection
  int retries = 0;
  while (WiFi.status() != WL_CONNECTED && retries < 20) { // Timeout after 10 seconds
    delay(500);
    Serial.print(".");
    retries++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("");
    Serial.println("WiFi connected!");
    Serial.print("IP address: ");
    Serial.println(WiFi.localIP()); // <-- THIS IS THE IP YOU NEED FOR THE PYTHON SCRIPT
  } else {
    Serial.println("");
    Serial.println("Failed to connect to WiFi. Please check SSID/Password or try a different network.");
    return; // Stop if WiFi fails
  }
  
  // Define server routes
  server.on("/forward", HTTP_GET, handleForward);
  server.on("/backward", HTTP_GET, handleBackward);
  server.on("/left", HTTP_GET, handleLeft);
  server.on("/right", HTTP_GET, handleRight);
  server.on("/stop", HTTP_GET, handleStop);
  server.onNotFound(handleNotFound);

  // Start the server
  server.begin();
  Serial.println("HTTP server started");
}

// --- LOOP ---
void loop() {
  // Handle client requests
  server.handleClient();
}