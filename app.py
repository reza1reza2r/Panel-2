import os, json, time, base64, secrets, hashlib, hmac, socket, threading
from pathlib import Path
from datetime import timedelta
from flask import Flask, request, redirect, url_for, session, make_response, jsonify, send_from_directory, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get('DATA_DIR', str(BASE / 'data')))
DATA.mkdir(parents=True, exist_ok=True)
AUTH_FILE = DATA / 'auth.json'
STATE_FILE = DATA / 'state.json'
PANEL_PATH = os.environ.get('PANEL_PATH', 'reza').strip('/') or 'reza'
PORT = int(os.environ.get('PORT', os.environ.get('SERVER_PORT', '12063')))
PUBLIC_HOST = os.environ.get('PUBLIC_HOST', os.environ.get('DOMAIN', '')).strip()
UUID = os.environ.get('UUID', '').strip()

app = Flask(__name__, static_folder=None, template_folder=None)
app.secret_key = os.environ.get('FLASK_SECRET', '') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', PERMANENT_SESSION_LIFETIME=timedelta(minutes=5))

DEFAULT_STATE = {'brand':'Reza Panel','nodes':[], 'started_at':time.time(), 'traffic':{'up':0,'down':0}}
def load_json(path, default):
    try:
        return json.loads(path.read_text('utf-8'))
    except Exception:
        return default.copy() if isinstance(default, dict) else default

def save_json(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), 'utf-8')
    tmp.replace(path)

state = load_json(STATE_FILE, DEFAULT_STATE)

def auth_data(): return load_json(AUTH_FILE, {})
def logged_in():
    return bool(session.get('ok') and session.get('expires', 0) > time.time())
def login_required():
    if not logged_in():
        session.clear()
        return False
    return True

@app.before_request
def enforce_auth():
    p = request.path
    public = {f'/{PANEL_PATH}/login', f'/{PANEL_PATH}/logout', '/healthz', '/app.css', '/app.js', '/favicon.ico'}
    if p in public or p.startswith('/knight-assets/') or p.startswith('/assets/') or p in ('/bg.jpg','/cozybg.jpg','/home.jpg','/logo.png'):
        return None
    if not login_required():
        if p in ('/', f'/{PANEL_PATH}', f'/{PANEL_PATH}/'):
            return redirect(f'/{PANEL_PATH}/login')
        return ('Unauthorized', 401)

LOGIN_HTML = '''<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#1A120E"><title>Reza Panel | ورود</title><link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;600;700;800&display=swap" rel="stylesheet"><style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:22px;background:linear-gradient(135deg,#1A120E,#2A1B13 48%,#171310);color:#D5C4AE;font-family:Vazirmatn,sans-serif}.card{width:min(440px,100%);padding:34px;border:1px solid #6B4A2E88;border-radius:26px;background:#3A2418bb;backdrop-filter:blur(22px);box-shadow:0 24px 70px #0008;text-align:center}.brand{font-size:30px;font-weight:800;color:#fff;margin-bottom:8px}.sub{color:#D5C4AEaa;margin-bottom:26px}input{width:100%;height:54px;border-radius:13px;border:1px solid #A8846266;background:#1A120Eaa;color:#fff;padding:0 16px;font:inherit;direction:ltr;margin:8px 0}button{width:100%;height:54px;border:1px solid #D5C4AE66;border-radius:14px;color:#fff;font:700 16px Vazirmatn;background:linear-gradient(135deg,#6B4A2E,#3A2418);cursor:pointer;margin-top:12px}.err{color:#ffb6a8;margin:12px 0}.tg{display:inline-block;margin-top:22px;color:#D5C4AE;text-decoration:none}
</style></head><body><form class="card" method="post"><div class="brand">Reza Panel</div><div class="sub">مدیریت سرویس‌های VPN</div>{error}<input name="password" type="password" placeholder="رمز پنل" required autofocus>{setup}<button type="submit">ورود به پنل</button><a class="tg" href="https://t.me/Reza_S86" target="_blank">Telegram</a></form></body></html>'''

@app.route(f'/{PANEL_PATH}/login', methods=['GET','POST'])
def login():
    a = auth_data(); error = ''
    if request.method == 'POST':
        pw = request.form.get('password','')
        if not a.get('password_hash'):
            if len(pw) < 8: error = '<div class="err">رمز باید حداقل ۸ کاراکتر باشد.</div>'
            elif os.environ.get('SETUP_KEY') and not hmac.compare_digest(request.form.get('setup_key',''), os.environ['SETUP_KEY']):
                error = '<div class="err">کلید راه‌اندازی اشتباه است.</div>'
            else:
                a = {'password_hash':generate_password_hash(pw)}; save_json(AUTH_FILE,a)
                session.clear(); session.permanent=True; session['ok']=True; session['expires']=time.time()+300
                return redirect(f'/{PANEL_PATH}')
        elif check_password_hash(a['password_hash'], pw):
            session.clear(); session.permanent=True; session['ok']=True; session['expires']=time.time()+300
            return redirect(f'/{PANEL_PATH}')
        else: error = '<div class="err">رمز اشتباه است.</div>'
    setup = '<input name="setup_key" type="password" placeholder="SETUP_KEY (در صورت فعال بودن)" autocomplete="off">' if not a.get('password_hash') and os.environ.get('SETUP_KEY') else ''
    return LOGIN_HTML.replace('{error}', error).replace('{setup}', setup)

@app.get(f'/{PANEL_PATH}/logout')
def logout():
    session.clear(); return redirect(f'/{PANEL_PATH}/login')

@app.get('/')
@app.get(f'/{PANEL_PATH}')
@app.get(f'/{PANEL_PATH}/')
def panel():
    return send_from_directory(BASE, 'index.html')

@app.get('/healthz')
def healthz(): return jsonify(ok=True, service='Reza Panel Python')

@app.get(f'/{PANEL_PATH}/api/diagnostics')
def diagnostics():
    """Browser-based host capability check; does not start VPN listeners."""
    import platform, shutil, subprocess, tempfile
    checks = {}
    checks['python_version'] = platform.python_version()
    checks['platform'] = platform.platform()
    checks['data_dir'] = str(DATA)
    checks['data_dir_writable'] = os.access(DATA, os.W_OK)
    checks['subprocess_available'] = False
    checks['subprocess_test'] = None
    try:
        r = subprocess.run(['sh', '-c', 'printf PROCESS_OK'], capture_output=True, text=True, timeout=5)
        checks['subprocess_available'] = (r.returncode == 0 and r.stdout.strip() == 'PROCESS_OK')
        checks['subprocess_test'] = {'returncode': r.returncode, 'stdout': r.stdout.strip(), 'stderr': r.stderr.strip()[:500]}
    except Exception as e:
        checks['subprocess_test'] = {'error': type(e).__name__ + ': ' + str(e)[:500]}
    checks['engines'] = {}
    for name in ('xray', 'sing-box', 'singbox'):
        path = shutil.which(name)
        checks['engines'][name] = {'found_in_path': bool(path), 'path': path}
    checks['listen_local_test'] = False
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(('127.0.0.1', 0))
            checks['listen_local_test'] = True
            checks['test_port'] = sock.getsockname()[1]
    except Exception as e:
        checks['listen_local_error'] = type(e).__name__ + ': ' + str(e)[:500]
    checks['vpn_engine_status'] = 'not_installed_or_not_detected'
    checks['note'] = 'This checks local process execution and local socket binding only. It does not verify public inbound ports or VPN client connectivity.'
    return jsonify(ok=True, diagnostics=checks)

@app.get('/health')
def health():
    host = PUBLIC_HOST or request.headers.get('X-Forwarded-Host', request.host.split(':')[0])
    nodes = state.get('nodes', [])
    return jsonify(ok=True, brand='Reza Panel', product='Reza Panel', uptime=max(0,int(time.time()-state.get('started_at',time.time()))), publicPort=PORT, host=host, domain=host, location='Global Server', engines={'singbox':False,'xray':False,'argo':False}, subToken='', nodes=nodes)

@app.get(f'/{PANEL_PATH}/api/traffic')
def traffic():
    return jsonify({'ok':True,'keys':[],'live':{'upBps':0,'downBps':0},'day':{'up':0,'down':0,'total':0,'per':{}},'month':{'key':time.strftime('%Y-%m'),'used':0,'up':0,'down':0,'total':0,'per':{}},'allTime':{'up':0,'down':0,'total':0,'per':{}},'active':{},'since':time.time(),'persisted':True,'file':str(STATE_FILE),'limit':None})

@app.post(f'/{PANEL_PATH}/api/traffic/reset')
def traffic_reset():
    if request.headers.get('X-BK-Req') != '1': abort(403)
    state['traffic']={'up':0,'down':0}; save_json(STATE_FILE,state); return traffic()

@app.post(f'/{PANEL_PATH}/api/traffic/baseline')
def traffic_baseline():
    if request.headers.get('X-BK-Req') != '1': abort(403)
    body=request.get_json(silent=True) or {}; gb=float(body.get('gb',-1))
    if gb < 0 or gb > 1000000: return jsonify(ok=False,error='invalid value'),400
    state.setdefault('traffic',{})['baseline_gb']=gb; save_json(STATE_FILE,state); return traffic()

@app.get(f'/{PANEL_PATH}/base64')
@app.get(f'/{PANEL_PATH}/sub')
@app.get('/sub')
@app.get('/base64')
def subscription():
    links='\n'.join(n.get('uri','') for n in state.get('nodes',[]) if n.get('uri'))
    resp=make_response(base64.b64encode(links.encode()).decode()); resp.headers['Content-Type']='text/plain; charset=utf-8'; resp.headers['Access-Control-Allow-Origin']='*'; resp.headers['Profile-Update-Interval']='24'; return resp

@app.get(f'/{PANEL_PATH}/raw')
def subscription_raw():
    resp=make_response('\n'.join(n.get('uri','') for n in state.get('nodes',[]) if n.get('uri'))); resp.headers['Content-Type']='text/plain; charset=utf-8'; resp.headers['Access-Control-Allow-Origin']='*'; return resp

@app.get(f'/{PANEL_PATH}/clash')
@app.get(f'/{PANEL_PATH}/clash.yaml')
@app.get('/clash')
def clash():
    return ('# Reza Panel Python\n# Clash/Mihomo exporter is not configured in this Python edition yet.\n',200,{'Content-Type':'text/yaml; charset=utf-8'})

@app.get(f'/{PANEL_PATH}/sb')
@app.get(f'/{PANEL_PATH}/sb/raw')
@app.get(f'/{PANEL_PATH}/sb/base64')
@app.get('/sb')
def singbox():
    payload=json.dumps({'outbounds':[]},ensure_ascii=False)
    if request.path.endswith('/base64'): payload=base64.b64encode(payload.encode()).decode()
    return (payload,200,{'Content-Type':'application/json; charset=utf-8'})

@app.get(f'/{PANEL_PATH}/xray/raw')
@app.get(f'/{PANEL_PATH}/xray/base64')
def xray_export():
    payload='{}'
    if request.path.endswith('/base64'): payload=base64.b64encode(payload.encode()).decode()
    return (payload,200,{'Content-Type':'application/json; charset=utf-8'})

@app.get(f'/{PANEL_PATH}/wg.conf')
@app.get(f'/{PANEL_PATH}/wireguard.conf')
@app.get('/wg.conf')
def wg_export(): return ('# WireGuard is not enabled in this Python edition.\n',200,{'Content-Type':'text/plain; charset=utf-8'})

@app.get('/knight-assets/<path:name>')
@app.get('/assets/<path:name>')
@app.get(f'/{PANEL_PATH}/assets/<path:name>')
def legacy_assets(name):
    allowed = {'logo.png','logo.jpg','bg.jpg','bg.png','cozybg.jpg','home.jpg','app.css','app.js'}
    if name not in allowed: abort(404)
    target = BASE / name
    if not target.exists(): abort(404)
    return send_from_directory(target.parent, target.name)

@app.get(f'/{PANEL_PATH}/app.css')
@app.get('/app.css')
@app.get('/knight-assets/app.css')
def app_css(): return send_from_directory(BASE,'app.css',mimetype='text/css')

@app.get(f'/{PANEL_PATH}/app.js')
@app.get('/app.js')
@app.get('/knight-assets/app.js')
def app_js(): return send_from_directory(BASE,'app.js',mimetype='application/javascript')

@app.get('/favicon.ico')
def favicon():
    p=BASE/'logo.png'
    return send_from_directory(p.parent,p.name) if p.exists() else ('',204)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=PORT, threaded=True)
