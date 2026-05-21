import serial
import csv
import os

# --- CONFIGURATION ---
PORT = '/dev/cu.usbserial-1140' 
BAUD_RATE = 115200
DATASET_FILE = 'acoustic_dataset.csv'
SAMPLES_PER_BOX = 150  # Absolute total target per box
TOTAL_SAMPLES = 80

# Key layout grid for visual mapping reference
GRID = [
    ['7', '8', '9', '/'],  # Boxes 0-3
    ['4', '5', '6', '*'],  # Boxes 4-7
    ['1', '2', '3', '-'],  # Boxes 8-11
    ['C', '0', '=', '+']   # Boxes 12-15
]

def get_box_label(index):
    row = index // 4
    col = index % 4
    return GRID[row][col]

def print_grid_map():
    print("\n--- GRID BOX INDEX MAPPING ---")
    idx = 0
    for row in range(4):
        row_str = ""
        for col in range(4):
            row_str += f"Box {idx:02d}:[{GRID[row][col]}]   "
            idx += 1
        print(row_str)
    print("------------------------------")

def get_existing_counts():
    """Reads CSV to see how many samples we already have per box."""
    counts = {i: 0 for i in range(16)}
    if os.path.exists(DATASET_FILE):
        with open(DATASET_FILE, 'r') as f:
            reader = csv.reader(f)
            next(reader, None)  # Skip header
            for row in reader:
                if row:
                    try:
                        b_idx = int(row[0])
                        if b_idx in counts:
                            counts[b_idx] += 1
                    except ValueError:
                        continue
    return counts

def main():
    # Initialize CSV file with structural headers if it doesn't exist
    if not os.path.exists(DATASET_FILE):
        with open(DATASET_FILE, 'w', newline='') as f:
            writer = csv.writer(f)
            header = ['box_index', 'label'] + [f'S{s}_T{t}' for t in range(TOTAL_SAMPLES) for s in range(4)]
            writer.writerow(header)

    try:
        ser = serial.Serial(PORT, BAUD_RATE, timeout=2)
        print("Connecting to Arduino... Ensure Serial Monitor is closed.")
    except Exception as e:
        print(f"Error opening serial port: {e}")
        print("Please verify your connection port mapping and try again.")
        return

    print("\n--- INTERACTIVE DATA COLLECTION CORE ---")
    
    while True:
        # 1. Recalculate and display existing dataset distribution overview
        counts = get_existing_counts()
        print_grid_map()
        
        print("\nCurrent Dataset Status:")
        for i in range(16):
            print(f"  Box {i:02d} ([{get_box_label(i)}]): {counts[i]} samples", end=' | ' if (i+1)%4!=0 else '\n')
            
        # 2. Get user decision for next target zone
        user_input = input("\nEnter Box Index to train (0-15) or type 'exit' to quit: ").strip()
        
        if user_input.lower() == 'exit':
            print("\nExiting data collection session safely. Your progress is completely preserved.")
            break
            
        try:
            box_idx = int(user_input)
            if box_idx < 0 or box_idx > 15:
                print("[!] Invalid Box Index. Must be an integer between 0 and 15.")
                continue
        except ValueError:
            print("[!] Invalid Input. Enter a number from 0 to 15, or 'exit'.")
            continue
            
        label = get_box_label(box_idx)
        
        # Pull dynamic starting point based on existing data lines
        current_existing_count = counts[box_idx]
        
        if current_existing_count >= SAMPLES_PER_BOX:
            print(f"\n[!] Box {box_idx} already has {current_existing_count} samples (Target of {SAMPLES_PER_BOX} met).")
            proceed = input("Do you want to add MORE samples to this box? (y/n): ").strip().lower()
            if proceed != 'y':
                continue
        
        print(f"\n=========================================")
        print(f" TARGET ACTIVE: Box {box_idx} -> Key: [{label}]")
        print(f"=========================================")
        print(f"Current count in file: {current_existing_count} samples.")
        print(f"Resuming collection. Script will run until this box hits {SAMPLES_PER_BOX} total samples.")
        
        # Flush older incoming serial noise fragments before starting
        ser.reset_input_buffer()
        
        # Run loop strictly using the cumulative file count
        while current_existing_count < SAMPLES_PER_BOX:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            
            if line == "SYSTEM_READY":
                # Displays target count progress clearly
                print(f"[Box {box_idx} ({label})] Waiting for tap ({current_existing_count + 1}/{SAMPLES_PER_BOX})... ", end='', flush=True)
                
            elif line == "TAP_START":
                tap_data = []
                # Read exactly 80 rows of 4 sensors
                for _ in range(TOTAL_SAMPLES):
                    row_line = ser.readline().decode('utf-8').strip()
                    try:
                        vals = [int(v) for v in row_line.split(',')]
                        tap_data.extend(vals)
                    except ValueError:
                        tap_data.extend([0, 0, 0, 0])
                
                # Consume trailing TAP_END marker from pipeline stream
                ser.readline() 
                
                # Write individual tap record directly to storage matrix
                with open(DATASET_FILE, 'a', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow([box_idx, label] + tap_data)
                
                # Increment the explicit, real-time file counter
                current_existing_count += 1
                print(f"Captured! -> Total now in CSV: {current_existing_count}/{SAMPLES_PER_BOX}")
                
        print(f"\n[✓] Progress Target Reached! Box {box_idx} now sits at {current_existing_count} total samples.")
        print("Returning to main menu...")
        print("-" * 50)

    ser.close()

if __name__ == "__main__":
    main()