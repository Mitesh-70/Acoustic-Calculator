from flask import Flask, render_template_string, jsonify
import serial
import threading
import joblib
import numpy as np
from STEP3_train import remap_sensors, extract_features

app = Flask(__name__)

# --- GLOBAL RUNTIME CALCULATOR STATES ---
calc_display = ""
last_pressed_key = "None"
serial_connected = False

# Load runtime inference engine dependencies
try:
    model = joblib.load('model.pkl')
    scaler = joblib.load('scaler.pkl')
    print("Inference Engine loaded successfully.")
except Exception as e:
    print(f"Error loading model dependencies: {e}. Run STEP3_train.py first.")

GRID = [
    ['7', '8', '9', '/'],
    ['4', '5', '6', '*'],
    ['1', '2', '3', '-'],
    ['C', '0', '=', '+']
]

def map_prediction_to_key(box_index):
    row = box_index // 4
    col = box_index % 4
    return GRID[row][col]

def process_calculator_logic(key):
    global calc_display
    if key == 'C':
        calc_display = ""
    elif key == '=':
        try:
            # Handle standard mathematical evaluations safely
            calc_display = str(eval(calc_display))
        except Exception:
            calc_display = "Error"
    else:
        # Prevent appending equations to error flags
        if calc_display in ["Error", "Infinity"]:
            calc_display = ""
        calc_display += key

def serial_listener():
    global calc_display, last_pressed_key, serial_connected
    PORT = '/dev/cu.usbserial-1140'
    BAUD = 115200
    
    try:
        ser = serial.Serial(PORT, BAUD, timeout=1)
        serial_connected = True
        print(f"Connected to Serial Device at {PORT}")
    except Exception as e:
        print(f"Could not connect to Serial: {e}")
        return

    while True:
        try:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if line == "TAP_START":
                matrix_data = []
                for _ in range(80):
                    row = ser.readline().decode('utf-8').strip()
                    matrix_data.append([int(v) for v in row.split(',')])
                ser.readline() # Consume TAP_END
                
                # Perform layout realignment and feature transformation
                raw_matrix = np.array(matrix_data)
                aligned = remap_sensors(raw_matrix)
                features = extract_features(aligned).reshape(1, -1)
                
                # Predict
                scaled_features = scaler.transform(features)
                predicted_box = int(model.predict(scaled_features)[0])
                key_struck = map_prediction_to_key(predicted_box)
                
                last_pressed_key = key_struck
                process_calculator_logic(key_struck)
                print(f"Tap Detected -> Box Index: {predicted_box} | Key Decoded: [{key_struck}]")
        except Exception as e:
            print(f"Error parsing incoming stream frame: {e}")

# HTML/UI Blueprint with integrated styling architecture
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Acoustics Matrix Calculator</title>
    <style>
        body {
            background-color: #121214;
            color: #ffffff;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: 100vh;
            margin: 0;
        }
        .container {
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 24px;
            padding: 32px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.5);
            backdrop-filter: blur(10px);
        }
        .display {
            background: rgba(0, 0, 0, 0.2);
            border: 1px solid rgba(255,255,255,0.05);
            width: 280px;
            height: 70px;
            border-radius: 12px;
            font-size: 32px;
            text-align: right;
            padding: 10px 20px;
            margin-bottom: 24px;
            line-height: 70px;
            overflow: hidden;
            color: #ffb3c1; /* Soft rose gold accent text */
        }
        .grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 12px;
        }
        .cell {
            width: 65px;
            height: 65px;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 12px;
            text-align: center;
            line-height: 65px;
            font-size: 20px;
            font-weight: 600;
            transition: all 0.15s ease;
        }
        .active-key {
            background: #ff6b81 !important;
            box-shadow: 0 0 15px #ff6b81;
            transform: scale(1.05);
        }
        .status {
            margin-top: 20px;
            font-size: 14px;
            color: #8a8a93;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="display" id="calc-screen">0</div>
        <div class="grid">
            <div class="cell" id="k-7">7</div><div class="cell" id="k-8">8</div><div class="cell" id="k-9">9</div><div class="cell" id="k-div">/</div>
            <div class="cell" id="k-4">4</div><div class="cell" id="k-5">5</div><div class="cell" id="k-6">6</div><div class="cell" id="k-mul">*</div>
            <div class="cell" id="k-1">1</div><div class="cell" id="k-2">2</div><div class="cell" id="k-3">3</div><div class="cell" id="k-sub">-</div>
            <div class="cell" id="k-C">C</div><div class="cell" id="k-0">0</div><div class="cell" id="k-eq">=</div><div class="cell" id="k-add">+</div>
        </div>
        <div class="status" id="system-status">Acoustic Core Tracking...</div>
    </div>

    <script>
        const idMap = {'/': 'div', '*': 'mul', '-': 'sub', '+': 'add', '=': 'eq'};
        
        function updateUI() {
            fetch('/state')
                .then(res => res.json())
                .then(data => {
                    document.getElementById('calc-screen').innerText = data.display || "0";
                    
                    // Clear older active indicators
                    document.querySelectorAll('.cell').forEach(c => c.classList.remove('active-key'));
                    
                    // Highlight active predicted key
                    if (data.last_key !== "None") {
                        let keyId = idMap[data.last_key] || data.last_key;
                        let targetCell = document.getElementById('k-' + keyId);
                        if (targetCell) targetCell.classList.add('active-key');
                    }
                    
                    document.getElementById('system-status').innerText = 
                        data.connected ? "System Active | Tracking Board Grid" : "Hardware Offline Check Port";
                });
        }
        setInterval(updateUI, 150); // Poll state at high refresh intervals
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/state')
def get_state():
    return jsonify({
        'display': calc_display,
        'last_key': last_pressed_key,
        'connected': serial_connected
    })

if __name__ == '__main__':
    # Initialize background hardware reader channel threads
    t = threading.Thread(target=serial_listener, daemon=True)
    t.start()
    app.run(port=5000, debug=False)