import tkinter as tk
from tkinter import scrolledtext
import threading
import requests
import speech_recognition as sr
from gtts import gTTS
import tempfile
import pygame
from os import path, system, remove
import os, webbrowser, subprocess, re


conversation_history = [
    {"role": "system", "content": "You are Jarvis, a helpful assistant. Always reply shortly and clearly."}
]

_current_audio = {"thread": None, "filename": None, "playing": False}
_audio_lock = threading.Lock()

def _play_audio_file(filename):
    try:
        pygame.mixer.init(frequency=28665)
        pygame.mixer.music.load(filename)
        with _audio_lock:
            _current_audio["playing"] = True
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            # small sleep so loop doesn't hog CPU
            pygame.time.Clock().tick(30)
        pygame.mixer.quit()
    except Exception as e:
        print("Audio playback error:", e)
    finally:
        with _audio_lock:
            _current_audio["playing"] = False
            # remove file if exists
            try:
                if _current_audio["filename"] and path.exists(_current_audio["filename"]):
                    remove(_current_audio["filename"])
            except Exception:
                pass
            _current_audio["filename"] = None
            _current_audio["thread"] = None

def speak(text, lang="en"):
    """
    Convert text to speech and play it in a background thread.
    Use stop_speaking() to interrupt playback.
    """
    # create trimmed final_text (keep your sentence-length logic)
    sentences = text.split(". ")
    short_sentences = []
    for sentence in sentences:
        words = sentence.split()
        if len(words) > 25:
            short_sentences.append(" ".join(words[:25]) + "...")
        else:
            short_sentences.append(sentence)
    final_text = ". ".join(short_sentences)


    try:
        tts = gTTS(text=final_text, lang=lang)
    except Exception as e:
        print("gTTS error:", e)
        return


    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
        filename = fp.name
        try:
            tts.save(filename)
        except Exception as e:
            print("Failed to save TTS:", e)
            try:
                remove(filename)
            except:
                pass
            return


    stop_speaking()

    # start playback thread
    thread = threading.Thread(target=_play_audio_file, args=(filename,), daemon=True)
    with _audio_lock:
        _current_audio["thread"] = thread
        _current_audio["filename"] = filename
        _current_audio["playing"] = False
    thread.start()

def stop_speaking():
    """Stop any current audio playback immediately."""
    with _audio_lock:
        if _current_audio.get("playing") and pygame.mixer.get_init():
            try:
                pygame.mixer.music.stop()
                pygame.mixer.quit()
            except Exception:
                pass

        fname = _current_audio.get("filename")
        _current_audio["playing"] = False
        _current_audio["thread"] = None
        _current_audio["filename"] = None
    if fname:
        try:
            if path.exists(fname):
                remove(fname)
        except Exception:
            pass


def listen():
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        # show "listening..." only once
        text_area.config(state=tk.NORMAL)
        text_area.insert(tk.END, "🎤 Listening...\n")
        text_area.yview(tk.END)
        text_area.config(state=tk.DISABLED)

        recognizer.adjust_for_ambient_noise(source)
        audio = recognizer.listen(source, phrase_time_limit=8)

    try:
        command = recognizer.recognize_google(audio)

        # replace the "listening..." line with user speech
        text_area.config(state=tk.NORMAL)
        text_area.delete("end-2l", "end-1l")
        text_area.insert(tk.END, f"🧑 You: {command}\n")
        text_area.config(state=tk.DISABLED)

        return command
    except:
        text_area.config(state=tk.NORMAL)
        text_area.delete("end-2l", "end-1l")
        text_area.insert(tk.END, "❌ Didn't catch that.\n")
        text_area.config(state=tk.DISABLED)
        return None



APP_PATHS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "file explorer": "explorer.exe",
    "chrome": "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "vlc": "C:/Program Files/VideoLAN/VLC/vlc.exe",
    "whatsapp":"C:/Users/<YOUR_USERNAME>/AppData/Local/WhatsApp/WhatsApp.exe"
}

USERNAME = "syam"


def open_windows_app(path, fallback=None):
    """Try opening app, fallback can be a shell command"""
    try:
        # If exe exists, use it
        if os.path.exists(path):
            subprocess.Popen(path, shell=True)
        elif fallback:
            os.system(fallback)
        else:
            return False
        return True
    except Exception as e:
        print(f"Error opening {path}: {e}")
        return False

def handle_commands(command):
    command = command.lower()

    if "open" in command:
        match = re.search(r"open (.+)", command)
        if match:
            target = match.group(1).strip()

            # --- Check apps first ---
            for app, path in APP_PATHS.items():
                if app in target:
                    if app == "calculator":
                        if open_windows_app(path, fallback="start calc"):
                            return f"Opening {app}"
                    elif app == "whatsapp":
                        if open_windows_app(path, fallback="start whatsapp://"):
                            return f"Opening {app}"
                    elif app == "file explorer":
                        if open_windows_app(path, fallback="start explorer"):
                            return f"Opening {app}"
                    else:
                        if open_windows_app(path):
                            return f"Opening {app}"

                    return f"Sorry, I couldn't open {app}."

            # --- If it's a website ---
            if "." in target:
                if not target.startswith("http"):
                    target = "https://" + target
                webbrowser.open(target)
                return f"Opening website {target}"

            return f"Sorry, I don’t know how to open {target} yet."

    return None




def ask_deepseek(prompt):
    conversation_history.append({"role": "user", "content": prompt})
    headers = {
        "Authorization": "Bearer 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",
        "Content-Type": "application/json"
    }
    payload = {"model": "deepseek/deepseek-chat", "messages": conversation_history}
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload)
        reply = resp.json()["choices"][0]["message"]["content"].strip()
    except:
        reply = "Error connecting to AI."
    conversation_history.append({"role": "assistant", "content": reply})
    return reply




def perform_task(command):
    command = command.lower()


    url_pattern = r"(https?://[^\s]+|[a-zA-Z0-9-]+\.(com|org|net|in|io|gov|edu))"
    match = re.search(url_pattern, command)
    if match:
        url = match.group(0)
        if not url.startswith("http"):
            url = "https://" + url
        webbrowser.open(url)
        return f"Opening {url}"


    if command.startswith("open "):
        target = command.replace("open ", "").strip()


        try:
            subprocess.Popen(target)
            return f"Opening {target}"
        except FileNotFoundError:
            pass  # try as website next

        # Try as website
        web_url = f"https://{target}.com"
        webbrowser.open(web_url)
        return f"Opening {target} in browser."


    if "shutdown" in command:
        system("shutdown /s /t 1")
        return "Shutting down your system."
    elif "restart" in command:
        system("shutdown /r /t 1")
        return "Restarting your system."
    elif "log out" in command or "sign out" in command:
        system("shutdown -l")
        return "Logging out."

    return None





def append_text(msg):
    text_area.config(state=tk.NORMAL)
    index = text_area.index(tk.END)   # save current insert position
    text_area.insert(tk.END, msg + "\n")
    text_area.yview(tk.END)
    text_area.config(state=tk.DISABLED)
    return index
def type_text(widget, text, prefix="Jarvis: ", delay=50):
    """
    Animates typing of text in the chat area like ChatGPT.
    widget: Tkinter text area
    text: string to type
    prefix: who is speaking (e.g., "Jarvis: ")
    delay: typing speed in ms (smaller = faster)
    """
    widget.config(state=tk.NORMAL)
    widget.insert(tk.END, prefix)
    widget.config(state=tk.DISABLED)

    def animate(i=0):
        if i < len(text):
            widget.config(state=tk.NORMAL)
            widget.insert(tk.END, text[i])
            widget.yview(tk.END)
            widget.config(state=tk.DISABLED)
            widget.after(delay, animate, i + 1)

    animate()

def run_jarvis():


    command = listen()
    if not command:
        return


    if any(x in command.lower() for x in ["exit", "quit", "bye"]):

        speak("Goodbye!")
        root.quit()
        return

    task_reply = perform_task(command)
    if task_reply:
        append_text("Jarvis: " + task_reply + "\n")
        speak(task_reply)
        return

    # Otherwise ask AI
    action_reply = handle_commands(command)
    if action_reply:
        append_text("Jarvis: " + action_reply + "\n")

        speak(action_reply)
    else:
        reply = ask_deepseek(command)

        # Clean unwanted symbols before speaking
        reply_clean = re.sub(r"[*_`~]", "", reply)  # removes **, __, `, ~
        reply_clean = re.sub(r"\[.*?\]\(.*?\)", "", reply_clean)  # removes [links](url)

        type_text(text_area, reply + "\n")  # show original reply in chat
        threading.Thread(target=speak, args=(reply_clean,), daemon=True).start()  # speak only clean text


def start_listening():
    threading.Thread(target=run_jarvis).start()

# Tkinter GUI
root = tk.Tk()
root.title("Jarvis Assistant")
root.attributes("-fullscreen", True)   # full screen
root.configure(bg="#121212")           # dark background
   # make sure this import is at the top

# create video label first




text_area = scrolledtext.ScrolledText(
    root, wrap=tk.WORD, width=80, height=25,
    state=tk.DISABLED,
    bg="#1e1e1e",foreground="white"
, insertbackground="white",
    font=("Consolas", 12)
)
text_area.pack(padx=20, pady=20, fill=tk.BOTH, expand=True)


# Main control buttons
btn_style = {"width": 16, "font": ("Arial", 12, "bold"), "fg": "white"}

btn_listen = tk.Button(root, text="🎤 Speak", command=start_listening,
                       bg="#2962FF", **btn_style)
btn_listen.pack(pady=10, side=tk.LEFT, padx=10)

btn_listen_again = tk.Button(root, text="🔁 Listen Again", command=start_listening,
                             bg="#00C853", **btn_style)
btn_listen_again.pack(pady=10, side=tk.LEFT, padx=10)

btn_stop = tk.Button(root, text="⏹ Stop Speaking", command=stop_speaking,
                     bg="#FFD600", **{**btn_style, "fg": "black"})

btn_stop.pack(pady=10, side=tk.LEFT, padx=10)

btn_exit = tk.Button(root, text="❌ Exit", command=root.quit,
                     bg="#D50000", **btn_style)
btn_exit.pack(pady=10, side=tk.LEFT, padx=10)
text_area.lift()
btn_listen.lift()
btn_listen_again.lift()
btn_stop.lift()
btn_exit.lift()

append_text("🤖 Jarvis is ready...\n")
speak("Hello, I am Jarvis. How can I help you?")

root.mainloop()
