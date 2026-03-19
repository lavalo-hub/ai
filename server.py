from flask import Flask, request, jsonify, send_from_directory, Response
from flask_cors import CORS
import requests
import asyncio
import edge_tts
import tempfile
import os

app = Flask(__name__, static_folder='static')
CORS(app)

MISTRAL_API_KEY = "5YS4Qg9SLRMfK1gU1ueTpbER9Gt6r5f7"
MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"

GIGACHAT_CLIENT_CREDENTIALS = "MDE5ZDA1NjUtZDZmZS03YTViLTk2ZDEtZjY2MzQzM2VmM2U2OjExMDgzYWFlLTMzZjAtNDBhMy1iODlhLTI2M2JjYTgxNGVkZQ=="
GIGACHAT_AUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
GIGACHAT_API_URL = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"

gigachat_token_cache = {"token": None, "expires_at": 0}


def get_gigachat_token():
    import time
    if gigachat_token_cache["token"] and time.time() < gigachat_token_cache["expires_at"] - 60:
        return gigachat_token_cache["token"]
    response = requests.post(
        GIGACHAT_AUTH_URL,
        headers={
            "Authorization": f"Basic {GIGACHAT_CLIENT_CREDENTIALS}",
            "RqUID": "00000000-0000-0000-0000-000000000001",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={"scope": "GIGACHAT_API_PERS"},
        verify=False,
        timeout=15
    )
    response.raise_for_status()
    result = response.json()
    gigachat_token_cache["token"] = result["access_token"]
    gigachat_token_cache["expires_at"] = result.get("expires_at", 0) / 1000
    return gigachat_token_cache["token"]


@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/api/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        model = data.get('model', 'mistral-small-latest')

        if model.startswith('GigaChat'):
            token = get_gigachat_token()
            response = requests.post(
                GIGACHAT_API_URL,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": data.get("messages", []),
                    "temperature": data.get("temperature", 0.7),
                    "max_tokens": data.get("max_tokens", 2048),
                },
                verify=False,
                timeout=60
            )
            return jsonify(response.json())

        response = requests.post(
            MISTRAL_URL,
            headers={
                'Authorization': f'Bearer {MISTRAL_API_KEY}',
                'Content-Type': 'application/json'
            },
            json={
                'model': model,
                'messages': data.get('messages', []),
                'temperature': data.get('temperature', 0.7),
                'max_tokens': data.get('max_tokens', 2048),
            },
            timeout=60
        )
        return jsonify(response.json())
    except Exception as e:
        return jsonify({'error': {'message': str(e)}}), 500

@app.route('/api/tts', methods=['POST'])
def tts():
    try:
        data = request.json
        text = data.get('text', '')
        voice = data.get('voice_id', 'ru-RU-SvetlanaNeural')
        if not text:
            return jsonify({'error': 'No text'}), 400

        async def generate():
            communicate = edge_tts.Communicate(text, voice)
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
            await communicate.save(tmp.name)
            return tmp.name

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        path = loop.run_until_complete(generate())
        loop.close()

        with open(path, 'rb') as f:
            audio_data = f.read()
        os.unlink(path)

        return Response(audio_data, mimetype='audio/mpeg')
    except Exception as e:
        return jsonify({'error': {'message': str(e)}}), 500

if __name__ == '__main__':
    print("\n" + "="*50)
    print("  🐱 KotGPT 1.0")
    print("  Запущен: http://localhost:5000")
    print("  Поддержка: @kotegpt (Telegram)")
    print("="*50 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=False)
