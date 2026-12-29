import base64, hashlib, hmac, json, mimetypes, os, re, secrets, threading, time, io, zipfile
from datetime import date, datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, quote
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'demo-data.json'
LOCK = threading.RLock()
SESSIONS = {}
AUTH = HERE.parent / 'demo-auth.json'
NOTIFICATION_READS = HERE.parent / 'notification-reads.json'  # Private, recipient-scoped local state.
PRIVATE_FILES = HERE.parent / 'private-uploads'  # Not in the static-file allowlist.
# Client access is fictional and separate; Main Admin and employees choose their own credentials.
CLIENT = {'username':'client', 'password':'ClientDemo!26', 'role':'client', 'name':'Akosua Owusu', 'client_id':'CL-001'}
def auth_load():
    if not AUTH.exists(): return {'admin':None,'employees':{},'invitations':{}}
    with AUTH.open(encoding='utf-8') as f: return json.load(f)
def auth_save(data):
    tmp=AUTH.with_suffix('.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,AUTH)
def validate_credentials(username,password,min_length=12):
    username=str(username or '').strip().lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9._-]{2,31}',username) or username=='client': raise ValueError('Choose a username of 3–32 letters, numbers, dots, dashes or underscores (not client).')
    if not isinstance(password,str) or len(password)<min_length or len(password)>256: raise ValueError(f'Choose a password of {min_length}–256 characters.')
    return username
def password_record(username,password,name,role):
    salt=secrets.token_hex(16)
    return {'username':username,'name':name,'role':role,'salt':salt,'password_hash':hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),bytes.fromhex(salt),240000).hex()}
def password_ok(record,password):
    return hmac.compare_digest(record['password_hash'],hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),bytes.fromhex(record['salt']),240000).hex())
def public_user(user):
    return {k:user[k] for k in ('username','name','role','client_id') if k in user}

def seed():
    return {'branding': {'name':'Nartey Law Firm','app_name':'Your Desk Flow','primary':'#123b91','accent':'#f7c943','logo':''},
      'clients':[{'id':'CL-001','name':'Akosua Owusu','type':'Individual','email':'akosua@example.test','phone':'+233 20 000 0001'}, {'id':'CL-002','name':'Golden Palm Ventures','type':'Business','email':'hello@example.test','phone':'+233 20 000 0002'}, {'id':'CL-003','name':'Kojo Asare','type':'Individual','email':'kojo@example.test','phone':'+233 20 000 0003'}],
      'staff':[{'name':'Ama Mensah','role':'Managing Partner','initials':'AM'}, {'name':'Kwame Boateng','role':'Senior Associate','initials':'KB'}, {'name':'Esi Adjei','role':'Associate','initials':'EA'}],
      'cases':[{'id':'NLF-2401','title':'Property transfer & conveyance','client_id':'CL-001','area':'Property law','status':'In progress','staff':'Ama Mensah','next':'Review transfer documents','due':'2027-01-14','progress':70,'internal':'Staff only: Verify title search before drafting final terms.'}, {'id':'NLF-2402','title':'Commercial agreement review','client_id':'CL-002','area':'Corporate','status':'In review','staff':'Kwame Boateng','next':'Send agreement for review','due':'2027-01-19','progress':45,'internal':'Staff only: Discuss liability cap with partner.'}, {'id':'NLF-2403','title':'Estate administration','client_id':'CL-003','area':'Probate','status':'In progress','staff':'Esi Adjei','next':'Prepare inventory','due':'2027-01-26','progress':30,'internal':'Staff only: Await registry confirmation.'}],
      'updates':[{'id':'U1','case_id':'NLF-2401','date':'2026-12-04','title':'Title search completed','body':'The initial title search is complete. We are reviewing the transfer documents and will keep you updated.','approved':True}, {'id':'U2','case_id':'NLF-2401','date':'2026-12-07','title':'Draft review in progress','body':'Internal draft is being checked by the team.','approved':False}, {'id':'U3','case_id':'NLF-2402','date':'2026-12-03','title':'Agreement received','body':'We have received the agreement for review.','approved':True}],
      'tasks':[{'id':'T1','case_id':'NLF-2401','title':'Review transfer documents','due':'2027-01-14','assignee':'Ama Mensah','done':False}, {'id':'T2','case_id':'NLF-2402','title':'Send agreement for review','due':'2027-01-19','assignee':'Kwame Boateng','done':False}, {'id':'T3','case_id':'NLF-2403','title':'Prepare estate inventory','due':'2027-01-26','assignee':'Esi Adjei','done':False}],
      'invoices':[{'id':'INV-1001','client_id':'CL-001','case_id':'NLF-2401','amount':4500,'status':'Awaiting payment','due':'2027-01-15'}, {'id':'INV-1002','client_id':'CL-002','case_id':'NLF-2402','amount':8200,'status':'Draft','due':'2027-01-20'}, {'id':'INV-1003','client_id':'CL-003','case_id':'NLF-2403','amount':3100,'status':'Paid','due':'2026-12-01'}],
      'questions':[{'id':'Q1','case_id':'NLF-2401','text':'Please confirm your preferred date for signing the transfer documents.','answer':'','date':'2026-12-05'}], 'documents':[]}

def load():
    if not DATA.exists():
        save(seed())
    with DATA.open(encoding='utf-8') as f: data=json.load(f)
    # Add fictional examples to older demo data without replacing any existing records.
    data.setdefault('hr', {'metrics':[{'id':'M-DEMO1','title':'Quality of work','description':'Accuracy, care and completeness of assigned work.'},{'id':'M-DEMO2','title':'Timeliness','description':'Meeting agreed deadlines and communicating delays.'},{'id':'M-DEMO3','title':'Teamwork','description':'Constructive collaboration and support for colleagues.'}], 'assignments':{'Kwame Boateng':['M-DEMO1','M-DEMO2'],'Esi Adjei':['M-DEMO1','M-DEMO3']},'appraisals':[]})
    return data
def save(data):
    tmp=DATA.with_suffix('.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,DATA)
def active_member(data, name):
    return any(s['name']==name and not s.get('inactive',False) for s in data['staff'])

def client_links(data, cid):
    # Check direct client links and indirect references to linked cases/invoices.
    case_ids={c['id'] for c in data.get('cases',[]) if c.get('client_id')==cid}
    invoice_ids={i['id'] for i in data.get('invoices',[]) if i.get('client_id')==cid or i.get('case_id') in case_ids}
    def linked(value):
        if isinstance(value,dict):
            if value.get('client_id')==cid or value.get('case_id') in case_ids or value.get('invoice_id') in invoice_ids: return True
            return any(linked(v) for v in value.values())
        if isinstance(value,list): return any(linked(v) for v in value)
        return False
    return cid==CLIENT['client_id'] or any(linked(v) for k,v in data.items() if k!='clients')

def staff_deletion_reasons(data, auth, person):
    name=person['name']; reasons=[]
    if not person.get('inactive'): reasons.append('Deactivate this team member first.')
    admin=auth.get('admin') or {}
    if name.casefold()==str(admin.get('name','')).casefold(): reasons.append('The Main Admin account is protected.')
    identifiers={name.casefold()}
    identifiers.update(str(username).casefold() for username,account in auth.get('employees',{}).items() if account.get('name')==name)
    def refers(value):
        if isinstance(value,dict): return any((isinstance(k,str) and k.casefold() in identifiers) or refers(v) for k,v in value.items())
        if isinstance(value,list): return any(refers(v) for v in value)
        return isinstance(value,str) and value.casefold() in identifiers
    labels={'cases':'case assignments','tasks':'case tasks or reminders','updates':'case updates','documents':'documents','hr':'appraisals or HR history','leave_requests':'leave requests','matter_documents':'matter documents','matter_notes':'progress notes','matter_tasks':'matter checklist history','questions':'client questions','invoices':'billing records'}
    linked=[labels.get(k,'other work history') for k,v in data.items() if k not in ('staff','clients','branding') and refers(v)]
    if linked: reasons.append('Linked '+', '.join(dict.fromkeys(linked))+' must be preserved. Keep this member deactivated instead.')
    return reasons

def safe_matter_documents(data, ids=None):
    return [{k:v for k,v in d.items() if k!='file_key'} for d in data.get('matter_documents',[]) if ids is None or d.get('case_id') in ids]

def now_stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

def validate_deadline(value):
    if not isinstance(value,str): raise ValueError('Choose a valid deadline.')
    if value:
        try:
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value): raise ValueError()
            date.fromisoformat(value)
        except ValueError: raise ValueError('Choose a valid deadline.')
    return value

def validate_matter_file(name, content):
    name=text(name,100)
    if not name or name in ('.','..') or '/' in name or '\\' in name or any(ord(c)<32 for c in name): raise ValueError('Choose a valid file name.')
    ext=Path(name).suffix.lower()
    if ext not in ('.pdf','.doc','.docx','.xlsx','.txt','.png','.jpg','.jpeg'): raise ValueError('Use a PDF, Word, Excel, text, PNG or JPEG file.')
    if not isinstance(content,str): raise ValueError('Choose a file.')
    try: raw=base64.b64decode(content,validate=True)
    except (ValueError,TypeError): raise ValueError('File data is invalid.')
    if not raw or len(raw)>3*1024*1024: raise ValueError('Choose a non-empty file of at most 3 MB.')
    valid=False
    if ext=='.pdf': valid=raw.startswith(b'%PDF-')
    elif ext=='.doc': valid=raw.startswith(bytes.fromhex('D0CF11E0A1B11AE1'))
    elif ext=='.png': valid=raw.startswith(bytes.fromhex('89504E470D0A1A0A'))
    elif ext in ('.jpg','.jpeg'): valid=raw.startswith(bytes.fromhex('FFD8FF'))
    elif ext=='.txt':
        try: raw.decode('utf-8-sig'); valid=b'\x00' not in raw
        except UnicodeDecodeError: pass
    elif ext in ('.docx','.xlsx'):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                entries=z.infolist(); names={entry.filename for entry in entries}
                valid=len(entries)<=2000 and sum(entry.file_size for entry in entries)<=40*1024*1024 and '[Content_Types].xml' in names and ('word/document.xml' if ext=='.docx' else 'xl/workbook.xml') in names
        except (zipfile.BadZipFile,ValueError): pass
    if not valid: raise ValueError('File contents do not match the chosen file type, or the file is invalid.')
    return name,raw

def public_state(data,user):
    if user['role']=='staff':
        auth=auth_load()
        return {**data,'matter_documents':safe_matter_documents(data),'team_delete_eligibility':{s['name']:staff_deletion_reasons(data,auth,s) for s in data['staff'] if s.get('inactive')}}
    if user['role']=='employee':
        cases=[c for c in data['cases'] if c['staff']==user['name']]; ids={c['id'] for c in cases}; cids={c['client_id'] for c in cases}
        # Only explicitly shared, historical fields from this employee's own records.
        appraisals=[{k:a.get(k,'') for k in ('metric_title','metric_description','period','rating','date')} for a in data.get('hr',{}).get('appraisals',[]) if a.get('staff')==user['name']]
        return {'appraisals':appraisals,'branding':data['branding'],'cases':cases,'clients':[c for c in data['clients'] if c['id'] in cids], 'tasks':[t for t in data['tasks'] if t['case_id'] in ids], 'updates':[u for u in data['updates'] if u['case_id'] in ids], 'documents':[{k:v for k,v in d.items() if k!='content'} for d in data['documents'] if d.get('case_id') in ids and not d.get('invoice_id')], 'leave_requests':[r for r in data.get('leave_requests',[]) if r.get('username')==user['username']], 'matter_documents':safe_matter_documents(data,ids), 'matter_notes':[n for n in data.get('matter_notes',[]) if n.get('case_id') in ids], 'matter_tasks':[t for t in data.get('matter_tasks',[]) if t.get('case_id') in ids]}
    cid=user['client_id']; cases=[c for c in data['cases'] if c['client_id']==cid]; ids={c['id'] for c in cases}
    safe_cases=[{k:v for k,v in c.items() if k not in ('internal','work_status','matter_deadline')} for c in cases]
    return {'branding':data['branding'],'clients':[c for c in data['clients'] if c['id']==cid], 'cases':safe_cases,
      'updates':[u for u in data['updates'] if u['case_id'] in ids and u['approved']],
      'questions':[q for q in data['questions'] if q['case_id'] in ids],
      'documents':[{k:v for k,v in d.items() if k!='content'} for d in data['documents'] if d.get('case_id') in ids and not d.get('staff_only')]}
def notification_items(data, user):
    # Build only from records this recipient can currently access. IDs are
    # recipient-specific, so the same record cannot transfer read status.
    role=user['role']; recipient=role+':'+user['username']; items=[]
    def add(kind, key, title, detail, target):
        if not key: return
        ident=hashlib.sha256((recipient+'\0'+kind+'\0'+str(key)).encode('utf-8')).hexdigest()
        items.append({'id':ident,'title':title,'detail':str(detail or ''),'target':target})
    cases=data.get('cases',[])
    if role=='staff':
        for u in data.get('updates',[]):
            if not u.get('approved') and any(c.get('id')==u.get('case_id') for c in cases):
                add('pending-update',u.get('id'),'Case update awaiting approval',u.get('case_id'),{'page':'updates'})
        for r in data.get('leave_requests',[]):
            if r.get('status')=='Pending': add('pending-leave',r.get('id'),'Leave request awaiting review',r.get('staff'),{'page':'leave-approvals'})
        for q in data.get('questions',[]):
            if q.get('answer') and any(c.get('id')==q.get('case_id') for c in cases): add('client-answer',q.get('id'),'Client answered a question',q.get('case_id'),{'page':'updates'})
    elif role=='employee':
        own=[c for c in cases if c.get('staff')==user.get('name')]; ids={c.get('id') for c in own}
        for c in own: add('assigned-matter',c.get('id'),'Assigned case file',c.get('id'),{'page':'matter','case_id':c.get('id')})
        for t in data.get('tasks',[]):
            if t.get('case_id') in ids and not t.get('done'): add('reminder',t.get('id'),'Open reminder on your case',t.get('case_id'),{'page':'tasks'})
        for r in data.get('leave_requests',[]):
            if r.get('username')==user['username'] and r.get('status') in ('Approved','Declined'):
                add('leave-decision-'+r['status'],r.get('id'),'Leave request '+r['status'].lower(),r.get('type'),{'page':'leave'})
        for a in data.get('hr',{}).get('appraisals',[]):
            if a.get('staff')==user.get('name'): add('appraisal',a.get('id'),'Appraisal recorded',a.get('period'),{'page':'appraisals'})
    elif role=='client':
        ids={c.get('id') for c in cases if c.get('client_id')==user.get('client_id')}
        for u in data.get('updates',[]):
            if u.get('case_id') in ids and u.get('approved'): add('approved-update',u.get('id'),'Approved case update',u.get('case_id'),{'page':'mycases'})
        for q in data.get('questions',[]):
            if q.get('case_id') in ids and not q.get('answer'): add('client-question',q.get('id'),'Your legal team has a question',q.get('case_id'),{'page':'questions'})
    return items

def notification_reads():
    if not NOTIFICATION_READS.exists(): return {}
    with NOTIFICATION_READS.open(encoding='utf-8') as f: return json.load(f)
def save_notification_reads(reads):
    tmp=NOTIFICATION_READS.with_suffix('.tmp'); tmp.write_text(json.dumps(reads,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,NOTIFICATION_READS)
def notification_list(data,user):
    recipient=user['role']+':'+user['username']; read=set(notification_reads().get(recipient,[]))
    return [{**n,'read':n['id'] in read} for n in notification_items(data,user)]

def idnew(prefix): return prefix + secrets.token_hex(4).upper()

def text(v, limit=1000): return str(v or '').strip()[:limit]
class Handler(BaseHTTPRequestHandler):
    server_version='NarteyDemo/1.0'
    def log_message(self, fmt, *args): pass
    def respond(self,status,body,ctype='application/json; charset=utf-8',extra=None):
        raw=body if isinstance(body,bytes) else (json.dumps(body,ensure_ascii=False).encode() if ctype.startswith('application/json') else body.encode('utf-8'))
        self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        for k,v in (extra or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(raw)
    def allowed_host(self): return self.headers.get('Host','').lower() in ('127.0.0.1:8765','localhost:8765')
    def session(self):
        cookie=self.headers.get('Cookie',''); token=next((x.strip()[8:] for x in cookie.split(';') if x.strip().startswith('session=')),None)
        record=SESSIONS.get(token)
        if not record or time.time()-record['time']>8*3600: return None
        user=record['user']
        if user['role']=='employee':
            with LOCK:
                account=auth_load().get('employees',{}).get(user['username'])
                if not account or account.get('name')!=user['name'] or not active_member(load(),user['name']):
                    SESSIONS.pop(token,None); return None
        return user
    def parse_body(self):
        n=int(self.headers.get('Content-Length','0'))
        if n>5*1024*1024: raise ValueError('File is too large. Maximum 3 MB.')
        return json.loads(self.rfile.read(n) or b'{}')
    def do_GET(self):
        if not self.allowed_host(): return self.respond(403,{'error':'Local access only.'})
        path=urlparse(self.path).path
        if path in ('/','/index.html','/app.js','/style.css','/addon.js','/addon.css','/hr.js','/auth.js','/workflows.js','/matter.js'):
            name='index.html' if path in ('/','/index.html') else path[1:]; f=HERE/name
            return self.respond(200,f.read_bytes(),mimetypes.guess_type(name)[0]+'; charset=utf-8')
        if path=='/api/branding':
            with LOCK: return self.respond(200,{'branding':load()['branding']})
        if path=='/api/auth/status':
            with LOCK: return self.respond(200,{'admin_setup':auth_load()['admin'] is not None})
        user=self.session()
        if path=='/api/session': return self.respond(200,{'user':public_user(user) if user else None})
        if not user: return self.respond(401,{'error':'Please sign in.'})
        with LOCK:
            data=load()
            if path=='/api/state':
                state=public_state(data,user)
                if user['role']=='staff': state={**state,'documents':[{k:v for k,v in d.items() if k!='content'} for d in state['documents']]}
                return self.respond(200,state)
            if path=='/api/notifications':
                return self.respond(200,{'notifications':notification_list(data,user)})
            if path=='/api/hr':
                return self.respond(200,data['hr']) if user['role']=='staff' else self.respond(403,{'error':'Main Admin only.'})
            if path.startswith('/api/matter-document/'):
                doc=next((d for d in data.get('matter_documents',[]) if d['id']==path.rsplit('/',1)[-1]),None)
                allowed=user['role']=='staff' or (user['role']=='employee' and doc and any(c['id']==doc['case_id'] and c['staff']==user['name'] for c in data['cases']))
                if not doc or not allowed or not re.fullmatch(r'[0-9a-f]{48}',doc.get('file_key','')): return self.respond(404,{'error':'Not found.'})
                f=PRIVATE_FILES/doc['file_key']
                if not f.is_file(): return self.respond(404,{'error':'File not found.'})
                return self.respond(200,f.read_bytes(),'application/octet-stream',{'Content-Disposition':"attachment; filename=\"download\"; filename*=UTF-8''"+quote(doc['name'],safe='')})
            if path.startswith('/api/document/'):
                doc=next((d for d in data['documents'] if d['id']==path.rsplit('/',1)[-1]),None)
                ids={c['id'] for c in data['cases'] if c['client_id']==user.get('client_id')}
                employee_ids={c['id'] for c in data['cases'] if c['staff']==user.get('name')}
                if not doc or 'content' not in doc or (user['role']=='client' and (doc.get('staff_only') or doc.get('case_id') not in ids)) or (user['role']=='employee' and (doc.get('invoice_id') or doc.get('case_id') not in employee_ids)): return self.respond(404,{'error':'Not found.'})
                # Download rather than execute uploads on the demo origin; preserve the extension.
                filename=doc.get('name','document').replace('\\','_').replace('/','_')
                return self.respond(200,base64.b64decode(doc['content']), 'application/octet-stream', {'Content-Disposition':"attachment; filename=\"download\"; filename*=UTF-8''"+quote(filename,safe='')})
        return self.respond(404,{'error':'Not found.'})
    def do_POST(self):
        if not self.allowed_host(): return self.respond(403,{'error':'Local access only.'})
        origin=self.headers.get('Origin')
        if origin and origin not in ('http://127.0.0.1:8765','http://localhost:8765'): return self.respond(403,{'error':'Invalid origin.'})
        path=urlparse(self.path).path
        try:
            body=self.parse_body()
            if path=='/api/admin/setup':
                with LOCK:
                    auth=auth_load()
                    if auth['admin'] is not None: return self.respond(403,{'error':'Main Admin setup is already complete.'})
                    password=body.get('password'); username=validate_credentials(body.get('username'),password)
                    auth['admin']=password_record(username,password,'Main Admin','staff'); auth_save(auth)
                    token=secrets.token_urlsafe(32); SESSIONS[token]={'user':public_user(auth['admin']),'time':time.time()}
                return self.respond(200,{'ok':True},extra={'Set-Cookie':'session='+token+'; HttpOnly; SameSite=Strict; Path=/'})
            if path=='/api/register':
                with LOCK:
                    auth=auth_load(); code=str(body.get('code') or ''); key=hashlib.sha256(code.encode()).hexdigest(); invitation=auth['invitations'].get(key)
                    if not invitation or invitation['expires']<time.time(): return self.respond(400,{'error':'Invalid or expired invitation.'})
                    name=invitation['name']; password=body.get('password'); username=validate_credentials(body.get('username'),password,min_length=6)
                    if not auth['admin'] or username==auth['admin']['username'] or username in auth['employees']: raise ValueError('That username is already in use.')
                    if any(e['name']==name for e in auth['employees'].values()): raise ValueError('This team member already has an account.')
                    if not active_member(load(),name): raise ValueError('Team member is inactive or no longer in the directory.')
                    auth['employees'][username]=password_record(username,password,name,'employee')
                    # Invalidate all invitations for this member once registered.
                    auth['invitations']={k:v for k,v in auth['invitations'].items() if v['name']!=name}; auth_save(auth)
                return self.respond(200,{'ok':True})
            if path=='/api/login':
                username=text(body.get('username'),32).lower(); password=body.get('password'); mode=body.get('mode')
                if not isinstance(password,str) or len(password)>256: return self.respond(401,{'error':'Incorrect account details.'})
                with LOCK:
                    auth=auth_load(); record=auth['admin'] if mode=='admin' else auth['employees'].get(username) if mode=='employee' else CLIENT if mode=='client' else None
                    valid=bool(record and record['username']==username and (hmac.compare_digest(record['password'],password) if mode=='client' else password_ok(record,password)))
                    if not valid: return self.respond(401,{'error':'Incorrect account details for this sign-in type.'})
                    if mode=='employee' and not active_member(load(),record['name']): return self.respond(403,{'error':'This staff account is inactive. Contact the Main Admin.'})
                    user=public_user(record); token=secrets.token_urlsafe(32); SESSIONS[token]={'user':user,'time':time.time()}
                return self.respond(200,{'ok':True,'role':user['role']},extra={'Set-Cookie':'session='+token+'; HttpOnly; SameSite=Strict; Path=/'})
            if path=='/api/logout':
                cookie=self.headers.get('Cookie',''); token=next((x.strip()[8:] for x in cookie.split(';') if x.strip().startswith('session=')),None); SESSIONS.pop(token,None)
                return self.respond(200,{'ok':True},extra={'Set-Cookie':'session=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/'})
            user=self.session()
            if not user: return self.respond(401,{'error':'Please sign in.'})
            with LOCK:
                data=load(); role=user['role']; case_ids={c['id'] for c in data['cases'] if role=='staff' or (role=='employee' and c['staff']==user['name']) or (role=='client' and c['client_id']==user.get('client_id'))}
                pending_file=None
                if path in ('/api/notifications/read','/api/notifications/open'):
                    item=next((n for n in notification_items(data,user) if n['id']==body.get('id')),None)
                    if not item: return self.respond(404,{'error':'Notification is no longer available.'})
                    reads=notification_reads(); recipient=role+':'+user['username']; seen=set(reads.get(recipient,[])); seen.add(item['id']); reads[recipient]=sorted(seen); save_notification_reads(reads)
                    return self.respond(200,{'ok':True,'target':item['target']} if path.endswith('/open') else {'ok':True})
                if path=='/api/matter/status' and role in ('staff','employee'):
                    case=next((c for c in data['cases'] if c['id']==body.get('case_id') and c['id'] in case_ids),None)
                    if not case: return self.respond(404,{'error':'Matter not found.'})
                    status=body.get('status')
                    if status not in ('Not started','In progress','Completed'): raise ValueError('Choose a valid matter status.')
                    case['work_status']=status
                elif path=='/api/matter/document' and role in ('staff','employee'):
                    case_id=text(body.get('case_id'),30)
                    if case_id not in case_ids: return self.respond(404,{'error':'Matter not found.'})
                    name,raw=validate_matter_file(body.get('name'),body.get('content'))
                    PRIVATE_FILES.mkdir(parents=True,exist_ok=True)
                    key=secrets.token_hex(24); pending_file=PRIVATE_FILES/key
                    with pending_file.open('xb') as f: f.write(raw)
                    data.setdefault('matter_documents',[]).insert(0,{'id':idnew('MD-'),'case_id':case_id,'name':name,'file_key':key,'added_by':user['name'],'added_at':now_stamp()})
                elif path=='/api/matter/note' and role in ('staff','employee'):
                    case_id=text(body.get('case_id'),30); message=text(body.get('body'),2000)
                    if case_id not in case_ids: return self.respond(404,{'error':'Matter not found.'})
                    if not message: raise ValueError('Enter a progress note.')
                    data.setdefault('matter_notes',[]).insert(0,{'id':idnew('MN-'),'case_id':case_id,'body':message,'added_by':user['name'],'added_at':now_stamp()})
                elif path=='/api/matter/task' and role in ('staff','employee'):
                    case_id=text(body.get('case_id'),30); title=text(body.get('title'),200)
                    if case_id not in case_ids: return self.respond(404,{'error':'Matter not found.'})
                    if not title: raise ValueError('Enter a task.')
                    data.setdefault('matter_tasks',[]).insert(0,{'id':idnew('MT-'),'case_id':case_id,'title':title,'done':False,'added_by':user['name'],'added_at':now_stamp()})
                elif path=='/api/matter/task-status' and role in ('staff','employee'):
                    task=next((t for t in data.get('matter_tasks',[]) if t['id']==body.get('id') and t['case_id'] in case_ids),None)
                    if not task: return self.respond(404,{'error':'Matter task not found.'})
                    if not isinstance(body.get('done'),bool): raise ValueError('Choose a valid task status.')
                    task.update(done=body['done'],changed_by=user['name'],changed_at=now_stamp())
                elif path=='/api/client/status' and role=='staff':
                    cid=text(body.get('id'),40); action=body.get('action'); client=next((c for c in data['clients'] if c['id']==cid),None)
                    if not client or action not in ('archive','restore','delete'): raise ValueError('Choose a valid client and action.')
                    if action=='delete':
                        if body.get('confirmed') is not True: raise ValueError('Confirm permanent deletion.')
                        if client_links(data,cid): raise ValueError('This client has linked records or portal access. Archive instead.')
                        data['clients'].remove(client)
                    else: client['archived']=(action=='archive')
                elif path=='/api/team/delete' and role=='staff':
                    name=text(body.get('name'),80); person=next((s for s in data['staff'] if s['name']==name),None)
                    if not person: return self.respond(404,{'error':'Team member not found.'})
                    if body.get('confirm_name')!=name: raise ValueError('Type the team member’s exact name to confirm permanent deletion.')
                    auth=auth_load(); reasons=staff_deletion_reasons(data,auth,person)
                    if reasons: raise ValueError(' '.join(reasons))
                    original_auth=json.loads(json.dumps(auth)); data['staff'].remove(person)
                    auth['employees']={u:a for u,a in auth.get('employees',{}).items() if a.get('name')!=name}
                    auth['invitations']={k:v for k,v in auth.get('invitations',{}).items() if v.get('name')!=name}
                    auth_save(auth)
                    try: save(data)
                    except Exception:
                        auth_save(original_auth)
                        raise
                    for token,session in list(SESSIONS.items()):
                        if session['user'].get('role')=='employee' and session['user'].get('name')==name: SESSIONS.pop(token,None)
                    return self.respond(200,{'ok':True})
                elif path=='/api/team/role' and role=='staff':
                    name=body.get('name'); job=body.get('role')
                    if not isinstance(name,str) or not isinstance(job,str): raise ValueError('Choose a valid team member and role.')
                    person=next((s for s in data['staff'] if s['name']==name),None)
                    if not person: return self.respond(404,{'error':'Team member not found.'})
                    job=job.strip()
                    if not job or len(job)>80 or any(ord(c)<32 or ord(c)==127 for c in job): raise ValueError('Enter a role of 1–80 characters on one line.')
                    # Directory job title only; authentication and permissions are unchanged.
                    person['role']=job
                elif path=='/api/team/status' and role=='staff':
                    name=text(body.get('name'),80); action=body.get('action'); person=next((s for s in data['staff'] if s['name']==name),None)
                    if not person or action not in ('deactivate','reactivate'): raise ValueError('Choose a valid team member and action.')
                    # The sole Main Admin account is separate from the staff directory and cannot be deactivated here.
                    if name==auth_load().get('admin',{}).get('name'): raise ValueError('The sole Main Admin cannot be deactivated.')
                    person['inactive']=(action=='deactivate')
                    if action=='deactivate':
                        for token,session in list(SESSIONS.items()):
                            if session['user'].get('role')=='employee' and session['user'].get('name')==name: SESSIONS.pop(token,None)
                elif path=='/api/leave/request' and role=='employee':
                    kind=text(body.get('type'),40); start=text(body.get('start'),10); end=text(body.get('end'),10); reason=text(body.get('reason'),1000)
                    if kind not in ('Annual leave','Sick leave','Personal leave','Other'): raise ValueError('Choose a leave type.')
                    try:
                        start_date=date.fromisoformat(start); end_date=date.fromisoformat(end)
                        if start_date.isoformat()!=start or end_date.isoformat()!=end or end_date<start_date: raise ValueError()
                    except ValueError: raise ValueError('Choose valid dates; the end date must not precede the start date.')
                    data.setdefault('leave_requests',[]).insert(0,{'id':idnew('L-'),'username':user['username'],'staff':user['name'],'type':kind,'start':start,'end':end,'reason':reason,'status':'Pending','submitted':time.strftime('%Y-%m-%d')})
                elif path=='/api/leave/review' and role=='staff':
                    request=next((r for r in data.get('leave_requests',[]) if r['id']==body.get('id')),None); decision=body.get('decision')
                    if not request or request['status']!='Pending' or decision not in ('Approved','Declined'): raise ValueError('Choose a pending request and a valid decision.')
                    request.update(status=decision,reviewed=time.strftime('%Y-%m-%d'),reviewed_by=user['name'])
                elif path=='/api/invite' and role=='staff':
                    name=text(body.get('staff'),80); auth=auth_load()
                    if not active_member(data,name): raise ValueError('Choose an active team member.')
                    if any(e['name']==name for e in auth['employees'].values()): raise ValueError('This team member already has an account.')
                    code=secrets.token_urlsafe(24); key=hashlib.sha256(code.encode()).hexdigest()
                    auth['invitations'][key]={'name':name,'expires':time.time()+24*3600}; auth_save(auth)
                    return self.respond(200,{'code':code,'expires_in_hours':24})
                elif path=='/api/hr/metric' and role=='staff':
                    hr=data['hr']; mid=text(body.get('id'),40); title=text(body.get('title'),120); description=text(body.get('description'),500)
                    if not title or not description: raise ValueError('Enter a metric title and description.')
                    if mid:
                        metric=next((m for m in hr['metrics'] if m['id']==mid),None)
                        if not metric: raise ValueError('Metric not found.')
                        metric.update(title=title,description=description)
                    else: hr['metrics'].append({'id':idnew('M-'),'title':title,'description':description})
                elif path=='/api/hr/assign' and role=='staff':
                    name=text(body.get('staff'),80); mids=body.get('metrics')
                    if not any(s['name']==name for s in data['staff']) or not isinstance(mids,list) or any(not isinstance(x,str) or x not in {m['id'] for m in data['hr']['metrics']} for x in mids): raise ValueError('Choose a valid team member and metrics.')
                    data['hr']['assignments'][name]=list(dict.fromkeys(mids))
                elif path=='/api/hr/appraisal' and role=='staff':
                    import math
                    hr=data['hr']; name=text(body.get('staff'),80); mid=text(body.get('metric_id'),40); period=text(body.get('period'),80); notes=text(body.get('notes'),2000); metric=next((m for m in hr['metrics'] if m['id']==mid),None)
                    if not metric or not any(s['name']==name for s in data['staff']) or mid not in hr['assignments'].get(name,[]) or not period: raise ValueError('Choose a staff member, an assigned metric and a review period.')
                    rating=body.get('rating'); bonus=body.get('bonus')
                    if str(rating) not in ('1','2','3','4','5'): raise ValueError('Choose a rating from 1 to 5.')
                    if bonus not in ('',None):
                        try: bonus=float(bonus)
                        except (ValueError,TypeError): raise ValueError('Enter a valid proposed bonus.')
                        if not math.isfinite(bonus) or bonus<0 or bonus>1000000000: raise ValueError('Enter a valid proposed bonus.')
                        bonus=round(bonus,2)
                    else: bonus=None
                    hr['appraisals'].insert(0,{'id':idnew('A-'),'staff':name,'metric_id':mid,'metric_title':metric['title'],'metric_description':metric['description'],'period':period,'rating':int(rating),'notes':notes,'proposed_bonus':bonus,'date':time.strftime('%Y-%m-%d')})
                elif path=='/api/branding' and role=='staff':
                    b=data['branding']; name=text(body.get('name'),70); app_name=text(body.get('app_name',b.get('app_name','Your Desk Flow')),70); primary=text(body.get('primary'),7); accent=text(body.get('accent'),7); logo=body.get('logo',b['logo'])
                    import re
                    if not name or not app_name or not re.fullmatch(r'#[0-9a-fA-F]{6}',primary) or not re.fullmatch(r'#[0-9a-fA-F]{6}',accent): raise ValueError('Enter a firm name and valid colours.')
                    if logo and (not isinstance(logo,str) or not re.match(r'^data:image/(png|jpeg|webp);base64,',logo) or len(logo)>1400000): raise ValueError('Use a PNG, JPG or WebP logo under 1 MB.')
                    data['branding']={**b,'name':name,'app_name':app_name,'primary':primary,'accent':accent,'logo':logo}
                elif path=='/api/client' and role=='staff':
                    name=text(body.get('name'),120); kind=text(body.get('type'),30)
                    if not name or kind not in ('Individual','Business'): raise ValueError('Enter a name and choose a client type.')
                    data['clients'].append({'id':idnew('CL-'),'name':name,'type':kind,'email':text(body.get('email'),150),'phone':text(body.get('phone'),60)})
                elif path=='/api/case' and role=='staff':
                    cid=text(body.get('client_id'),30); title=text(body.get('title'),150); staff=text(body.get('staff'),80)
                    if not title or not any(c['id']==cid and not c.get('archived') for c in data['clients']) or not active_member(data,staff): raise ValueError('Enter a case title and choose an active client and team member.')
                    deadline=validate_deadline(body.get('deadline',body.get('due','')))
                    data['cases'].insert(0,{'id':idnew('NLF-'),'title':title,'client_id':cid,'area':text(body.get('area'),80) or 'General','status':'In progress','work_status':'Not started','staff':staff,'next':text(body.get('next'),150) or 'Not set','due':'','matter_deadline':deadline,'progress':0,'internal':text(body.get('internal'),1000)})
                elif path=='/api/team' and role=='staff':
                    name=text(body.get('name'),80); job=text(body.get('role'),80); selected=body.get('case_ids',[])
                    if not name or not job or not isinstance(selected,list) or any(x not in case_ids for x in selected): raise ValueError('Enter a name and role, and choose valid cases.')
                    if any(s['name'].casefold()==name.casefold() for s in data['staff']): raise ValueError('A team member with that name already exists.')
                    data['staff'].append({'name':name,'role':job,'initials':''.join(p[0] for p in name.split()[:2]).upper()})
                    for c in data['cases']:
                        if c['id'] in selected: c['staff']=name
                elif path=='/api/staff-document' and role=='staff':
                    case_id=text(body.get('case_id'),30); name=text(body.get('name'),100).replace('\\','_').replace('/','_'); content=body.get('content','')
                    if case_id not in case_ids or not name: raise ValueError('Choose a case and a file.')
                    raw=base64.b64decode(content,validate=True)
                    if not raw or len(raw)>3*1024*1024: raise ValueError('Choose a non-empty file under 3 MB.')
                    data['documents'].insert(0,{'id':idnew('D'),'case_id':case_id,'name':name,'date':time.strftime('%Y-%m-%d'),'content':content,'staff_only':True})
                elif path=='/api/reference' and role=='staff':
                    case_id=text(body.get('case_id'),30); name=text(body.get('name'),100); url=text(body.get('url'),2000); parsed=urlparse(url)
                    if case_id not in case_ids or not name or parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password: raise ValueError('Choose a case, a label and a valid HTTPS share link.')
                    host=parsed.hostname.lower()
                    if not (host in ('drive.google.com','docs.google.com','1drv.ms','onedrive.live.com','sharepoint.com') or host.endswith('.sharepoint.com')): raise ValueError('Use a Google Drive or OneDrive share link.')
                    data['documents'].insert(0,{'id':idnew('D'),'case_id':case_id,'name':name,'url':url,'date':time.strftime('%Y-%m-%d'),'staff_only':True})
                elif path=='/api/invoice' and role=='staff':
                    cid=text(body.get('client_id'),30); case_id=text(body.get('case_id'),30); description=text(body.get('description'),500); due=text(body.get('due'),10); status=text(body.get('status'),30)
                    try: amount=float(body.get('amount'))
                    except (ValueError,TypeError): raise ValueError('Enter a valid amount.')
                    import math
                    if not any(c['id']==cid and not c.get('archived') for c in data['clients']) or (case_id and not any(c['id']==case_id and c['client_id']==cid for c in data['cases'])): raise ValueError('Choose an active client and matching case.')
                    if not description or not math.isfinite(amount) or amount<0 or amount>1000000000 or not due or status not in ('Draft','Awaiting payment','Paid'): raise ValueError('Complete the invoice details with a valid amount and due date.')
                    invoice={'id':idnew('INV-'),'client_id':cid,'case_id':case_id,'amount':round(amount,2),'status':status,'due':due,'issued':text(body.get('issued'),10) or time.strftime('%Y-%m-%d'),'description':description}
                    attachment=body.get('attachment')
                    if attachment:
                        name=text(attachment.get('name'),100).replace('\\','_').replace('/','_'); content=attachment.get('content',''); raw=base64.b64decode(content,validate=True)
                        if not name.lower().endswith(('.pdf','.doc','.docx')) or not raw or len(raw)>3*1024*1024: raise ValueError('Use a PDF or Word file under 3 MB.')
                        data['documents'].insert(0,{'id':idnew('D'),'case_id':case_id,'invoice_id':invoice['id'],'name':name,'date':time.strftime('%Y-%m-%d'),'content':content,'staff_only':True})
                    data['invoices'].insert(0,invoice)
                elif path=='/api/invoice-attachment' and role=='staff':
                    inv=next((i for i in data['invoices'] if i['id']==body.get('invoice_id')),None); name=text(body.get('name'),100).replace('\\','_').replace('/','_'); content=body.get('content',''); raw=base64.b64decode(content,validate=True)
                    if not inv or not name.lower().endswith(('.pdf','.doc','.docx')) or not raw or len(raw)>3*1024*1024: raise ValueError('Choose an invoice and a PDF or Word file under 3 MB.')
                    data['documents'].insert(0,{'id':idnew('D'),'case_id':inv.get('case_id',''),'invoice_id':inv['id'],'name':name,'date':time.strftime('%Y-%m-%d'),'content':content,'staff_only':True})
                elif path=='/api/task' and role in ('staff','employee'):
                    task=next((t for t in data['tasks'] if t['id']==body.get('id') and t['case_id'] in case_ids),None)
                    if not task: raise ValueError('Reminder not found.')
                    task['done']=not task['done']
                elif path=='/api/update' and role in ('staff','employee'):
                    case_id=text(body.get('case_id'),30); title=text(body.get('title'),100); message=text(body.get('body'),2000)
                    if case_id not in case_ids or not title or not message: raise ValueError('Choose a case and fill in the update.')
                    data['updates'].insert(0,{'id':idnew('U'),'case_id':case_id,'date':time.strftime('%Y-%m-%d'),'title':title,'body':message,'approved':role=='staff' and body.get('approved') is True})
                elif path=='/api/approve' and role=='staff':
                    update=next((u for u in data['updates'] if u['id']==body.get('id')),None)
                    if not update: raise ValueError('Update not found.')
                    update['approved']=True
                elif path=='/api/question' and role=='client':
                    q=next((q for q in data['questions'] if q['id']==body.get('id') and q['case_id'] in case_ids),None); answer=text(body.get('answer'),2000)
                    if not q or not answer: raise ValueError('Enter an answer to your question.')
                    q['answer']=answer
                elif path=='/api/upload' and role=='client':
                    case_id=text(body.get('case_id'),30); name=text(body.get('name'),100).replace('\\','_').replace('/','_'); content=body.get('content','')
                    if case_id not in case_ids or not name: raise ValueError('Choose your case and a file.')
                    raw=base64.b64decode(content,validate=True)
                    if not raw or len(raw)>3*1024*1024: raise ValueError('Choose a non-empty file under 3 MB.')
                    data['documents'].insert(0,{'id':idnew('D'),'case_id':case_id,'name':name,'date':time.strftime('%Y-%m-%d'),'content':content})
                elif path=='/api/assign' and role=='staff':
                    case=next((c for c in data['cases'] if c['id']==body.get('case_id')),None); staff=text(body.get('staff'),80)
                    if not case or not active_member(data,staff): raise ValueError('Choose a valid case and active staff member.')
                    if 'deadline' in body:
                        case['matter_deadline']=validate_deadline(body['deadline'])
                    case['staff']=staff
                else: return self.respond(403,{'error':'This action is not available for your account.'})
                try: save(data)
                except Exception:
                    if pending_file: pending_file.unlink(missing_ok=True)
                    raise
            return self.respond(200,{'ok':True})
        except (ValueError,KeyError,TypeError,json.JSONDecodeError) as e: return self.respond(400,{'error':str(e) or 'Invalid request.'})
        except Exception as e:
            print('Error:',repr(e),flush=True); return self.respond(500,{'error':'Something went wrong in the demo.'})

if __name__=='__main__':
    load()
    try:
        server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    except OSError:
        print('Port 8765 is already in use. If the demo is already running, open http://127.0.0.1:8765'); input('Press Enter to close.'); raise SystemExit(1)
    (HERE.parent / 'demo.pid').write_text(str(os.getpid()), encoding='ascii')
    print('Nartey local demo is running at http://127.0.0.1:8765')
    print('Keep this window open while using the demo. Close it to stop.')
    server.serve_forever()
