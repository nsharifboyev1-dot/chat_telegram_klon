# app.py - Bitta faylda Telegramga o'xshash chat ilovasi

from flask import Flask, render_template_string, request, session
from flask_socketio import SocketIO, emit
import os
from datetime import datetime

# ==========================================================
# 1. FLASK VA SOCKETIO NI SOZLASH
# ==========================================================
app = Flask(__name__)
# Render.com uchun zarur bo'lgan maxfiy kalit
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'murakkab_chat_kaliti_789')
socketio = SocketIO(app)

# So'nggi xabarlarni vaqtinchalik saqlash
messages = []
MAX_MESSAGES = 50

# ==========================================================
# 2. CHAT HTML/CSS/JS (Kod ichiga joylangan shablon)
# ==========================================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="uz">
<head>
    <meta charset="UTF-8">
    <title>Telegram Klon Chat</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <script src="https://cdn.socket.io/4.7.5/socket.io.min.js"></script>
    <style>
        body { background-color: #f0f2f5; font-family: sans-serif; }
        .chat-container { height: 90vh; display: flex; flex-direction: column; }
        .chat-window { flex-grow: 1; overflow-y: scroll; padding: 15px; background-color: #fff; }
        .message-box { display: flex; margin-bottom: 10px; }
        .message-content { padding: 8px 12px; border-radius: 18px; max-width: 65%; font-size: 0.95em; position: relative; }
        .username { font-size: 0.7em; color: #65676b; margin-bottom: 2px; display: block; }
        .timestamp { font-size: 0.65em; color: #65676b; margin-top: 3px; display: block; text-align: right; }

        /* Mening xabarlarim (Telegram Moviy rang) */
        .my-message { justify-content: flex-end; }
        .my-message .message-content { 
            background-color: #007bff; 
            color: white; 
            margin-left: auto; 
            border-bottom-right-radius: 2px;
        }

        /* Boshqaning xabarlari (Kulrang) */
        .other-message { justify-content: flex-start; }
        .other-message .message-content { 
            background-color: #e4e6eb; 
            color: #1c1e21; 
            margin-right: auto; 
            border-bottom-left-radius: 2px;
        }

        .input-area { padding: 10px; border-top: 1px solid #ddd; background-color: white; }
    </style>
</head>
<body>

<div class="chat-container">
    <div id="username-prompt" class="p-3 text-center">
        <h3 class="mb-3">Chatga Kirish 💬</h3>
        <input type="text" id="username-input" class="form-control mb-2" placeholder="Ismingizni kiriting...">
        <button class="btn btn-primary" onclick="setUsername()">Chatni Boshlash</button>
    </div>

    <div id="chat-window" class="chat-window" style="display: none;">
        <div id="messages">
            {% for msg in messages %}
                <script>
                    // Serverdagi eski xabarlarni yuklash
                    displayMessage({{ msg | tojson }}, "{{ session.get('username', 'Anonim') }}");
                </script>
            {% endfor %}
        </div>
    </div>

    <div id="input-area" class="input-area" style="display: none;">
        <div class="input-group">
            <input type="text" id="message-input" class="form-control" placeholder="Xabar yozing..." aria-label="Xabar yozing">
            <button class="btn btn-success" type="button" onclick="sendMessage()">Yuborish</button>
        </div>
    </div>
</div>

<script>
    let socket;
    let currentUsername = "{{ session.get('username', '') }}";

    // 1. Foydalanuvchi nomini o'rnatish
    function setUsername() {
        const input = document.getElementById('username-input').value.trim();
        if (input) {
            fetch('/set_username', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({username: input})
            }).then(() => {
                window.location.reload(); // Sahifani yangilash
            });
        } else {
            alert('Iltimos, ism kiriting!');
        }
    }

    // 2. Chatni ishga tushirish
    if (currentUsername) {
        document.getElementById('username-prompt').style.display = 'none';
        document.getElementById('chat-window').style.display = 'flex';
        document.getElementById('input-area').style.display = 'block';

        socket = io();
        socket.on('receive_message', function(data) {
            displayMessage(data, currentUsername);
        });

        document.getElementById('message-input').addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                sendMessage();
            }
        });
    }

    // 3. Xabarni yuborish
    function sendMessage() {
        const input = document.getElementById('message-input');
        const message = input.value.trim();
        if (message && socket) {
            socket.emit('message_event', {
                'username': currentUsername,
                'message': message
            });
            input.value = ''; // Inputni tozalash
        }
    }

    // 4. Xabarni ekranda ko'rsatish
    function displayMessage(data, user) {
        const messagesDiv = document.getElementById('messages');
        const isMyMessage = data.username === user;
        
        const messageBox = document.createElement('div');
        messageBox.className = 'message-box ' + (isMyMessage ? 'my-message' : 'other-message');
        
        const messageContent = document.createElement('div');
        messageContent.className = 'message-content';
        
        messageContent.innerHTML = `
            <span class="username">${data.username}</span>
            ${data.message}
            <span class="timestamp">${data.time}</span>
        `;
        
        messageBox.appendChild(messageContent);
        messagesDiv.appendChild(messageBox);
        
        // Pastga tushirish
        messagesDiv.scrollTop = messagesDiv.scrollHeight;
    }
    
    // Sahifa yuklangandan so'ng xabarlarni pastga tushirish
    window.onload = function() {
        const messagesDiv = document.getElementById('messages');
        if (messagesDiv) {
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }
    };
</script>

</body>
</html>
"""

# ==========================================================
# 3. FLASK YO'NALISHLARI (ROUTES) VA SOCKETIO MANTIQLARI
# ==========================================================

@app.route('/')
def index():
    """Asosiy chat sahifasini yuklash."""
    # HTML shablonini yuklash va session ma'lumotlarini o'tkazish
    return render_template_string(HTML_TEMPLATE, messages=messages)

@app.route('/set_username', methods=['POST'])
def set_username():
    """Foydalanuvchi nomini Sessionga saqlash."""
    data = request.get_json()
    username = data.get('username')
    if username:
        session['username'] = username
        return {'status': 'success'}, 200
    return {'status': 'failed'}, 400

@socketio.on('message_event')
def handle_message(data):
    """Mijozdan kelgan xabarni qabul qilish."""
    username = data.get('username', 'Anonim')
    message = data.get('message', '').strip()
    
    if not message:
        return

    time_str = datetime.now().strftime('%H:%M')
    
    full_message = {
        'username': username,
        'message': message,
        'time': time_str
    }
    
    # Ma'lumotni saqlash
    messages.append(full_message)
    if len(messages) > MAX_MESSAGES:
        messages.pop(0)

    # Barcha ulangan mijozlarga xabarni tarqatish
    emit('receive_message', full_message, broadcast=True)

# ==========================================================
# 4. SERVERNI ISHGA TUSHIRISH
# ==========================================================
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    # Render.com SocketIO ni to'g'ri ishlatishi uchun 'eventlet' kerak
    socketio.run(app, host='0.0.0.0', port=port, allow_unsafe_werkzeug=True)