"""Web UI for tg-sync."""

from flask import Flask, render_template, jsonify, request
from datetime import datetime, timezone, timedelta
import threading
import json
from pathlib import Path

from tg_sync.db import (
    ensure_db, get_channels, get_active_channels, activate_channel,
    archive_channel, get_channel_by_id, get_messages_for_channel, 
    count_messages_for_channel
)
from tg_sync.sync import sync_channel_by_id, start_realtime_polling, get_sync_status, update_sync_status

app = Flask(__name__)
STATUS_PATH = Path.cwd() / "tg_sync" / "db" / "sync_status.json"


@app.route("/")
def index():
    """Main page."""
    return render_template("index.html")


@app.route("/api/channels")
def api_channels():
    """Get all channels with preview messages."""
    channels = get_channels()
    for ch in channels:
        ch["message_count"] = count_messages_for_channel(ch["id"])
        # Get last 3 messages for preview
        messages = get_messages_for_channel(ch["id"], limit=3)
        ch["preview"] = [{
            "date": m["date"][:10] if m["date"] else "",
            "text": (m["text"] or "")[:100] + ("..." if m["text"] and len(m["text"]) > 100 else "")
        } for m in messages]
    return jsonify(channels)


@app.route("/api/channels/<int:channel_id>/messages")
def api_messages(channel_id: int):
    """Get messages for a channel."""
    limit = request.args.get("limit", 100, type=int)
    messages = get_messages_for_channel(channel_id, limit=limit)
    return jsonify(messages)


@app.route("/api/channels/<int:channel_id>/preview")
def api_preview(channel_id: int):
    """Get preview of last 7 days messages for a channel."""
    messages = get_messages_for_channel(channel_id, limit=50)
    
    # Group by date
    by_date = {}
    for msg in messages:
        date = msg["date"][:10] if msg["date"] else "unknown"
        if date not in by_date:
            by_date[date] = []
        by_date[date].append({
            "time": msg["date"][11:16] if msg["date"] and len(msg["date"]) > 16 else "",
            "text": msg["text"] or "",
            "quoted": msg["quoted_text"] or ""
        })
    
    # Get channel info
    channel = get_channel_by_id(channel_id)
    
    return jsonify({
        "channel": channel,
        "total_messages": count_messages_for_channel(channel_id),
        "messages_by_date": by_date
    })


@app.route("/api/channels/active")
def api_active_channels():
    """Get active channels."""
    return jsonify(get_active_channels())


@app.route("/api/channels/<int:channel_id>/activate", methods=["POST"])
def api_activate(channel_id: int):
    """Activate a channel and start sync."""
    activate_channel(channel_id)
    
    # Start full sync in background
    def bg_sync():
        sync_channel_by_id(channel_id, full=True)
        update_sync_status(channel_id, "realtime", 100, "Realtime sync active")
    
    threading.Thread(target=bg_sync, daemon=True).start()
    
    return jsonify({"success": True, "message": "Channel activated"})


@app.route("/api/channels/<int:channel_id>/archive", methods=["POST"])
def api_archive(channel_id: int):
    """Archive a channel."""
    archive_channel(channel_id)
    return jsonify({"success": True})


@app.route("/api/sync/status")
def api_sync_status():
    """Get sync status for all channels."""
    channels = get_channels()
    statuses = []
    for ch in channels:
        status = get_sync_status(ch["id"])
        statuses.append({
            "id": ch["id"],
            "title": ch["title"],
            "is_active": bool(ch["is_active"]),
            "is_archived": bool(ch["is_archived"]),
            "status": status.get("status", "idle"),
            "progress": status.get("progress", 0),
            "message": status.get("message", ""),
            "message_count": count_messages_for_channel(ch["id"])
        })
    return jsonify(statuses)


@app.route("/api/stats")
def api_stats():
    """Get overall stats."""
    channels = get_channels()
    return jsonify({
        "total_channels": len(channels),
        "active_channels": sum(1 for ch in channels if ch["is_active"]),
        "archived_channels": sum(1 for ch in channels if ch["is_archived"]),
        "new_channels": sum(1 for ch in channels if not ch["is_active"] and not ch["is_archived"])
    })


def create_templates():
    """Create HTML templates."""
    templates_dir = Path(__file__).parent / "templates"
    templates_dir.mkdir(exist_ok=True)
    
    html = """<!DOCTYPE html>
<html lang="hu">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>tg-sync — Telegram Csatornák</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #1a1a2e; color: #eee; min-height: 100vh; }
        .container { max-width: 1400px; margin: 0 auto; padding: 20px; }
        header { margin-bottom: 20px; }
        h1 { font-size: 24px; margin-bottom: 5px; }
        .subtitle { color: #888; font-size: 14px; }
        .stats { display: flex; gap: 15px; margin-bottom: 20px; flex-wrap: wrap; }
        .stat { background: #16213e; padding: 12px 18px; border-radius: 8px; min-width: 100px; }
        .stat-value { font-size: 22px; font-weight: bold; color: #4ecca3; }
        .stat-label { font-size: 11px; color: #888; margin-top: 3px; }
        .tabs { display: flex; gap: 8px; margin-bottom: 15px; flex-wrap: wrap; }
        .tab { padding: 8px 16px; background: #16213e; border: none; border-radius: 6px; color: #888; cursor: pointer; font-size: 13px; }
        .tab.active { background: #4ecca3; color: #1a1a2e; }
        .tab:hover { background: #1f4068; }
        .channels { display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 12px; }
        .channel { background: #16213e; border-radius: 10px; padding: 14px; cursor: pointer; transition: transform 0.1s; }
        .channel:hover { transform: translateY(-2px); }
        .channel.selected { border: 2px solid #4ecca3; }
        .channel-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
        .channel-title { font-weight: 600; font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; flex: 1; }
        .badge { padding: 3px 7px; border-radius: 4px; font-size: 10px; font-weight: 600; margin-left: 8px; white-space: nowrap; }
        .badge-new { background: #ffc107; color: #000; }
        .badge-active { background: #4ecca3; color: #000; }
        .badge-archived { background: #dc3545; color: #fff; }
        .channel-info { font-size: 11px; color: #888; margin-bottom: 8px; }
        .preview { margin-top: 8px; font-size: 11px; color: #aaa; }
        .preview-item { padding: 4px 0; border-bottom: 1px solid #0f3460; }
        .preview-item:last-child { border-bottom: none; }
        .preview-date { color: #4ecca3; font-weight: 500; }
        .preview-text { color: #ccc; margin-top: 2px; }
        .actions { display: flex; gap: 6px; margin-top: 10px; }
        .btn { padding: 6px 12px; border: none; border-radius: 5px; cursor: pointer; font-size: 11px; font-weight: 500; }
        .btn-primary { background: #4ecca3; color: #1a1a2e; }
        .btn-secondary { background: #0f3460; color: #fff; }
        .btn-danger { background: #dc3545; color: #fff; }
        .btn:hover { opacity: 0.9; }
        .status { font-size: 10px; padding: 3px 6px; border-radius: 4px; background: #0f3460; }
        .status-syncing { background: #ffc107; color: #000; }
        .status-complete { background: #4ecca3; color: #000; }
        .status-realtime { background: #17a2b8; color: #fff; }
        .progress { height: 3px; background: #0f3460; border-radius: 2px; margin: 8px 0; overflow: hidden; }
        .progress-bar { height: 100%; background: #4ecca3; transition: width 0.3s; }
        
        /* Detail panel */
        .detail-panel { position: fixed; top: 0; right: -500px; width: 500px; height: 100vh; background: #16213e; box-shadow: -5px 0 20px rgba(0,0,0,0.5); transition: right 0.3s; z-index: 1000; overflow-y: auto; }
        .detail-panel.open { right: 0; }
        .detail-header { padding: 20px; border-bottom: 1px solid #0f3460; position: sticky; top: 0; background: #16213e; }
        .detail-title { font-size: 16px; font-weight: 600; margin-bottom: 5px; }
        .detail-close { position: absolute; top: 15px; right: 15px; background: none; border: none; color: #888; font-size: 24px; cursor: pointer; }
        .detail-close:hover { color: #fff; }
        .detail-content { padding: 15px; }
        .day-group { margin-bottom: 20px; }
        .day-header { font-size: 12px; color: #4ecca3; font-weight: 600; margin-bottom: 8px; padding-bottom: 4px; border-bottom: 1px solid #0f3460; }
        .message { background: #0f3460; padding: 10px; border-radius: 6px; margin-bottom: 8px; }
        .message-time { font-size: 10px; color: #888; margin-bottom: 4px; }
        .message-text { font-size: 12px; line-height: 1.5; white-space: pre-wrap; }
        .quoted { background: #1a1a2e; padding: 6px; border-left: 3px solid #4ecca3; margin-bottom: 8px; font-size: 11px; color: #aaa; }
        .overlay { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 999; display: none; }
        .overlay.show { display: block; }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📱 tg-sync</h1>
            <p class="subtitle">Telegram csatornák szinkronizálása és osztályozása</p>
        </header>
        
        <div class="stats" id="stats"></div>
        
        <div class="tabs">
            <button class="tab active" onclick="showTab('all')">Összes</button>
            <button class="tab" onclick="showTab('new')">Új</button>
            <button class="tab" onclick="showTab('active')">Aktív</button>
            <button class="tab" onclick="showTab('archived')">Archív</button>
        </div>
        
        <div class="channels" id="channels"></div>
    </div>
    
    <div class="overlay" id="overlay" onclick="closeDetail()"></div>
    
    <div class="detail-panel" id="detailPanel">
        <div class="detail-header">
            <div class="detail-title" id="detailTitle"></div>
            <div class="detail-info" id="detailInfo"></div>
            <button class="detail-close" onclick="closeDetail()">×</button>
        </div>
        <div class="detail-content" id="detailContent"></div>
    </div>
    
    <script>
        let currentTab = 'all';
        let channels = [];
        let statuses = {};
        
        async function loadStats() {
            const res = await fetch('/api/stats');
            const stats = await res.json();
            document.getElementById('stats').innerHTML = `
                <div class="stat"><div class="stat-value">${stats.total_channels}</div><div class="stat-label">Összes</div></div>
                <div class="stat"><div class="stat-value">${stats.new_channels}</div><div class="stat-label">Új</div></div>
                <div class="stat"><div class="stat-value">${stats.active_channels}</div><div class="stat-label">Aktív</div></div>
                <div class="stat"><div class="stat-value">${stats.archived_channels}</div><div class="stat-label">Archív</div></div>
            `;
        }
        
        async function loadChannels() {
            const res = await fetch('/api/channels');
            channels = await res.json();
            renderChannels();
        }
        
        async function loadStatuses() {
            const res = await fetch('/api/sync/status');
            const data = await res.json();
            statuses = {};
            data.forEach(s => statuses[s.id] = s);
            renderChannels();
        }
        
        function renderChannels() {
            const container = document.getElementById('channels');
            const filtered = channels.filter(ch => {
                if (currentTab === 'all') return true;
                if (currentTab === 'new') return !ch.is_active && !ch.is_archived;
                if (currentTab === 'active') return ch.is_active && !ch.is_archived;
                if (currentTab === 'archived') return ch.is_archived;
                return true;
            });
            
            container.innerHTML = filtered.map(ch => {
                const st = statuses[ch.id] || {};
                const statusClass = st.status === 'syncing' ? 'status-syncing' : 
                                   st.status === 'realtime' ? 'status-realtime' : 
                                   st.status === 'complete' ? 'status-complete' : '';
                
                const previewHtml = ch.preview && ch.preview.length > 0 
                    ? ch.preview.map(p => `
                        <div class="preview-item">
                            <span class="preview-date">${p.date}</span>
                            <div class="preview-text">${p.text}</div>
                        </div>
                    `).join('')
                    : '<div class="preview-item"><span class="preview-text">Nincs üzenet</span></div>';
                
                return `
                    <div class="channel" onclick="showDetail(${ch.id})">
                        <div class="channel-header">
                            <div class="channel-title" title="${ch.title}">${ch.title}</div>
                            <span class="badge badge-${ch.is_archived ? 'archived' : ch.is_active ? 'active' : 'new'}">
                                ${ch.is_archived ? 'Archív' : ch.is_active ? 'Aktív' : 'Új'}
                            </span>
                        </div>
                        <div class="channel-info">${ch.message_count || 0} üzenet</div>
                        ${st.status === 'syncing' ? `<div class="progress"><div class="progress-bar" style="width: ${st.progress}%"></div></div>` : ''}
                        ${st.status ? `<div class="status ${statusClass}">${st.message || st.status}</div>` : ''}
                        <div class="preview">${previewHtml}</div>
                        <div class="actions" onclick="event.stopPropagation()">
                            ${!ch.is_active && !ch.is_archived ? `<button class="btn btn-primary" onclick="activate(${ch.id})">✓ Aktivál</button>` : ''}
                            ${ch.is_active ? `<button class="btn btn-danger" onclick="archive(${ch.id})">✗ Archív</button>` : ''}
                            ${ch.is_archived ? `<button class="btn btn-primary" onclick="activate(${ch.id})">↺ Újra</button>` : ''}
                            <button class="btn btn-secondary" onclick="showDetail(${ch.id})">📄 Részletek</button>
                        </div>
                    </div>
                `;
            }).join('');
        }
        
        function showTab(tab) {
            currentTab = tab;
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            event.target.classList.add('active');
            renderChannels();
        }
        
        async function activate(id) {
            await fetch(`/api/channels/${id}/activate`, { method: 'POST' });
            await loadChannels();
            await loadStatuses();
        }
        
        async function archive(id) {
            await fetch(`/api/channels/${id}/archive`, { method: 'POST' });
            await loadChannels();
        }
        
        async function showDetail(id) {
            const res = await fetch(`/api/channels/${id}/preview`);
            const data = await res.json();
            
            document.getElementById('detailTitle').textContent = data.channel.title;
            document.getElementById('detailInfo').innerHTML = `
                <span>${data.total_messages} üzenet</span>
                ${data.channel.is_active ? '<span class="badge badge-active">Aktív</span>' : ''}
                ${data.channel.is_archived ? '<span class="badge badge-archived">Archív</span>' : ''}
            `;
            
            const dates = Object.keys(data.messages_by_date).sort().reverse();
            const html = dates.map(date => `
                <div class="day-group">
                    <div class="day-header">${date}</div>
                    ${data.messages_by_date[date].map(msg => `
                        <div class="message">
                            <div class="message-time">${msg.time}</div>
                            ${msg.quoted ? `<div class="quoted">💬 ${msg.quoted.substring(0, 100)}${msg.quoted.length > 100 ? '...' : ''}</div>` : ''}
                            <div class="message-text">${msg.text || '<i>Üres üzenet</i>'}</div>
                        </div>
                    `).join('')}
                </div>
            `).join('');
            
            document.getElementById('detailContent').innerHTML = html || '<p>Nincs üzenet</p>';
            document.getElementById('detailPanel').classList.add('open');
            document.getElementById('overlay').classList.add('show');
        }
        
        function closeDetail() {
            document.getElementById('detailPanel').classList.remove('open');
            document.getElementById('overlay').classList.remove('show');
        }
        
        // Initial load
        loadStats();
        loadChannels();
        loadStatuses();
        
        // Poll for updates
        setInterval(loadStatuses, 3000);
        setInterval(loadStats, 10000);
    </script>
</body>
</html>"""
    
    (templates_dir / "index.html").write_text(html)


create_templates()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)