import threading
import numpy as np
import sounddevice as sd
import tkinter as tk
from tkinter import scrolledtext
import google.generativeai as genai
import io
import os
import time
from gtts import gTTS
import pygame
from scipy.io.wavfile import write

# --- KONFİGÜRASYON ---
GEMINI_API_KEY = "AIzaSyBBRs2V8ODH03q_fqgnwcwMooPtZwkjZ48"

try:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-1.5-flash')
    chat = model.start_chat(history=[])
    # Pygame ses motorunu başlat
    pygame.mixer.init()
except Exception as e:
    print(f"BAĞLANTI HATASI: {e}")

# --- AYARLAR ---
FS = 44100
THRESHOLD = 0.1  
SMOOTHING = 150  

class JCAR_GTTS_Edition(tk.Tk):
    def __init__(self):
        super().__init__()
        self.attributes("-fullscreen", True)
        self.configure(bg="#AF4343")
        
        self.message_count = 1
        self.current_volume = 0
        self.is_processing = False
        
        self.canvas = tk.Canvas(self, bg="#000000", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        
        self.width = self.winfo_screenwidth()
        self.height = self.winfo_screenheight()
        self.cx = self.width // 2
        self.cy = self.height // 2 - 80

        self.setup_ui()
        self.update_clock()
        self.animate_orbital()
        
        threading.Thread(target=self.start_listening, daemon=True).start()

    def setup_ui(self):
        # Kapatma Tuşu
        self.exit_btn = tk.Button(self, text="✕", command=self.destroy, font=("Arial", 22),
                                 bg="#0A0036", fg="#ff4444", bd=0, activebackground="#1a1a1a")
        self.canvas.create_window(self.width * 0.98, self.height * 0.02, window=self.exit_btn, anchor="ne")

        # Saat
        self.clock_label = tk.Label(self, text="", font=("Consolas", 20), fg="#00fbff", bg="#000000")
        self.canvas.create_window(self.width * 0.02, self.height * 0.02, window=self.clock_label, anchor="nw")

        # Durum Yazısı
        self.status_label = tk.Label(self, text="J.C.A.R. ONLINE", font=("Consolas", 14), fg="#00fbff", bg="#000000")
        self.canvas.create_window(self.cx, self.cy + 250, window=self.status_label, anchor="center")

        # Sohbet Kutusu
        self.chat_display = scrolledtext.ScrolledText(self, width=115, height=12, font=("Consolas", 10), 
                                                     bg="#18176E", fg="#00fbff", borderwidth=0)
        self.canvas.create_window(self.cx, self.height * 0.82, window=self.chat_display, anchor="center")
        self.chat_display.config(state="disabled")

        # Giriş
        self.entry = tk.Entry(self, width=60, font=("Consolas", 16), bg="#111", fg="white", borderwidth=1)
        self.canvas.create_window(self.width * 0.45, self.height * 0.94, window=self.entry, anchor="center")
        self.entry.bind("<Return>", lambda e: self.send_text())

        self.send_btn = tk.Button(self, text="GÖNDER", command=self.send_text, font=("Consolas", 12, "bold"),
                                 bg="#00fbff", fg="black", width=12)
        self.canvas.create_window(self.width * 0.72, self.height * 0.94, window=self.send_btn, anchor="center")

    def animate_orbital(self):
        self.canvas.delete("orb")
        r = int(75 + (self.current_volume * SMOOTHING))
        color = "#00fbff"
        if self.is_processing: color = "#ffcc00"
        
        # Üçlü Çember Yapısı
        self.canvas.create_oval(self.cx-r, self.cy-r, self.cx+r, self.cy+r, outline=color, width=3, tags="orb")
        self.canvas.create_oval(self.cx-(r+30), self.cy-(r+30), self.cx+(r+30), self.cy+(r+30), outline="#006666", width=2, tags="orb")
        self.canvas.create_oval(self.cx-(r+60), self.cy-(r+60), self.cx+(r+60), self.cy+(r+60), outline="#002222", width=1, tags="orb")
        
        self.after(40, self.animate_orbital)

    def update_clock(self):
        self.clock_label.config(text=time.strftime("%H:%M:%S"))
        self.after(1000, self.update_clock)

    def speak(self, text):
        """gTTS ile Sesli Yanıt"""
        def _run_speak():
            try:
                tts = gTTS(text=text, lang='tr')
                filename = "jcar_temp.mp3"
                tts.save(filename)
                
                pygame.mixer.music.load(filename)
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    time.sleep(0.1)
                
                pygame.mixer.music.unload()
                if os.path.exists(filename):
                    os.remove(filename)
            except Exception as e:
                print(f"TTS Hatası: {e}")
        
        threading.Thread(target=_run_speak, daemon=True).start()

    def log(self, sender, text):
        self.chat_display.config(state="normal")
        self.chat_display.insert(tk.END, f"[{self.message_count}] {sender}: {text}\n")
        self.chat_display.see(tk.END)
        self.chat_display.config(state="disabled")
        self.message_count += 1

    def send_text(self):
        msg = self.entry.get()
        if msg and not self.is_processing:
            self.entry.delete(0, tk.END)
            self.process(msg)

    def process(self, user_input, is_audio=False):
        self.is_processing = True
        self.status_label.config(text="J.C.A.R. DÜŞÜNÜYOR...", fg="#ffcc00")
        
        def _task():
            try:
                if is_audio:
                    response = chat.send_message([{"mime_type": "audio/wav", "data": user_input}])
                else:
                    response = chat.send_message(user_input)
                    self.log("USER", user_input)

                self.log("J.C.A.R.", response.text)
                self.speak(response.text)
            except Exception as e:
                self.log("SİSTEM", f"Hata: {str(e)}")
            
            self.status_label.config(text="J.C.A.R. AKTİF", fg="#00fbff")
            self.is_processing = False
        
        threading.Thread(target=_task, daemon=True).start()

    def start_listening(self):
        def callback(indata, frames, time, status):
            self.current_volume = np.linalg.norm(indata)
        
        try:
            with sd.InputStream(callback=callback, channels=1, samplerate=FS):
                while True:
                    if self.current_volume > THRESHOLD and not self.is_processing:
                        self.status_label.config(text="DİNLİYOR...", fg="#ff4444")
                        rec = sd.rec(int(4 * FS), samplerate=FS, channels=1)
                        sd.wait()
                        buf = io.BytesIO()
                        write(buf, FS, rec)
                        self.process(buf.getvalue(), is_audio=True)
                    time.sleep(0.1)
        except Exception as e:
            print(f"Mikrofon Hatası: {e}")

if __name__ == "__main__":
    app = JCAR_GTTS_Edition()
    app.mainloop()