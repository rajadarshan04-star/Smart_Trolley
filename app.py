# === IMPORTS ===
import cv2
import mediapipe as mp
import requests
import time
import threading
from flask import Flask, render_template, jsonify
from pyzbar.pyzbar import decode
import qrcode
import base64
from io import BytesIO

# === CONFIGURATION ===
# --- Networking ---
PHONE_CAMERA_URL = "http://192.168.1.38:8080/video"
# THIS IS THE CORRECT LINE
ESP8266_URL = "http://192.168.1.36"
# --- Hand Tracking ---
STOP_AREA_THRESHOLD = 90000     # If hand area is > this, car stops (for scanning)
FORWARD_AREA_THRESHOLD = 70000  # If hand area is < this, car moves forward

# --- Shopping Cart ---
items_db = {
    '001': {'name': 'Apple', 'price': 1.00},
    '002': {'name': 'Milk', 'price': 2.50},
    '003': {'name': 'Bread', 'price': 3.00}
}

# === GLOBAL VARIABLES ===
cart = {}
last_barcode_scan_time = 0
last_barcode_id = None
BARCODE_DEBOUNCE = 3  # Seconds to wait before scanning the same barcode again

last_command_time = 0
COMMAND_COOLDOWN = 0.2 # Cooldown for sending movement commands to ESP8266

# === INITIALIZATION ===
# --- Flask App ---
app = Flask(__name__)

# --- MediaPipe Hand Tracking ---
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(min_detection_confidence=0.7, min_tracking_confidence=0.5, max_num_hands=1)

# === HELPER FUNCTIONS ===
def send_command_to_esp(command):
    """Sends a movement command to the ESP8266 web server with a cooldown."""
    global last_command_time
    current_time = time.time()
    if current_time - last_command_time > COMMAND_COOLDOWN:
        try:
            url = f"{ESP8266_URL}/{command}"
            requests.get(url, timeout=0.5)
            print(f"🤖 Sent command: {command}")
            last_command_time = current_time
        except requests.exceptions.RequestException as e:
            print(f"Error sending command: {e}")

# === CORE LOGIC: VIDEO PROCESSING THREAD ===
def video_processing_thread():
    """
    The main thread that captures video, detects hands for movement,
    and detects barcodes for the shopping cart.
    """
    global cart, last_barcode_scan_time, last_barcode_id

    print("Attempting to connect to camera stream...")
    cap = cv2.VideoCapture(PHONE_CAMERA_URL)
    if not cap.isOpened():
        print(f"❌ Error: Could not open camera stream at {PHONE_CAMERA_URL}")
        return

    print("✅ Successfully connected to camera stream. Starting detection...")

    while True:
        success, frame = cap.read()
        if not success:
            print("⚠️ Failed to grab frame from stream. Retrying...")
            time.sleep(2)
            continue

        # Flip for a mirror view and convert to RGB for MediaPipe
        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_frame)

        movement_command = "stop" # Default to stop if no hand is detected

        if results.multi_hand_landmarks:
            hand_landmarks = results.multi_hand_landmarks[0]
            
            # Calculate hand bounding box and area
            h, w, c = frame.shape
            x_coords = [lm.x * w for lm in hand_landmarks.landmark]
            y_coords = [lm.y * h for lm in hand_landmarks.landmark]
            x_min, x_max = min(x_coords), max(x_coords)
            hand_area = (x_max - x_min) * (max(y_coords) - min(y_coords))
            center_x = (x_min + x_max) / 2

            # --- Movement Logic ---
            if hand_area > STOP_AREA_THRESHOLD:
                movement_command = "stop"
                # --- Barcode Scanning Logic ---
                # Only scan for barcodes when the hand is close, indicating "scanning mode"
                decoded_objects = decode(frame)
                for obj in decoded_objects:
                    barcode_id = obj.data.decode('utf-8')
                    current_time = time.time()
                    
                    if (current_time - last_barcode_scan_time > BARCODE_DEBOUNCE) or (barcode_id != last_barcode_id):
                        if barcode_id in items_db:
                            item = items_db[barcode_id]
                            if barcode_id in cart:
                                cart[barcode_id]['quantity'] += 1
                            else:
                                cart[barcode_id] = {'name': item['name'], 'price': item['price'], 'quantity': 1}
                            print(f"🛒 Scanned and added: {item['name']}")
                            last_barcode_scan_time = current_time
                            last_barcode_id = barcode_id
                        else:
                            print(f"❓ Unknown barcode scanned: {barcode_id}")

            elif hand_area < FORWARD_AREA_THRESHOLD:
                movement_command = "forward"
            else: # Maneuvering zone
                if center_x < w / 3:
                    movement_command = "left"
                elif center_x > 2 * w / 3:
                    movement_command = "right"
                else:
                    movement_command = "forward"
        
        # Send the determined command to the robot
        send_command_to_esp(movement_command)
        
        # Optional: uncomment the lines below to see the video feed on your laptop
        # cv2.imshow("Smart Trolley Controller", frame)
        # if cv2.waitKey(1) & 0xFF == ord('q'):
        #     break

    # Cleanup
    cap.release()
    cv2.destroyAllWindows()
    hands.close()

# === FLASK WEB ROUTES ===
@app.route('/')
def home():
    """Renders the main shopping cart dashboard."""
    return render_template('index.html')

@app.route('/generator')
def generator():
    """Renders the barcode generator page for testing."""
    return render_template('generate_barcode.html')

@app.route('/cart_status')
def get_cart_status():
    """API endpoint for the frontend to get the current cart state."""
    total_cost = sum(item['price'] * item['quantity'] for item in cart.values())
    return jsonify({'cart': cart, 'total': total_cost})

@app.route('/checkout')
def checkout():
    """API endpoint to finalize the purchase and generate a QR code."""
    if not cart:
        return jsonify({'error': 'Cart is empty'}), 400

    total_cost = sum(item['price'] * item['quantity'] for item in cart.values())
    payment_data = f"Total Amount: ${total_cost:.2f}"
    
    qr_img = qrcode.make(payment_data)
    buffered = BytesIO()
    qr_img.save(buffered, format="PNG")
    qr_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
    
    return jsonify({'qr_code': f'data:image/png;base64,{qr_base64}'})

# === MAIN EXECUTION ===
if __name__ == '__main__':
    # Start the video processing thread in the background
    processing_thread = threading.Thread(target=video_processing_thread, daemon=True)
    processing_thread.start()
    
    # Run the Flask app, making it accessible on your local network
    # use_reloader=False is important to prevent conflicts with the background thread
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)