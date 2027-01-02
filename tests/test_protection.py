"""Pokretanje: python -m unittest discover -s tests -v (Playwright, Chromium, OpenSSL)."""
import functools
import http.server
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import threading
import unittest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
STORE = 'mojesmene-v1'
SHIFT = dict(kind='day12', start='07:00', end='19:00')
DATE = '2026-03-03'


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Protection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        cls.root = root
        for name in ['index.html', 'sw.js', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png']:
            shutil.copy(ROOT / name, root)
        (root / 'old.html').write_bytes(subprocess.check_output(
            ['git', 'show', '504ad7c:index.html'], cwd=ROOT))
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-keyout', 'key', '-out', 'cert', '-days', '1', '-subj', '/CN=localhost'],
                       cwd=tmp.name, check=True, stderr=subprocess.DEVNULL)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0),
                functools.partial(Handler, directory=tmp.name))
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(root / 'cert', root / 'key')
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        cls.url = f'https://127.0.0.1:{server.server_port}/'
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(executable_path=shutil.which('chromium'),
            args=['--ignore-certificate-errors','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.c = self.browser.new_context(ignore_https_errors=True)
        self.addCleanup(self.c.close)
        self.c.set_default_timeout(4000)
        self.errors, self.dialogs = [], []
        self.accept = True
        self.p = self.page()

    def page(self, path=''):
        p = self.c.new_page()
        p.on('pageerror', lambda error: self.errors.append(str(error)))
        def dialog(d):
            self.dialogs.append(d.message)
            d.accept() if self.accept else d.dismiss()
        p.on('dialog', dialog)
        p.goto(self.url+path)
        return p

    def tearDown(self):
        self.assertFalse(self.errors)

    def add(self, day=DATE, p=None, kind='day12'):
        (p or self.p).evaluate("""async ([date,kind])=>{
          pick(date); $('kind').value=kind; $('kind').onchange();
          await $('form').onsubmit({preventDefault(){}});
        }""", [day,kind])

    def rows(self):
        return self.p.evaluate("JSON.parse(localStorage[store]||'{}')")

    def versions(self):
        return self.p.evaluate("""async()=>{await $('historyOpen').onclick();
          return [...$('versions').querySelectorAll(':scope > details > summary')].map(s=>s.textContent)}""")

    def export(self, button, p=None):
        p = p or self.p
        with p.expect_download() as download:
            p.evaluate("id=>$(id).click()",button)
        return json.loads(download.value.path().read_text())

    def load(self, data):
        self.p.set_input_files('#backupFile', dict(name='test.json',
            mimeType='application/json', buffer=json.dumps(data).encode()))

    def test_tabs(self):
        q = self.page()
        self.add()
        self.add('2026-03-04',q)
        self.assertEqual(len(self.rows()),2)
        q.evaluate("pick('2026-03-04')")
        q.evaluate("document.getElementById('undoBtn').onclick()")
        self.assertEqual(self.rows(),{DATE:SHIFT})

    def test_conflict(self):
        q = self.page()
        self.add()
        self.accept = False
        self.add(DATE,q,'night12')
        self.assertEqual(self.rows(),{DATE:SHIFT})
        self.assertIn('Sukob',self.dialogs[0])
        self.accept = True
        self.add(DATE,q,'night12')
        self.assertEqual(self.rows()[DATE]['kind'],'night12')

    def test_undo(self):
        self.add()
        self.p.evaluate("$('remove').onclick()")
        self.assertFalse(self.rows())
        self.add('2026-03-04')
        self.p.evaluate("$('undoDelete').onclick()")
        self.assertEqual(len(self.rows()),2)

    def test_daily(self):
        self.p.clock.install(time=1767276000000)
        for day in range(12):
            self.p.clock.set_fixed_time(1767276000000+86400000*day)
            self.add(f'2026-03-{day+1:02}')
        self.add('2026-03-20')
        self.assertEqual(len(self.versions()),10)
        self.assertIn('11 unosa', self.p.locator('#versions p').first.text_content())

    def test_clear_restore(self):
        self.add()
        self.accept = False
        self.p.evaluate('clearMonth()')
        self.assertTrue(self.rows())
        self.accept = True
        self.p.evaluate('clearMonth()')
        self.assertFalse(self.rows())
        self.assertIn('masovnog', self.versions()[0])
        with self.p.expect_navigation():
            self.p.evaluate("$('versions').querySelector('button').click()")
        self.assertEqual(self.rows(),{DATE:SHIFT})
        self.assertIn('vraćanja',self.versions()[0])

    def test_quota(self):
        self.add()
        self.p.evaluate("""()=>{for(let n=100000;n>=1;n=Math.floor(n/10)){
          try{while(true)localStorage.padding=(localStorage.padding||'')+'x'.repeat(n)}catch{} }}""")
        self.add('2026-03-04')
        self.assertEqual(self.rows(),{DATE:SHIFT})
        self.assertEqual(self.p.evaluate('entries'),self.rows())
        self.assertIn('Memorija',self.dialogs[-1])

    def test_bad_file(self):
        self.add()
        for raw in ['{',json.dumps({'format':'mojesmene-cloud-1','values':{STORE:'{"2026-02-31":{}}'}}),
                    json.dumps({'format':'mojesmene-cloud-1','values':{'access_token':'{}'}})]:
            self.p.evaluate("$('backupStatus').textContent=''")
            self.p.set_input_files('#backupFile', dict(name='bad.json',mimeType='application/json',buffer=raw.encode()))
            self.p.wait_for_function("$('backupStatus').textContent.length>0")
            self.assertEqual(self.rows(),{DATE:SHIFT})
        self.assertFalse(self.dialogs)

    def test_legacy(self):
        old = self.page('old.html')
        old.evaluate("pick('2026-03-03');$('form').requestSubmit()")
        self.p.reload()
        self.assertEqual(self.p.evaluate('entries'),{DATE:SHIFT})
        one = self.export('backup',old)
        old.evaluate("""()=>{localStorage[profileKey]=JSON.stringify([...profiles,{id:'p-test',name:'Test'}]);
          localStorage[store+':p-test']=localStorage[store];localStorage.password='private';
          localStorage[sessionKey]=JSON.stringify({access_token:'private'})}""")
        all_data = self.export('cloudBackup',old)
        self.p.evaluate('localStorage.clear()')
        for data in [one,all_data,all_data]:
            with self.p.expect_navigation():
                self.load(data)
            self.assertEqual(self.rows(),{DATE:SHIFT})
        self.assertIn('uvoza',self.versions()[0])
        self.p.evaluate("localStorage.password='private';localStorage.refresh_token='private'")
        new = self.export('backupAll')
        self.assertEqual(new,all_data)
        self.assertNotIn('private',json.dumps(new))
        self.assertEqual(self.export('backup')['entries'],{DATE:SHIFT})

    def test_offline(self):
        self.p.wait_for_function('!!navigator.serviceWorker.controller')
        self.c.set_offline(True)
        self.add()
        self.p.reload()
        self.assertEqual(self.p.evaluate('entries'),{DATE:SHIFT})
        self.assertIn('mojesmene-v095',self.p.evaluate('caches.keys()'))

    def test_simultaneous(self):
        q = self.page()
        for page, date in [(self.p,DATE),(q,'2026-03-04')]:
            page.evaluate("""d=>{entries[d]={kind:'day12',start:'07:00',end:'19:00'};
                window.done=persist()}""",date)
        for page in [self.p,q]:
            self.assertTrue(page.evaluate('window.done'),self.dialogs)
        self.assertEqual(len(self.rows()),2)
        self.assertEqual(len(self.versions()),1)

    def test_partial_import(self):
        self.add()
        one = self.export('backup')
        one['entries'] = {}
        one['settings']['rate'] = 700
        self.p.evaluate("""()=>{const original=Storage.prototype.setItem;
          Storage.prototype.setItem=function(k,v){
            if(k===extraStore)throw new DOMException('puno','QuotaExceededError');
            original.call(this,k,v);
          }}""")
        self.load(one)
        self.p.wait_for_function("$('backupStatus').textContent.includes('prostora')")
        self.assertEqual(self.rows(),{DATE:SHIFT})
        self.assertIn('uvoza',self.versions()[0])

    def test_failed_history(self):
        self.p.evaluate("()=>{indexedDB.open=()=>{throw new DOMException('puno','QuotaExceededError')}}")
        self.add()
        self.assertFalse(self.rows())
        self.assertIn('Memorija',self.dialogs[-1])

    def test_preferences(self):
        q = self.page()
        self.p.evaluate("$('theme').onclick()")
        q.evaluate("$('saveFund').onclick()")
        self.assertIn('Druga kartica',self.dialogs[-1])
        self.assertEqual(self.export('backup')['settings']['theme'],'dark')
        self.assertEqual(len(self.versions()),1)

    def test_cloud_simulated(self):
        p = self.p
        p.evaluate("""()=>{localStorage[sessionKey]=JSON.stringify({
          user:{id:'11111111-1111-1111-1111-111111111111'},access_token:'fake',
          refresh_token:'fake',expires_at:9999999999})}""")
        p.add_init_script("""window.fetch=async(url,opts)=>{
          if(opts.method==='GET')return new Response(JSON.stringify([window.row]));
          window.sent=JSON.parse(opts.body).data;
          return new Response('[]');
        }""")
        p.reload()
        p.evaluate("""()=>{let copy=v=>({format:'mojesmene-cloud-1',values:{[store]:JSON.stringify(v)}});
          rawStorage['ms-sync-base:'+scopeID]=JSON.stringify({revision:1,copy:JSON.stringify(copy({}))});
          rawStorage[scopePrefix+store]=JSON.stringify({'2026-03-01':{kind:'off',start:'07:00',end:'19:00'}});
          window.row={revision:2,data:copy({'2026-03-02':{kind:'day12',start:'07:00',end:'19:00'}})};
          $('cloudSync').click()}""")
        p.wait_for_function("!!window.sent")
        self.assertEqual(len(p.evaluate('JSON.parse(sent.values[store])')),2)
        self.assertIn('Drugi uređaj',p.locator('#cloudStatus').text_content())

    def test_new_roundtrip(self):
        self.add()
        self.p.evaluate("$('theme').onclick()")
        data = self.export('backupAll')
        self.add('2026-03-04')
        with self.p.expect_navigation():
            self.load(data)
        self.assertEqual(self.export('backupAll'),data)
        self.assertIn('uvoza',self.versions()[0])
        self.p.evaluate("""()=>{const v=$('versions').querySelector('details');
          v.open=true;v.querySelector('details').open=true}""")
        self.p.wait_for_function("$('versions').textContent.includes('04.03.2026')")
        with self.p.expect_navigation():
            self.p.evaluate("$('versions').querySelector('button').click()")
        self.assertEqual(len(self.rows()),2)

    def test_wrong_profile_and_secrets(self):
        self.add()
        data = self.export('backupAll')
        for bad in [{STORE+':p-ghost':'{}'},
                    {'mojesmene-profiles-v1':json.dumps([{'id':'main','name':'A'}]*2)},
                    {STORE:json.dumps({DATE:dict(SHIFT,password='private')})}]:
            self.p.evaluate("$('backupStatus').textContent=''")
            self.load(dict(data,values=bad))
            self.p.wait_for_function("$('backupStatus').textContent.includes('nije uspeo')")
            self.assertEqual(self.rows(),{DATE:SHIFT})
        self.assertFalse(self.dialogs)

    def test_calculation_unchanged(self):
        old = self.page('old.html')
        script = """()=>{entries={'2025-12-31':{kind:'night12',start:'19:00',end:'07:00'}};
          pick('2026-01-01');
          return [['total','night','holidayWorked','fund','holidayFund'].map(k=>$(k).textContent),
            payCalc(720,480,420,176,2,{...settings,rate:500})]}"""
        self.assertEqual(self.p.evaluate(script),old.evaluate(script))
