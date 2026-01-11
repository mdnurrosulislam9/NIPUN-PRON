"""
=============================================================================
PROJECT: Universal Video Site (YouTube + MP4 + Vimeo)
AUTHOR: AI Assistant
DESCRIPTION: A robust video platform that supports multiple video sources.
             - Auto-detects YouTube vs Native MP4 vs Generic Iframes.
             - Long Press (5s) Admin Security.
             - Custom Thumbnail Support.
             - Beautiful Dark UI.
=============================================================================
"""

import os
import sqlite3
import re
from flask import Flask, render_template_string, request, redirect, url_for, flash

# ==========================================
# 1. SETUP & CONFIGURATION
# ==========================================
app = Flask(__name__)
app.secret_key = 'universal_secret_key_2024'
DB_NAME = 'universal_videos.db'

# ==========================================
# 2. DATABASE HANDLER
# ==========================================
def init_db():
    """Initializes database with support for video types and thumbnails."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            original_url TEXT NOT NULL,
            processed_url TEXT NOT NULL,
            thumbnail_url TEXT,
            source_type TEXT DEFAULT 'iframe',  -- 'youtube', 'native', 'iframe'
            views INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

# ==========================================
# 3. SMART LINK PROCESSOR (The Brain)
# ==========================================
def process_video_data(url, custom_thumb=None):
    """
    Analyzes the URL and returns:
    1. Processed URL (Embed friendly)
    2. Source Type (youtube/native/iframe)
    3. Thumbnail URL
    """
    
    # CASE 1: YOUTUBE
    yt_regex = r"(?:https?:\/\/)?(?:www\.)?(?:youtube\.com\/(?:[^\/\n\s]+\/\S+\/|(?:v|e(?:mbed)?)\/|\S*?[?&]v=)|youtu\.be\/)([a-zA-Z0-9_-]{11})"
    yt_match = re.search(yt_regex, url)
    
    if yt_match:
        video_id = yt_match.group(1)
        processed_url = f"https://www.youtube.com/embed/{video_id}"
        # Use YouTube thumb if user didn't provide one
        final_thumb = custom_thumb if custom_thumb else f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"
        return processed_url, 'youtube', final_thumb

    # CASE 2: DIRECT VIDEO FILE (.mp4, .webm, .ogg)
    if url.lower().endswith(('.mp4', '.webm', '.ogg', '.mkv')):
        # Default placeholder if no thumb provided
        final_thumb = custom_thumb if custom_thumb else "https://cdn-icons-png.flaticon.com/512/2983/2983067.png"
        return url, 'native', final_thumb

    # CASE 3: VIMEO
    vimeo_regex = r"vimeo\.com\/(\d+)"
    vimeo_match = re.search(vimeo_regex, url)
    if vimeo_match:
        video_id = vimeo_match.group(1)
        processed_url = f"https://player.vimeo.com/video/{video_id}"
        final_thumb = custom_thumb if custom_thumb else "https://cdn-icons-png.flaticon.com/512/2504/2504965.png"
        return processed_url, 'iframe', final_thumb

    # CASE 4: GENERIC FALLBACK (Other Embeds)
    # Assume it is an embed link provided by the user
    final_thumb = custom_thumb if custom_thumb else "https://cdn-icons-png.flaticon.com/512/2622/2622359.png"
    return url, 'iframe', final_thumb

# ==========================================
# 4. FRONTEND TEMPLATE (HTML/CSS/JS)
# ==========================================
def render_app(content_html, page_title="Universal Player"):
    css = """
    <style>
        :root { --primary: #e50914; --bg: #141414; --surface: #252525; --text: #fff; }
        body { margin: 0; background: var(--bg); color: var(--text); font-family: sans-serif; user-select: none; }
        
        /* Navbar */
        .navbar { background: rgba(0,0,0,0.9); padding: 15px 20px; position: sticky; top:0; z-index:100; border-bottom: 1px solid #333; display: flex; justify-content: space-between; align-items: center; }
        .logo { font-size: 24px; font-weight: bold; color: white; text-decoration: none; }
        .logo span { color: var(--primary); }
        
        /* Container */
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        
        /* Grid */
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; }
        .card { background: var(--surface); border-radius: 8px; overflow: hidden; text-decoration: none; color: white; transition: 0.3s; display: block; }
        .card:hover { transform: scale(1.03); box-shadow: 0 10px 20px rgba(0,0,0,0.5); }
        
        .thumb { height: 180px; width: 100%; object-fit: cover; background: #000; }
        .info { padding: 15px; }
        .title { font-weight: bold; margin-bottom: 5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .type-badge { font-size: 10px; padding: 3px 6px; border-radius: 4px; background: #444; text-transform: uppercase; }
        
        /* Player */
        .player-container { max-width: 900px; margin: 20px auto; background: #000; }
        .video-wrapper { position: relative; width: 100%; padding-top: 56.25%; /* 16:9 */ }
        .video-wrapper iframe, .video-wrapper video { position: absolute; top: 0; left: 0; width: 100%; height: 100%; border: none; outline: none; }
        
        /* Admin Form */
        .form-box { max-width: 500px; margin: 50px auto; background: var(--surface); padding: 30px; border-radius: 10px; }
        input { width: 100%; padding: 12px; margin: 10px 0; background: #111; border: 1px solid #444; color: white; box-sizing: border-box; }
        button { width: 100%; padding: 12px; background: var(--primary); color: white; border: none; font-weight: bold; cursor: pointer; }
        
        /* Secret Loader */
        #loader { position: fixed; top: 0; left: 0; height: 5px; background: var(--primary); width: 0%; z-index: 9999; transition: width 0.1s; }
    </style>
    """
    
    js = """
    <script>
        // 5-SECOND LONG PRESS LOGIC
        let timer, interval;
        const duration = 5000;
        const loader = document.getElementById('loader');

        function startPress() {
            let start = Date.now();
            loader.style.width = '0%';
            
            interval = setInterval(() => {
                let p = (Date.now() - start) / duration * 100;
                if (p >= 100) { p = 100; window.location.href = '/admin'; }
                loader.style.width = p + '%';
            }, 50);
            
            timer = setTimeout(() => {}, duration);
        }

        function cancelPress() {
            clearTimeout(timer);
            clearInterval(interval);
            loader.style.width = '0%';
        }

        window.addEventListener('mousedown', startPress);
        window.addEventListener('mouseup', cancelPress);
        window.addEventListener('touchstart', startPress);
        window.addEventListener('touchend', cancelPress);
    </script>
    """
    
    return f"""
    <!DOCTYPE html>
    <html>
    <head><title>{page_title}</title>{css}<meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
    <body>
        <div id="loader"></div>
        <div class="navbar">
            <a href="/" class="logo">Uni<span>Player</span></a>
        </div>
        {content_html}
        {js}
    </body>
    </html>
    """

# ==========================================
# 5. ROUTES
# ==========================================
@app.route('/')
def home():
    conn = get_db()
    videos = conn.execute('SELECT * FROM videos ORDER BY id DESC').fetchall()
    conn.close()
    
    html = '<div class="container"><div class="grid">'
    if not videos:
        html += '<p style="grid-column:1/-1; text-align:center;">No videos found. Long press 5s to add.</p>'
        
    for v in videos:
        badge_color = "#e50914" if v['source_type'] == 'youtube' else "#007bff"
        html += f"""
        <a href="/watch/{v['id']}" class="card">
            <img src="{v['thumbnail_url']}" class="thumb">
            <div class="info">
                <div class="title">{v['title']}</div>
                <span class="type-badge" style="background:{badge_color}">{v['source_type']}</span>
                <span style="font-size:12px; color:#aaa; margin-left:10px;">{v['views']} views</span>
            </div>
        </a>
        """
    html += '</div></div>'
    return render_app(html)

@app.route('/watch/<int:video_id>')
def watch(video_id):
    conn = get_db()
    # Increase View
    conn.execute('UPDATE videos SET views = views + 1 WHERE id = ?', (video_id,))
    conn.commit()
    
    video = conn.execute('SELECT * FROM videos WHERE id = ?', (video_id,)).fetchone()
    conn.close()
    
    if not video: return "Video Not Found"
    
    # SMART PLAYER GENERATION
    player_html = ""
    if video['source_type'] == 'native':
        # HTML5 Video Player for MP4
        player_html = f"""
        <video controls autoplay playsinline controlsList="nodownload" style="width:100%; height:100%;">
            <source src="{video['processed_url']}" type="video/mp4">
            Your browser does not support the video tag.
        </video>
        """
    else:
        # Iframe for YouTube/Vimeo
        player_html = f"""
        <iframe src="{video['processed_url']}?autoplay=1" allowfullscreen allow="autoplay; encrypted-media"></iframe>
        """
        
    content = f"""
    <div class="player-container">
        <div class="video-wrapper">
            {player_html}
        </div>
        <div style="padding: 20px; color: white;">
            <h2>{video['title']}</h2>
            <p style="color: #aaa;">Views: {video['views']} | Source: {video['source_type'].upper()}</p>
            <a href="/" style="color: #e50914; text-decoration: none;">&larr; Back to Gallery</a>
        </div>
    </div>
    """
    return render_app(content, page_title=video['title'])

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    conn = get_db()
    msg = ""
    
    if request.method == 'POST':
        title = request.form.get('title')
        url = request.form.get('url')
        custom_thumb = request.form.get('thumbnail') # Optional
        
        if title and url:
            # Process the Link
            final_url, source_type, final_thumb = process_video_data(url, custom_thumb)
            
            conn.execute('INSERT INTO videos (title, original_url, processed_url, thumbnail_url, source_type) VALUES (?,?,?,?,?)',
                         (title, url, final_url, final_thumb, source_type))
            conn.commit()
            msg = "<p style='color:green'>Video Added Successfully!</p>"
        else:
            msg = "<p style='color:red'>Title and URL are required.</p>"
            
    # List videos to delete
    videos = conn.execute('SELECT * FROM videos ORDER BY id DESC').fetchall()
    
    list_html = '<div style="margin-top:40px;"><h3>Manage Videos</h3>'
    for v in videos:
        list_html += f"""
        <div style="background:#222; padding:10px; margin-bottom:5px; display:flex; justify-content:space-between; align-items:center;">
            <span>{v['title']} <small>({v['source_type']})</small></span>
            <form action="/delete/{v['id']}" method="POST" style="margin:0;">
                <button style="background:#555; padding:5px 10px; font-size:12px;">Delete</button>
            </form>
        </div>
        """
    list_html += '</div>'
    conn.close()
    
    form_html = f"""
    <div class="container">
        <div class="form-box">
            <h2 style="text-align:center;">Admin Panel</h2>
            {msg}
            <form method="POST">
                <label>Video Title</label>
                <input type="text" name="title" placeholder="Enter title" required>
                
                <label>Video URL (YouTube or Direct MP4 Link)</label>
                <input type="text" name="url" placeholder="https://..." required>
                
                <label>Thumbnail Image URL (Optional for MP4)</label>
                <input type="text" name="thumbnail" placeholder="https://example.com/image.jpg">
                
                <button type="submit">Add Video</button>
            </form>
            <div style="text-align:center; margin-top:20px;">
                <a href="/" style="color:#aaa;">Go Home</a>
            </div>
        </div>
        {list_html}
    </div>
    """
    return render_app(form_html, page_title="Admin Panel")

@app.route('/delete/<int:id>', methods=['POST'])
def delete(id):
    conn = get_db()
    conn.execute('DELETE FROM videos WHERE id=?', (id,))
    conn.commit()
    conn.close()
    return redirect('/admin')

# ==========================================
# 6. RUN
# ==========================================
if __name__ == '__main__':
    if not os.path.exists(DB_NAME): init_db()
    print("Universal Video Site Running on http://127.0.0.1:5000")
    app.run(debug=True, port=5000)