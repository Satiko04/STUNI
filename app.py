from flask import Flask, render_template, request, jsonify, send_from_directory, redirect, url_for
from werkzeug.utils import secure_filename
import json, os, uuid
from datetime import datetime

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

DATA_FILE = 'data.json'
ALLOWED = {'pdf', 'pptx', 'ppt', 'png', 'jpg', 'jpeg'}
COLORS = ['#6366F1','#0EA5E9','#10B981','#F59E0B','#EF4444','#EC4899','#8B5CF6','#14B8A6']

def allowed(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED

def load():
    if not os.path.exists(DATA_FILE):
        return {'subjects': [], 'items': []}
    with open(DATA_FILE, encoding='utf-8') as f:
        return json.load(f)

def save(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def nid(lst):
    return max((x['id'] for x in lst), default=0) + 1

@app.route('/')
def index():
    data = load()
    q = request.args.get('q', '').strip().lower()
    sid = request.args.get('s', '')
    items = data['items']
    if sid:
        items = [i for i in items if str(i['subject_id']) == sid]
    if q:
        items = [i for i in items if q in i['title'].lower() or q in i.get('notes','').lower() or q in i.get('tags','').lower()]
    subj_map = {s['id']: s for s in data['subjects']}
    for item in items:
        item['subject'] = subj_map.get(item['subject_id'], {})
    return render_template('index.html',
        subjects=data['subjects'], items=items,
        query=q, active_sid=sid,
        total_items=len(data['items']))

@app.route('/item/<int:iid>')
def item_detail(iid):
    data = load()
    item = next((i for i in data['items'] if i['id'] == iid), None)
    if not item:
        return redirect('/')
    subject = next((s for s in data['subjects'] if s['id'] == item['subject_id']), {})
    return render_template('detail.html', item=item, subject=subject)

@app.route('/api/subjects', methods=['POST'])
def add_subject():
    data = load()
    body = request.json
    s = {
        'id': nid(data['subjects']),
        'name': body['name'].strip(),
        'color': COLORS[len(data['subjects']) % len(COLORS)],
        'created_at': datetime.now().isoformat()
    }
    data['subjects'].append(s)
    save(data)
    return jsonify(s), 201

@app.route('/api/subjects/<int:sid>', methods=['DELETE'])
def del_subject(sid):
    data = load()
    for item in data['items']:
        if item['subject_id'] == sid and item.get('file'):
            try: os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item['file']['stored']))
            except: pass
    data['subjects'] = [s for s in data['subjects'] if s['id'] != sid]
    data['items']    = [i for i in data['items']    if i['subject_id'] != sid]
    save(data)
    return jsonify({'ok': True})

@app.route('/api/items', methods=['POST'])
def add_item():
    data = load()
    sid   = int(request.form.get('subject_id'))
    title = request.form.get('title', '').strip()
    notes = request.form.get('notes', '').strip()
    tags  = request.form.get('tags', '').strip()
    file_info = None

    if 'file' in request.files:
        f = request.files['file']
        if f and f.filename and allowed(f.filename):
            ext  = f.filename.rsplit('.', 1)[1].lower()
            name = f'{uuid.uuid4().hex}.{ext}'
            f.save(os.path.join(app.config['UPLOAD_FOLDER'], name))
            file_info = {'name': secure_filename(f.filename), 'stored': name, 'ext': ext}

    item = {
        'id': nid(data['items']),
        'subject_id': sid,
        'title': title or (file_info['name'] if file_info else 'Sem título'),
        'notes': notes,
        'tags': tags,
        'file': file_info,
        'created_at': datetime.now().isoformat()
    }
    data['items'].append(item)
    save(data)
    return jsonify(item), 201

@app.route('/api/items/<int:iid>', methods=['PATCH'])
def edit_item(iid):
    data = load()
    body = request.json
    for item in data['items']:
        if item['id'] == iid:
            item['title'] = body.get('title', item['title']).strip()
            item['notes'] = body.get('notes', item.get('notes', ''))
            item['tags']  = body.get('tags',  item.get('tags', ''))
            item['updated_at'] = datetime.now().isoformat()
            break
    save(data)
    return jsonify({'ok': True})

@app.route('/api/items/<int:iid>', methods=['DELETE'])
def del_item(iid):
    data = load()
    item = next((i for i in data['items'] if i['id'] == iid), None)
    if item and item.get('file'):
        try: os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item['file']['stored']))
        except: pass
    data['items'] = [i for i in data['items'] if i['id'] != iid]
    save(data)
    return jsonify({'ok': True})

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    app.run(debug=True, port=5000)