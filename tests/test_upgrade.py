"""Regresije nadogradnje i povratka na mrežu. Isključivo lokalni HTTPS i probni nalog."""
import datetime
import json
import shutil
import subprocess
import unittest
import test_protection as base

STORE = base.STORE
ID = '11111111-1111-1111-1111-111111111111'
PREFIX = 'ms-account:' + ID + ':'
NIGHT = dict(kind='night12', start='19:00', end='07:00')


def copy_of(rows):
    return dict(format='mojesmene-cloud-1', values={STORE: json.dumps(rows)})


class Upgrade(unittest.TestCase):
    setUpClass = classmethod(base.Protection.setUpClass.__func__)
    setUp = base.Protection.setUp
    tearDown = base.Protection.tearDown
    page = base.Protection.page
    add = base.Protection.add
    versions = base.Protection.versions
    export = base.Protection.export
    load = base.Protection.load
    rows = base.Protection.rows

    def test_upgrade_and_wages(self):
        old = self.page('old.html')
        start = datetime.date(2021, 1, 1)
        data = {str(start+datetime.timedelta(days=i)): [base.SHIFT, NIGHT][i%2]
                for i in range((datetime.date(2026, 1, 1)-start).days)}
        old.evaluate("""data=>{
          const jobs=[{id:'main',name:'Alfa'},{id:'p-b',name:'Beta'},{id:'p-c',name:'Gama'}];
          localStorage[profileKey]=JSON.stringify(jobs);
          localStorage[activeKey]='p-b';
          jobs.forEach(({id},i)=>{
            const suffix=i?':'+id:'';
            localStorage[store+suffix]=JSON.stringify(data);
            localStorage[extraStore+suffix]=JSON.stringify({...settings,rate:500+i,
              actualPay:{'2023-01':{amount:80000,basis:'bruto'}},leaveAllowance:{2024:24},
              funds:{'2022-04':{daily:8,manual:168}},overtime:{'2024-01':4}});
          });
        }""",data)
        old.reload()
        expected = self.export('cloudBackup',old)
        self.p.reload()
        self.assertEqual(self.p.evaluate('activeProfile'),'p-b')
        self.assertEqual(self.export('backupAll'),expected)
        calc = """()=>{
          const results=[];
          for(year=2021;year<=2025;year++) for(month=0;month<12;month++){
            const rows=monthRows(),sum=f=>rows.reduce((a,r)=>a+f(r),0);
            const fund=fullFund(year,month,settings.funds[monthKey()]||{daily:8});
            for(const payMode of ['hour','month']){
              const s={...settings,payMode,rate:payMode==='hour'?501:90000,
                sickMode:'average',sickBase:520,vacMode:'average',vacBase:510};
              const abs=[...rows,{e:{kind:'sick',sickHours:8,sickPercent:65}},
                {e:{kind:'vacation',vacationHours:8}}];
              results.push([fund,payCalc(sum(r=>r.p[0]),sum(r=>r.p[1]),
                sum(r=>holidayMinutes(r,year,month)),fund,settings.overtime[monthKey()]||0,s,abs)]);
            }
          }
          return results
        }"""
        self.assertEqual(old.evaluate(calc),self.p.evaluate(calc))
        self.add()
        self.assertEqual(len(json.loads(self.export('backupAll')['values'][STORE+':p-b'])),1827)
        with self.p.expect_navigation():
            self.load(expected)
        self.assertEqual(self.export('backupAll'),expected)

    def test_three_tabs(self):
        pages = [self.p,self.page(),self.page()]
        for i in range(4):
            for j,p in enumerate(pages):
                p.evaluate("""day=>{entries['2026-04-'+String(day).padStart(2,'0')]=
                  {kind:'day12',start:'07:00',end:'19:00'};window.saved=persist()}""",3*i+j+1)
            for p in pages:
                self.assertTrue(p.evaluate('window.saved'),self.dialogs)
            self.assertEqual(len(self.rows()),(i+1)*3)
        self.accept=False
        for p in pages:
            p.reload()
        for p,k in zip(pages,['day8','night8','off']):
            self.add('2026-04-01',p,k)
        self.assertEqual(self.rows()['2026-04-01']['kind'],'day8')
        self.assertEqual(sum('Sukob' in m for m in self.dialogs),2)

    def test_mobile(self):
        for width,height in [(320,640),(390,844),(412,915)]:
            with self.browser.new_context(viewport=dict(width=width,height=height),
                    is_mobile=True,has_touch=True,ignore_https_errors=True) as c:
                p=c.new_page()
                p.set_default_timeout(3000)
                p.goto(self.url)
                p.evaluate("pick('2026-03-03')")
                p.locator('[data-date="2026-03-03"]').tap()
                p.locator('#quickChoices [data-kind=day12]').tap()
                p.wait_for_function("localStorage[store]!==undefined")
                for tab in ['calendar','settings']:
                    p.evaluate('tab=>goTab(tab)',tab)
                    self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth'),width,(width,tab))

    def test_pwa(self):
        p=self.p
        p.wait_for_function('!!navigator.serviceWorker.controller')
        for f in ('index.html','sw.js'):
            self.addCleanup(shutil.copy, base.ROOT/f,self.root/f)
            (self.root/f).write_bytes(subprocess.check_output(['git','show','504ad7c:'+f],cwd=base.ROOT))
        def update(version):
            p.evaluate('async()=>{await (await navigator.serviceWorker.ready).update()}')
            p.wait_for_function('async name=>(await caches.keys()).includes(name) && (await caches.keys()).length===1',
                                arg='mojesmene-v'+version,timeout=12000)
        update('093')
        p.reload()
        self.assertIn('0.9.3',p.content())
        self.add()
        for f in ('index.html','sw.js'):
            shutil.copy(base.ROOT/f,self.root/f)
        update('095')
        self.c.set_offline(True)
        p.reload()
        self.assertIn('0.9.5 Beta',p.content())
        self.assertEqual(p.evaluate('entries'),{base.DATE:base.SHIFT})

    def test_history_all(self):
        p=self.p
        p.clock.install(time=1767276000000)
        for i in range(10):
            p.clock.set_fixed_time(1767276000000+86400000*i)
            self.add(f'2026-03-{i+1:02}')
            p.evaluate('clearMonth()')
        self.assertEqual(len(self.versions()),20)
        # Svaku od 20 verzija vrati iz zasebnog početnog stanja.
        access="""async list=>{
          const db=await new Promise(r=>{let q=indexedDB.open('mojesmene-history');q.onsuccess=()=>r(q.result)});
          const tx=db.transaction('versions','readwrite'),store=tx.objectStore('versions');
          if(list)store.put(list,'guest');
          const get=store.get('guest');
          await new Promise(r=>tx.oncomplete=r);db.close();return get.result;
        }"""
        history=p.evaluate(access,None)
        for i,v in enumerate(history):
            p.evaluate(access,history)
            self.versions()
            with p.expect_navigation():
                p.evaluate("i=>$('versions').querySelectorAll('button')[i].click()",i)
            self.assertEqual(self.rows(),json.loads(v['copy']['values'].get(STORE,'{}')))

    def offline(self,local,remote,revision=2):
        p=self.p
        session=dict(user={'id':ID},access_token='fake',refresh_token='fake',expires_at=9999999999)
        previous=copy_of({base.DATE:base.SHIFT})
        p.evaluate("""x=>{for(let [k,v] of Object.entries(x))localStorage[k]=JSON.stringify(v)}""",
            {'ms-cloud-session-v1':session,'ms-sync-base:'+ID:dict(revision=1,copy=json.dumps(previous)),
             PREFIX+STORE:local})
        p.add_init_script("""window.writes=[];window.fetch=async(url,o)=>{
            if(o.method==='GET') return Response.json([window.mock]);
            writes.push(JSON.parse(o.body).data);return Response.json([]);
        };window.mock="""+json.dumps(dict(revision=revision,data=copy_of(remote)))+';')
        p.reload()
        self.c.set_offline(True)
        p.evaluate("$('cloudSync').click()")
        self.assertIn('Bez interneta',p.locator('#cloudStatus').text_content())
        self.c.set_offline(False)
        p.wait_for_function("!$('cloudStatus').textContent.includes('Bez interneta')")
        return p

    def test_offline_conflict(self):
        p=self.offline({base.DATE:NIGHT},{})
        self.assertIn('Sukob',p.locator('#cloudStatus').text_content())
        self.assertEqual(p.evaluate('writes'),[])

    def test_stale_server(self):
        p=self.offline({base.DATE:base.SHIFT},{},0)
        self.assertIn('starij',p.locator('#cloudStatus').text_content())
        self.assertEqual(p.evaluate('entries'),{base.DATE:base.SHIFT})

    def test_interrupted_restore(self):
        p=self.p
        self.add()
        one=self.export('backup')
        one['entries']={}
        one['settings']['rate']=700
        # Simulacija prekida i neuspešnog vraćanja prvog ključa u istoj kartici.
        p.evaluate("""()=>{
          const original=Storage.prototype.setItem;
          let interrupted=false;
          Storage.prototype.setItem=function(k,v){
            if(k===extraStore)interrupted=true;
            if(interrupted)throw Error('prekid');
            original.call(this,k,v);
          }
        }""")
        self.load(one)
        p.wait_for_function("$('backupStatus').textContent.includes('prekid')")
        self.assertFalse(self.rows())
        self.assertTrue(p.evaluate("localStorage['ms-pending-094']"))
        p.reload()
        p.wait_for_function("!localStorage['ms-pending-094'] && !!entries['2026-03-03']")
        self.assertEqual(self.rows(),{base.DATE:base.SHIFT})

    def test_offline_revision_unchanged(self):
        p=self.offline({base.DATE:base.SHIFT},{},1)
        self.assertIn('bez promene verzije',p.locator('#cloudStatus').text_content())
        self.assertFalse(p.evaluate('writes'))

    def test_offline_missing_key(self):
        p=self.p
        previous=copy_of({base.DATE:base.SHIFT})
        p.evaluate("""([id,copy])=>{
          localStorage[sessionKey]=JSON.stringify({user:{id},access_token:'fake',
            refresh_token:'fake',expires_at:9999999999});
          localStorage['ms-sync-base:'+id]=JSON.stringify({revision:1,copy:JSON.stringify(copy)});
        }""",[ID,previous])
        p.add_init_script("""window.writes=[];window.fetch=async(url,o)=>{
          if(o.method!=='GET')writes.push(o.body);
          return Response.json([{revision:1,data:"""+json.dumps(previous)+"""}])}""")
        p.reload()
        p.evaluate("$('cloudSync').click()")
        p.wait_for_function("$('cloudStatus').textContent.includes('Nedostaje deo')")
        self.assertFalse(p.evaluate('writes'))

    def test_real_offline_edit_and_merge(self):
        p=self.p
        p.wait_for_function('!!navigator.serviceWorker.controller')
        p.evaluate("""([id,copy])=>{
          localStorage[sessionKey]=JSON.stringify({user:{id},access_token:'fake',
            refresh_token:'fake',expires_at:9999999999});
          localStorage['ms-sync-base:'+id]=JSON.stringify({revision:1,copy:JSON.stringify(copy)});
          localStorage['ms-account:'+id+':'+store]=copy.values[store];
        }""",[ID,copy_of({base.DATE:base.SHIFT})])
        p.add_init_script("""window.fetch=async(url,o)=>{
          if(!navigator.onLine)throw Error('offline');
          let row=JSON.parse(localStorage.mockRow||'null');
          if(o.method==='PATCH'){
            if(!url.includes('revision=eq.2'))throw Error('pogrešna verzija');
            row={revision:3,data:JSON.parse(o.body).data};
            localStorage.mockRow=JSON.stringify(row);
          }
          return Response.json([row])
        }""")
        self.c.set_offline(True)
        p.reload()
        self.add('2026-03-04',p,'night12')
        p.reload()
        self.assertEqual(len(p.evaluate('entries')),2)
        p.evaluate("x=>localStorage.mockRow=JSON.stringify(x)",
                   dict(revision=2,data=copy_of({base.DATE:base.SHIFT,'2026-03-05':NIGHT})))
        self.c.set_offline(False)
        p.wait_for_function("Object.keys(entries).length===3")
        self.assertEqual(p.evaluate('entries'),json.loads(p.evaluate('JSON.parse(localStorage.mockRow).data.values[store]')))

    def test_installed_pwa(self):
        import tempfile
        for f in ('index.html','sw.js'):
            self.addCleanup(shutil.copy, base.ROOT/f,self.root/f)
            (self.root/f).write_bytes(subprocess.check_output(['git','show','504ad7c:'+f],cwd=base.ROOT))
        with tempfile.TemporaryDirectory() as profile:
            with self.browser.browser_type.launch_persistent_context(
                    profile,executable_path=shutil.which('chromium'),
                    args=['--ignore-certificate-errors','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']) as c:
                c.set_default_timeout(10000)
                p=c.pages[0]
                p.goto(self.url)
                p.wait_for_function('!!navigator.serviceWorker.controller')
                session=c.new_cdp_session(p)
                self.assertFalse(session.send('Page.getInstallabilityErrors')['installabilityErrors'])
                session.send('PWA.install',dict(manifestId=self.url,installUrlOrBundleUrl=self.url))
                try:
                    with c.expect_page() as opened:
                        session.send('PWA.launch',dict(manifestId=self.url))
                    app=opened.value
                    app.wait_for_load_state()
                    self.assertIn('0.9.3',app.content())
                    self.add(p=app)
                    for f in ('index.html','sw.js'):
                        shutil.copy(base.ROOT/f,self.root/f)
                    app.evaluate('async()=>{await (await navigator.serviceWorker.ready).update()}')
                    app.wait_for_function("async()=>(await caches.keys()).includes('mojesmene-v095')")
                    c.set_offline(True)
                    app.reload()
                    self.assertIn('0.9.5 Beta',app.content())
                    self.assertEqual(app.evaluate('entries'),{base.DATE:base.SHIFT})
                finally:
                    session.send('PWA.uninstall',dict(manifestId=self.url))
