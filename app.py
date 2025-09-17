import os
import json
import tempfile
from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename
import subprocess
import threading
import time

# STT imports (whisper/vosk)
try:
    import whisper
    WHISPER_AVAILABLE = True
    # Carrega modelo pequeno por padrão
    whisper_model = whisper.load_model("base")
except Exception:
    WHISPER_AVAILABLE = False
    whisper_model = None

try:
    from vosk import Model, KaldiRecognizer
    import wave
    import json as vosk_json
    VOSK_AVAILABLE = True
    # Tenta carregar modelo VOSK (você precisa baixar um modelo)
    vosk_model_path = "models/vosk-model-pt-br-0.3"
    if os.path.exists(vosk_model_path):
        vosk_model = Model(vosk_model_path)
    else:
        VOSK_AVAILABLE = False
        vosk_model = None
except Exception:
    VOSK_AVAILABLE = False
    vosk_model = None

# Automation & TTS
import pyautogui
import pyttsx3
from fuzzywuzzy import process

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Load intents
with open('intents.json', 'r', encoding='utf-8') as f:
    intents = json.load(f)['intents']

# Simple helper: match phrase to intent via fuzzy matching
def match_intent(text):
    text = text.lower()
    candidates = []
    for intent in intents:
        for p in intent['patterns']:
            # remove placeholders like {site} or {texto} for matching
            pattern = p.replace('{site}','').replace('{texto}','').strip()
            if pattern:
                score = process.extractOne(text, [pattern])[1]
                candidates.append((score, intent, p))
    
    best = max(candidates, key=lambda x: x[0]) if candidates else None
    if best and best[0] > 60:
        return best[1], best[2]
    return None, None

# Action implementations
def open_chrome():
    possible_paths = [
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe")
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            subprocess.Popen([path])
            return "Chrome aberto com sucesso!"
    
    return "Não foi possível encontrar o Chrome."

def open_url(url):
    try:
        subprocess.run(["start", url], shell=True)
        return f"Abrindo site: {url}"
    except Exception as e:
        return f"Erro ao abrir site: {str(e)}"

def open_downloads():
    try:
        downloads_path = os.path.expanduser("~/Downloads")
        subprocess.run(["explorer", downloads_path])
        return "Pasta Downloads aberta!"
    except Exception as e:
        return f"Erro ao abrir Downloads: {str(e)}"

def type_text(text):
    try:
        pyautogui.typewrite(text, interval=0.05)
        return f"Texto digitado: {text}"
    except Exception as e:
        return f"Erro ao digitar: {str(e)}"

def close_window():
    try:
        pyautogui.hotkey('alt', 'f4')
        return "Janela fechada!"
    except Exception as e:
        return f"Erro ao fechar janela: {str(e)}"

def volume_up():
    try:
        subprocess.run(["nircmd.exe", "changesysvolume", "2000"], shell=True)
        return "Volume aumentado!"
    except Exception:
        # Alternativa usando pyautogui
        pyautogui.press('volumeup')
        pyautogui.press('volumeup')
        return "Volume aumentado!"

def volume_down():
    try:
        subprocess.run(["nircmd.exe", "changesysvolume", "-2000"], shell=True)
        return "Volume diminuído!"
    except Exception:
        # Alternativa usando pyautogui
        pyautogui.press('volumedown')
        pyautogui.press('volumedown')
        return "Volume diminuído!"

# Specific site functions
def open_video_generator():
    try:
        subprocess.run(["start", "https://www.canva.com/pt_br/criar/videos/"], shell=True)
        return f"Abrindo gerador de vídeo: Canva"
    except Exception as e:
        return f"Erro ao abrir gerador de vídeo: {str(e)}"

def open_email():
    try:
        subprocess.run(["start", "https://gmail.com"], shell=True)
        return "Abrindo Gmail"
    except Exception as e:
        return f"Erro ao abrir email: {str(e)}"

def open_youtube():
    try:
        subprocess.run(["start", "https://www.youtube.com"], shell=True)
        return "Abrindo YouTube"
    except Exception as e:
        return f"Erro ao abrir YouTube: {str(e)}"

def open_whatsapp():
    try:
        subprocess.run(["start", "https://web.whatsapp.com"], shell=True)
        return "Abrindo WhatsApp Web"
    except Exception as e:
        return f"Erro ao abrir WhatsApp: {str(e)}"

def open_facebook():
    try:
        subprocess.run(["start", "https://www.facebook.com"], shell=True)
        return "Abrindo Facebook"
    except Exception as e:
        return f"Erro ao abrir Facebook: {str(e)}"

def open_google():
    try:
        subprocess.run(["start", "https://www.google.com.br"], shell=True)
        return "Abrindo Google"
    except Exception as e:
        return f"Erro ao abrir Google: {str(e)}"

def open_netflix():
    try:
        subprocess.run(["start", "https://www.netflix.com"], shell=True)
        return "Abrindo Netflix"
    except Exception as e:
        return f"Erro ao abrir Netflix: {str(e)}"

# Mapeamento customizável de sites
SITE_MAP = {
    # Trabalho/Produtividade
    "gerador de video": "https://www.canva.com/pt_br/criar/videos/",
    "canva": "https://www.canva.com/pt_br/",
    "editor de foto": "https://www.canva.com/pt_br/fotos/editor/",
    "clipchamp": "https://clipchamp.com/pt-br/",
    "kapwing": "https://www.kapwing.com/",
    
    # Comunicação
    "gmail": "https://gmail.com",
    "email": "https://gmail.com", 
    "whatsapp": "https://web.whatsapp.com",
    "telegram": "https://web.telegram.org",
    "discord": "https://discord.com/app",
    
    # Entretenimento
    "youtube": "https://www.youtube.com",
    "netflix": "https://www.netflix.com",
    "spotify": "https://open.spotify.com",
    "twitch": "https://www.twitch.tv",
    
    # Redes Sociais
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "twitter": "https://twitter.com",
    "linkedin": "https://www.linkedin.com",
    
    # Utilitários
    "google": "https://www.google.com.br",
    "tradutor": "https://translate.google.com",
    "clima": "https://weather.com",
    "mapas": "https://maps.google.com",
    
    # Compras
    "mercado livre": "https://www.mercadolivre.com.br",
    "amazon": "https://www.amazon.com.br",
    "alibaba": "https://pt.aliexpress.com",
}

def open_smart_url(query):
    """Função inteligente que tenta encontrar o site baseado na consulta"""
    query_lower = query.lower()
    
    # Primeiro, tenta match exato no mapeamento
    if query_lower in SITE_MAP:
        url = SITE_MAP[query_lower]
        site_name = query_lower.title()
    else:
        # Tenta match parcial (fuzzy)
        matches = []
        for key in SITE_MAP.keys():
            if query_lower in key or key in query_lower:
                matches.append((key, SITE_MAP[key]))
        
        if matches:
            # Pega o melhor match
            best_match = max(matches, key=lambda x: len(x[0]))
            url = best_match[1]
            site_name = best_match[0].title()
        else:
            # Se não encontrou, trata como URL direta ou pesquisa Google
            if "." in query_lower:
                if not query_lower.startswith('http'):
                    url = 'https://' + query_lower
                else:
                    url = query_lower
                site_name = query
            else:
                # Pesquisa no Google
                url = f"https://www.google.com.br/search?q={query.replace(' ', '+')}"
                site_name = f"Pesquisa: {query}"
    
    try:
        subprocess.run(["start", url], shell=True)
        return f"Abrindo {site_name}"
    except Exception as e:
        return f"Erro ao abrir site: {str(e)}"

# Map actions to functions
ACTION_MAP = {
    'open_chrome': open_chrome,
    'open_url': open_url,
    'open_downloads': open_downloads,
    'type_text': type_text,
    'close_window': close_window,
    'volume_up': volume_up,
    'volume_down': volume_down,
    'open_video_generator': open_video_generator,
    'open_email': open_email,
    'open_youtube': open_youtube,
    'open_whatsapp': open_whatsapp,
    'open_facebook': open_facebook,
    'open_google': open_google,
    'open_netflix': open_netflix,
}

# TTS setup
def speak(text):
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print(f"Erro no TTS: {e}")

# STT functions
def transcribe_whisper(audio_path):
    if not WHISPER_AVAILABLE or not whisper_model:
        return None
    try:
        result = whisper_model.transcribe(audio_path, language="pt")
        return result["text"].strip()
    except Exception as e:
        print(f"Erro Whisper: {e}")
        return None

def transcribe_vosk(audio_path):
    if not VOSK_AVAILABLE or not vosk_model:
        return None
    try:
        rec = KaldiRecognizer(vosk_model, 16000)
        wf = wave.open(audio_path, 'rb')
        
        final_text = ''
        while True:
            data = wf.readframes(4000)
            if len(data) == 0:
                break
            if rec.AcceptWaveform(data):
                res = json.loads(rec.Result())
                final_text += ' ' + res.get('text', '')
        
        res = json.loads(rec.FinalResult())
        final_text += ' ' + res.get('text', '')
        
        wf.close()
        return final_text.strip()
    except Exception as e:
        print(f"Erro VOSK: {e}")
        return None

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/upload', methods=['POST'])
def upload():
    if 'audio' not in request.files:
        return jsonify({'success': False, 'error': 'Nenhum arquivo enviado.'}), 400
    
    f = request.files['audio']
    if f.filename == '':
        return jsonify({'success': False, 'error': 'Nenhum arquivo selecionado.'}), 400
    
    filename = secure_filename(f.filename)
    if not filename.endswith('.wav'):
        filename += '.wav'
    
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    f.save(save_path)
    
    # Transcription
    transcription = None
    
    # Try VOSK first, then Whisper
    if VOSK_AVAILABLE:
        transcription = transcribe_vosk(save_path)
    
    if not transcription and WHISPER_AVAILABLE:
        transcription = transcribe_whisper(save_path)
    
    if not transcription:
        transcription = ""
    
    # Interpret intent
    intent, pattern = match_intent(transcription)
    response_text = ''
    
    if intent:
        action_name = intent['action']
        func = ACTION_MAP.get(action_name)
        
        if func:
            # Extract placeholders if present
            if '{site}' in pattern:
                # Extração inteligente de site
                words = transcription.split()
                if words:
                    # Para comandos como "abrir {site}", pega tudo depois da palavra-chave
                    trigger_words = ['abrir', 'abre', 'vai', 'para']
                    site_part = transcription.lower()
                    
                    for trigger in trigger_words:
                        if trigger in site_part:
                            idx = site_part.find(trigger)
                            site_part = site_part[idx+len(trigger):].strip()
                            break
                    
                    # Remove palavras conectoras comuns
                    site_part = site_part.replace('o ', '').replace('a ', '').replace('para ', '')
                    
                    response_text = open_smart_url(site_part)
                else:
                    response_text = "Não consegui identificar o site."
            elif '{texto}' in pattern:
                # Everything after keyword 'digitar' (naive)
                marker = 'digitar'
                if marker in transcription.lower():
                    idx = transcription.lower().find(marker)
                    text_to_type = transcription[idx+len(marker):].strip()
                else:
                    text_to_type = transcription
                response_text = func(text_to_type)
            else:
                response_text = func()
            
            # Speak response in separate thread to avoid blocking
            threading.Thread(target=speak, args=(response_text,), daemon=True).start()
        else:
            response_text = 'Ação desconhecida.'
    else:
        response_text = 'Não entendi o comando.'
        threading.Thread(target=speak, args=(response_text,), daemon=True).start()
    
    # Clean up audio file
    try:
        os.remove(save_path)
    except:
        pass
    
    return jsonify({
        'success': True,
        'transcription': transcription,
        'intent': intent['tag'] if intent else None,
        'response': response_text
    })

if __name__ == '__main__':
    print("=== AssistenteVoz - Iniciando servidor ===")
    print(f"Whisper disponível: {WHISPER_AVAILABLE}")
    print(f"VOSK disponível: {VOSK_AVAILABLE}")
    print("Acesse: http://127.0.0.1:5000")
    app.run(host='127.0.0.1', port=5000, debug=True)