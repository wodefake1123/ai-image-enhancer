"""
AI Image Enhancer - Production Version for Render.com
"""
import os
import base64
import json
import requests
import time
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import io
from PIL import Image
import uuid
import cv2
import numpy as np

app = Flask(__name__)
CORS(app)

# 涓存椂鏂囦欢澶?TEMP_DIR = '/tmp/enhancer' if os.path.exists('/tmp') else 'temp'
os.makedirs(TEMP_DIR, exist_ok=True)

# ==================== CLIPDROP API ====================

def enhance_with_clipdrop(image_bytes):
    """
    Clipdrop API - 鐪熸鐨?AI 瓒呭垎杈ㄧ巼
    """
    api_key = os.environ.get('CLIPDROP_API_KEY')
    if not api_key:
        return None, "CLIPDROP_API_KEY not configured"
    
    try:
        response = requests.post(
            'https://clipdrop-api.co/enhance/render',
            files={'image': image_bytes},
            headers={'x-api-key': api_key},
            timeout=60
        )
        if response.status_code == 200:
            return response.content, None
        elif response.status_code == 429:
            return None, "API rate limit exceeded. Please try again later."
        else:
            return None, f"API error: {response.status_code}"
    except requests.exceptions.Timeout:
        return None, "Request timeout. Please try again."
    except Exception as e:
        return None, str(e)

# ==================== OpenCV 鏈湴澧炲己 ====================

def local_enhance_opencv(image_bytes, mode='enhance'):
    """
    OpenCV 鏈湴澧炲己锛堝鐢ㄦ柟妗堬級
    """
    try:
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            return None, "Cannot decode image"
        
        if mode == 'sharpen':
            kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
            enhanced = cv2.filter2D(img, -1, kernel)
        elif mode == 'denoise':
            enhanced = cv2.fastNlMeansDenoisingColored(img, None, 10, 10, 7, 21)
        elif mode == 'upscale':
            enhanced = cv2.resize(img, (img.shape[1]*2, img.shape[0]*2), interpolation=cv2.INTER_CUBIC)
        elif mode == 'enhance':
            kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
            img = cv2.filter2D(img, -1, kernel)
            lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
            l = clahe.apply(l)
            enhanced = cv2.merge([l, a, b])
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)
        else:
            enhanced = img
        
        _, buffer = cv2.imencode('.png', enhanced)
        return buffer.tobytes(), None
    except Exception as e:
        return None, str(e)

# ==================== Flask 璺敱 ====================

@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>AI Image Enhancer</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body {
                font-family: 'Segoe UI', system-ui, sans-serif;
                background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
                min-height: 100vh;
                color: #fff;
                padding: 40px 20px;
            }
            .container { max-width: 900px; margin: 0 auto; }
            h1 {
                text-align: center;
                font-size: 2.5rem;
                margin-bottom: 10px;
                background: linear-gradient(90deg, #00d4ff, #9b59b6);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }
            .subtitle { text-align: center; color: #888; margin-bottom: 40px; }
            
            .upload-area {
                background: rgba(255,255,255,0.05);
                border: 2px dashed rgba(255,255,255,0.2);
                border-radius: 20px;
                padding: 60px;
                text-align: center;
                cursor: pointer;
                transition: all 0.3s;
                margin-bottom: 30px;
            }
            .upload-area:hover { border-color: #00d4ff; background: rgba(0,212,255,0.1); }
            .upload-icon { font-size: 4rem; margin-bottom: 20px; }
            .upload-text { font-size: 1.2rem; margin-bottom: 10px; }
            .upload-hint { color: #888; font-size: 0.9rem; }
            #fileInput { display: none; }
            
            .preview { display: none; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 30px; }
            .preview.active { display: grid; }
            .preview-box {
                background: rgba(0,0,0,0.3);
                border-radius: 16px;
                overflow: hidden;
            }
            .preview-box h3 {
                padding: 15px;
                background: rgba(0,0,0,0.5);
                font-size: 0.9rem;
            }
            .preview-box img { width: 100%; display: block; }
            
            .controls {
                background: rgba(255,255,255,0.05);
                border-radius: 16px;
                padding: 25px;
                margin-bottom: 20px;
            }
            .controls h3 { margin-bottom: 15px; font-size: 1rem; }
            .mode-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
            .mode-btn {
                padding: 12px 20px;
                border: 1px solid rgba(255,255,255,0.2);
                background: rgba(255,255,255,0.05);
                border-radius: 10px;
                color: #fff;
                cursor: pointer;
                transition: all 0.3s;
                font-size: 0.95rem;
            }
            .mode-btn:hover { border-color: #00d4ff; }
            .mode-btn.active { background: rgba(0,212,255,0.2); border-color: #00d4ff; }
            
            .enhance-btn {
                width: 100%;
                padding: 18px;
                font-size: 1.2rem;
                font-weight: bold;
                background: linear-gradient(90deg, #00d4ff, #9b59b6);
                border: none;
                border-radius: 12px;
                color: #fff;
                cursor: pointer;
                transition: all 0.3s;
            }
            .enhance-btn:hover { transform: scale(1.02); box-shadow: 0 10px 30px rgba(0,212,255,0.3); }
            .enhance-btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
            
            .loading { display: none; text-align: center; padding: 40px; }
            .loading.active { display: block; }
            .spinner {
                width: 50px;
                height: 50px;
                border: 3px solid rgba(0,212,255,0.2);
                border-top-color: #00d4ff;
                border-radius: 50%;
                animation: spin 1s linear infinite;
                margin: 0 auto 20px;
            }
            @keyframes spin { to { transform: rotate(360deg); } }
            
            .download-btn {
                display: none;
                width: 100%;
                padding: 15px;
                font-size: 1rem;
                background: linear-gradient(90deg, #2ecc71, #27ae60);
                border: none;
                border-radius: 10px;
                color: #fff;
                cursor: pointer;
                text-decoration: none;
                text-align: center;
            }
            .download-btn.active { display: block; }
            
            .api-status {
                margin-top: 20px;
                padding: 15px;
                background: rgba(255,255,255,0.05);
                border-radius: 10px;
                text-align: center;
                font-size: 0.9rem;
            }
            .api-status.success { color: #2ecc71; }
            .api-status.warning { color: #f39c12; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>AI Image Enhancer</h1>
            <p class="subtitle">Powered by AI Super Resolution</p>
            
            <div class="upload-area" id="uploadArea">
                <div class="upload-icon"></div>
                <p class="upload-text">Click or drag image here</p>
                <p class="upload-hint">JPG, PNG, WebP supported - Max 10MB</p>
                <input type="file" id="fileInput" accept="image/jpeg,image/png,image/webp">
            </div>
            
            <div class="preview" id="preview">
                <div class="preview-box">
                    <h3>Original</h3>
                    <img id="originalImg" src="" alt="Original">
                </div>
                <div class="preview-box">
                    <h3>Enhanced</h3>
                    <img id="enhancedImg" src="" alt="Enhanced">
                </div>
            </div>
            
            <div class="controls" id="controls" style="display:none;">
                <h3>Enhancement Mode</h3>
                <div class="mode-grid">
                    <button class="mode-btn active" data-mode="clipdrop">AI Ultra (Clipdrop)</button>
                    <button class="mode-btn" data-mode="enhance">OpenCV Enhance</button>
                    <button class="mode-btn" data-mode="upscale">2x Upscale</button>
                    <button class="mode-btn" data-mode="sharpen">Sharpen</button>
                </div>
            </div>
            
            <button class="enhance-btn" id="enhanceBtn" style="display:none;">
                Start Enhancement
            </button>
            
            <div class="loading" id="loading">
                <div class="spinner"></div>
                <p>AI is enhancing your image...</p>
            </div>
            
            <a class="download-btn" id="downloadBtn" download="enhanced.png">
                Download Enhanced Image
            </a>
            
            <div class="api-status" id="apiStatus">
                Checking API status...
            </div>
        </div>
        
        <script>
            let currentMode = 'clipdrop';
            let currentFile = null;
            
            // Check API status
            fetch('/api/status').then(r => r.json()).then(d => {
                const el = document.getElementById('apiStatus');
                el.textContent = d.message;
                el.className = 'api-status ' + d.status;
            });
            
            document.getElementById('uploadArea').onclick = () => document.getElementById('fileInput').click();
            
            document.getElementById('fileInput').onchange = function(e) {
                if (e.target.files[0]) handleFile(e.target.files[0]);
            };
            
            document.getElementById('uploadArea').ondragover = e => { e.preventDefault(); e.target.style.borderColor = '#00d4ff'; };
            document.getElementById('uploadArea').ondragleave = e => { e.target.style.borderColor = ''; };
            document.getElementById('uploadArea').ondrop = e => {
                e.preventDefault();
                e.target.style.borderColor = '';
                if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
            };
            
            function handleFile(file) {
                if (file.size > 10 * 1024 * 1024) { alert('File too large!'); return; }
                currentFile = file;
                
                const reader = new FileReader();
                reader.onload = e => {
                    document.getElementById('originalImg').src = e.target.result;
                    document.getElementById('enhancedImg').src = e.target.result;
                    document.getElementById('preview').classList.add('active');
                    document.getElementById('controls').style.display = 'block';
                    document.getElementById('enhanceBtn').style.display = 'block';
                    document.getElementById('downloadBtn').classList.remove('active');
                };
                reader.readAsDataURL(file);
            }
            
            document.querySelectorAll('.mode-btn').forEach(btn => {
                btn.onclick = () => {
                    document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
                    btn.classList.add('active');
                    currentMode = btn.dataset.mode;
                };
            });
            
            document.getElementById('enhanceBtn').onclick = async () => {
                if (!currentFile) return;
                
                document.getElementById('enhanceBtn').disabled = true;
                document.getElementById('loading').classList.add('active');
                
                const formData = new FormData();
                formData.append('image', currentFile);
                formData.append('mode', currentMode);
                
                try {
                    const resp = await fetch('/enhance', { method: 'POST', body: formData });
                    const data = await resp.json();
                    
                    if (data.success) {
                        document.getElementById('enhancedImg').src = 'data:image/png;base64,' + data.image;
                        document.getElementById('downloadBtn').href = 'data:image/png;base64,' + data.image;
                        document.getElementById('downloadBtn').classList.add('active');
                    } else {
                        alert('Error: ' + data.error);
                    }
                } catch (e) {
                    alert('Request failed: ' + e);
                }
                
                document.getElementById('enhanceBtn').disabled = false;
                document.getElementById('loading').classList.remove('active');
            };
        </script>
    </body>
    </html>
    '''

@app.route('/api/status')
def api_status():
    """妫€鏌?API 鐘舵€?""
    api_key = os.environ.get('CLIPDROP_API_KEY')
    if api_key:
        return jsonify({'status': 'success', 'message': 'AI (Clipdrop) API: Active'})
    else:
        return jsonify({'status': 'warning', 'message': 'Using OpenCV fallback mode (no API key configured)'})

@app.route('/enhance', methods=['POST'])
def enhance_image():
    """澶勭悊鍥剧墖澧炲己璇锋眰"""
    if 'image' not in request.files:
        return jsonify({'success': False, 'error': 'No image provided'})
    
    file = request.files['image']
    mode = request.form.get('mode', 'clipdrop')
    
    image_bytes = file.read()
    
    # 浼樺厛浣跨敤 Clipdrop
    if mode == 'clipdrop':
        result, error = enhance_with_clipdrop(image_bytes)
        if error:
            # 濡傛灉 Clipdrop 澶辫触锛岃嚜鍔ㄩ檷绾у埌 OpenCV
            result, error = local_enhance_opencv(image_bytes, 'enhance')
    else:
        result, error = local_enhance_opencv(image_bytes, mode)
    
    if error:
        return jsonify({'success': False, 'error': error})
    
    image_base64 = base64.b64encode(result).decode('utf-8')
    return jsonify({'success': True, 'image': image_base64})

@app.route('/health')
def health():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
