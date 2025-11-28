import cv2
import mediapipe as mp
import time
import pyttsx3      
import threading    
import math 

# --- 1. INISIALISASI ---

# >>> Tentukan Nama Anda Di Sini <<<
YOUR_NAME = "Zaki Yazid" 
# >>> ------------------------- <<<

# --- KONSTAN UTAMA ---
COOLDOWN_TIME = 1.5 # Durasi jeda (dalam detik) setelah satu kata diucapkan.

# Variabel Pemetaan Gestur ke Ucapan
GREETING_PARTS = {
    "Perkenalan": "Halo perkenalkan",
    "Nama Saya": "Nama saya", 
    "Nama Depan": "Zaki",      # Jempol Saja
    "Nama Belakang": "Musyaffa", # Jempol & Kelingking
    "Nama Tengah": "Yazid",  # Jempol & Telunjuk
    "Gestur Lain...": ""
}

# Variabel Pesan Awal Program
WELCOME_MESSAGE_START = f"Sistem penerjemah gestur siap digunakan."

# Inisialisasi TTS engine
engine = pyttsx3.init()
engine.setProperty('rate', 150)

# Inisialisasi modul Hands MediaPipe
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    static_image_mode=False, 
    max_num_hands=1,
    min_detection_confidence=0.6,
    min_tracking_confidence=0.6
)

# Utilitas menggambar
mp_drawing = mp.solutions.drawing_utils

# Inisialisasi webcam dan Optimasi Resolusi
cap = cv2.VideoCapture(0)
cap.set(3, 640) 
cap.set(4, 480) 

# Variabel status deteksi dan waktu
pTime = 0
current_gesture = ""
last_speech_time = 0 # Waktu terakhir kata diucapkan

# --- FUNGSI TTS ASYNCHRONOUS (UNTUK MENGHILANGKAN LAG) ---

def speak_async(text):
    """Fungsi yang akan dijalankan di thread terpisah untuk TTS."""
    if text: 
        engine.say(text)
        engine.runAndWait()

# --- 2. FUNGSI KLASIFIKASI GESTUR ---

def classify_gesture(hand_landmarks):
    """
    Mengklasifikasikan 5 gestur perkenalan berdasarkan status 5 jari.
    Status Jari: [Ibu Jari, Telunjuk, Tengah, Manis, Kelingking]
    """
    
    landmark_y = []
    for lm in hand_landmarks.landmark:
        landmark_y.append(lm.y) 

    finger_status = [] 
    
    # Deteksi Ibu Jari (ID 4 vs ID 2)
    if landmark_y[4] < landmark_y[2]:
        finger_status.append(1)
    else:
        finger_status.append(0)
    
    # Deteksi 4 Jari lainnya (ID 8, 12, 16, 20 vs ID 5, 9, 13, 17)
    tip_ids = [8, 12, 16, 20]
    knuckle_ids = [5, 9, 13, 17]
    
    for tip_id, knuckle_id in zip(tip_ids, knuckle_ids):
        if landmark_y[tip_id] < landmark_y[knuckle_id]:
            finger_status.append(1) 
        else:
            finger_status.append(0) 

    # --- KLASIFIKASI SPESIFIK ---

    # 1. TANGAN TERBUKA (Halo perkenalkan) -> [1, 1, 1, 1, 1]
    if finger_status == [1, 1, 1, 1, 1]:
        return "Perkenalan"
    
    # 2. KEPALAN TANGAN (Nama saya) -> [0, 0, 0, 0, 0]
    elif finger_status == [0, 0, 0, 0, 0]:
        return "Nama Saya" 

    # 3. JEMPOL & KELINGKING LURUS (Musyaffa) -> [1, 0, 0, 0, 1]
    elif finger_status == [1, 0, 0, 0, 1]:
        return "Nama Belakang" 

    # 4. JEMPOL & TELUNJUK LURUS (Yazid) -> [1, 1, 0, 0, 0]
    elif finger_status[0] == 1 and finger_status[1] == 1 and finger_status[2:] == [0, 0, 0]:
        return "Nama Tengah"

    # 5. JEMPOL SAJA LURUS (Zaki) -> [1, 0, 0, 0, 0]
    elif finger_status == [1, 0, 0, 0, 0]:
        return "Nama Depan"
        
    # 6. Fallback (Gestur Lain)
    else:
        return "Gestur Lain..."

# --- 3. LOOP UTAMA (VIDEO PROCESSING) ---

# Mengucapkan selamat datang saat program siap
print(WELCOME_MESSAGE_START)

speech_thread = threading.Thread(target=speak_async, args=(WELCOME_MESSAGE_START,))
speech_thread.start()

while cap.isOpened():
    success, image = cap.read()
    if not success: continue
    
    image = cv2.flip(image, 1)
    image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    image_rgb.flags.writeable = False
    
    results = hands.process(image_rgb)
    image_rgb.flags.writeable = True
    
    detected_gesture = "Tidak Ada Tangan"

    if results.multi_hand_landmarks:
        for hand_landmarks in results.multi_hand_landmarks:
            mp_drawing.draw_landmarks(image, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            
            new_gesture_label = classify_gesture(hand_landmarks)
            detected_gesture = new_gesture_label
            
            # Ambil pesan yang sesuai
            message_to_speak = GREETING_PARTS.get(detected_gesture, detected_gesture)

            # --- LOGIKA COOLDOWN (PENUNDAAN) DIMULAI DI SINI ---
            current_time = time.time()
            
            # Cek 1: Apakah gestur yang terdeteksi valid (bukan fallback)?
            if detected_gesture not in ["Gestur Lain...", "Tidak Ada Tangan"]:
                
                # Cek 2: Apakah gestur ini berbeda dari yang terakhir diucapkan ATAU sudah melewati cooldown time?
                # Jika gesturnya sama, cooldown harus dilewati agar bisa diucapkan lagi.
                if detected_gesture != current_gesture or (current_time - last_speech_time) > COOLDOWN_TIME:
                    
                    # Cek 3: Apakah sudah melewati cooldown time?
                    if (current_time - last_speech_time) > COOLDOWN_TIME:
                        
                        print(f"Mengucapkan: {detected_gesture} -> '{message_to_speak}'")
                        
                        speech_thread = threading.Thread(target=speak_async, args=(message_to_speak,))
                        speech_thread.start()
                        
                        # Setel ulang status
                        last_speech_time = current_time # Reset timer
                        current_gesture = detected_gesture
            
            # Jika terdeteksi gestur fallback, setel ulang current_gesture
            elif detected_gesture in ["Gestur Lain...", "Tidak Ada Tangan"]:
                current_gesture = detected_gesture
            
            # Tampilkan status cooldown
            cooldown_status = max(0, COOLDOWN_TIME - (current_time - last_speech_time))
            if cooldown_status > 0.1:
                cv2.putText(image, f'COOLDOWN: {cooldown_status:.2f}s', (400, 30), cv2.FONT_HERSHEY_PLAIN, 1.5, (0, 0, 255), 2)
                
            # Tampilkan gestur di layar
            cv2.putText(image, f'Gestur: {detected_gesture}', (50, 450), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2, cv2.LINE_AA)
            cv2.putText(image, f'Ucapkan: {message_to_speak}', (50, 480), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2, cv2.LINE_AA)
    
    # Hitung dan Tampilkan FPS
    cTime = time.time()
    fps = 1 / (cTime - pTime)
    pTime = cTime
    cv2.putText(image, f'FPS: {int(fps)}', (10, 30), cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 255), 2)
    
    # Tampilkan frame
    cv2.imshow('Penerjemah Gestur Perkenalan', image)

    if cv2.waitKey(5) & 0xFF == ord('q'):
        break

# Bersihkan resources
cap.release()
cv2.destroyAllWindows()