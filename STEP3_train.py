import numpy as np
import pandas as pd
from sklearn.svm import SVC
from sklearn.preprocessing import StandardScaler
import joblib

TOTAL_SAMPLES = 80

def remap_sensors(raw_matrix):
    """
    Transforms [A0, A1, A2, A3] -> [Top-Left, Top-Right, Bottom-Left, Bottom-Right]
    Based on verified layout: A0=BL, A1=BR, A2=TR, A3=TL
    """
    aligned = np.zeros_like(raw_matrix)
    aligned[:, 0] = raw_matrix[:, 3]  # TL (from A3)
    aligned[:, 1] = raw_matrix[:, 2]  # TR (from A2)
    aligned[:, 2] = raw_matrix[:, 0]  # BL (from A0)
    aligned[:, 3] = raw_matrix[:, 1]  # BR (from A1)
    return aligned

def extract_features(matrix):
    """Extracts 90 robust, time-shift-invariant features from an (80, 4) matrix."""
    # 1. Re-center global peak to sample 20 to eliminate lingering trigger jitter
    global_max = np.argmax(matrix)
    peak_sample = global_max // 4
    shift = 20 - peak_sample
    centered = np.roll(matrix, shift, axis=0)
    
    features = []
    
    # G1: Energy in 8 localized time windows (cross-normalized)
    windows = np.array_split(centered, 8, axis=0)
    window_energies = [np.sum(w**2, axis=0) for w in windows]
    flat_win_energy = np.array(window_energies).flatten()
    total_energy = np.sum(flat_win_energy) + 1e-6
    features.extend(flat_win_energy / total_energy) # 32 features
    
    # G2: Peak amplitude ratios
    peaks = np.max(centered, axis=0)
    total_peak = np.sum(peaks) + 1e-6
    features.extend(peaks / total_peak) # 4 features
    
    # G3: Log energy ratios between all unique sensor pairs
    eps = 1e-6
    sens_energy = np.sum(centered**2, axis=0) + eps
    for i in range(4):
        for j in range(i+1, 4):
            features.append(np.log10(sens_energy[i] / sens_energy[j])) # 6 features
            
    # G4: Decay Rates (First half energy vs Second half energy)
    h1 = np.sum(centered[:40, :]**2, axis=0) + eps
    h2 = np.sum(centered[40:, :]**2, axis=0) + eps
    features.extend(h1 / (h1 + h2)) # 4 features
    
    # G5 & G6: Temporal Centroids & Peak Locations
    for s in range(4):
        t_indices = np.arange(TOTAL_SAMPLES)
        weights = centered[:, s] / (np.sum(centered[:, s]) + eps)
        features.append(np.sum(t_indices * weights) / TOTAL_SAMPLES) # 4 features (Centroid)
        features.append(np.argmax(centered[:, s]) / TOTAL_SAMPLES) # 4 features (Peak Loc)
        
    # G7: RMS in 4 quarter-windows
    quarters = np.array_split(centered, 4, axis=0)
    q_rms = [np.sqrt(np.mean(q**2, axis=0)) for q in quarters]
    flat_q_rms = np.array(q_rms).flatten()
    features.extend(flat_q_rms / (np.sum(flat_q_rms) + eps)) # 16 features
    
    # G8: Zero Crossing Rate
    mean_removed = centered - np.mean(centered, axis=0)
    zcr = np.sum(np.abs(np.diff(np.sign(mean_removed), axis=0)) > 0, axis=0) / TOTAL_SAMPLES
    features.extend(zcr) # 4 features
    
    # G9: Waveform Skewness
    for s in range(4):
        s_data = centered[:, s]
        s_mean = np.mean(s_data)
        s_std = np.std(s_data) + eps
        features.append(np.mean(((s_data - s_mean) / s_std) ** 3)) # 4 features
        
    # G10 & G11: First/Second Half Cross-Sensor Log Ratios
    for i in range(4):
        for j in range(i+1, 4):
            features.append(np.log10(h1[i] / h1[j])) # 6 features
            features.append(np.log10(h2[i] / h2[j])) # 6 features
            
    return np.array(features)

def main():
    print("Loading raw dataset...")
    df = pd.read_csv('acoustic_dataset.csv')
    
    X_raw = df.iloc[:, 2:].values # Shape (N, 320)
    y_box = df['box_index'].values
    y_label = df['label'].values
    
    # Temporal, sequential train-test split (First 80% trains, Last 20% tests)
    # This acts as our real-world session validator
    split_idx = int(len(df) * 0.8)
    
    print("Processing and remapping features (Time-based validation)...")
    X_features = []
    for row in X_raw:
        matrix = row.reshape(TOTAL_SAMPLES, 4)
        aligned_matrix = remap_sensors(matrix)
        X_features.append(extract_features(aligned_matrix))
        
    X_features = np.array(X_features)
    
    X_train, X_test = X_features[:split_idx], X_features[split_idx:]
    y_train, y_test = y_box[:split_idx], y_box[split_idx:]
    
    # Standardize feature sets
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    print("Training Robust RBF SVM Model...")
    model = SVC(C=100, kernel='rbf', gamma='scale', probability=True, random_state=42)
    model.fit(X_train_scaled, y_train)
    
    train_acc = model.score(X_train_scaled, y_train) * 100
    test_acc = model.score(X_test_scaled, y_test) * 100
    
    print(f"\n--- MODEL RESULTS ---")
    print(f"Training Accuracy: {train_acc:.2f}%")
    print(f"Real-World Session Validation Accuracy: {test_acc:.2f}%")
    
    # Save parameters to deployment workspace
    joblib.dump(model, 'model.pkl')
    joblib.dump(scaler, 'scaler.pkl')
    print("\nModel saved: model.pkl & scaler.pkl generated.")

if __name__ == "__main__":
    main()