"""Dva odvojena profila pregledača dele samo simuliranu bazu u memoriji."""
import copy
import datetime
import json
import subprocess
import time
import unittest

import test_protection as base
from test_upgrade import ID, PREFIX, NIGHT, STORE, copy_of

A = base.DATE
B = '2026-03-04'
C = '2026-03-05'
DAY = base.SHIFT
OFF = dict(kind='off',start='07:00',end='19:00')
SET = 'mojesmene-settings-v2'
PROFILES = 'mojesmene-profiles-v1'


class Sync(unittest.TestCase):
    setUpClass = classmethod(base.Protection.setUpClass.__func__)
    setUp = base.Protection.setUp
    tearDown = base.Protection.tearDown
    page = base.Protection.page
    add = base.Protection.add
    versions = base.Protection.versions
    export = base.Protection.export

    def init(self, initial=None):
        self.initial = initial or copy_of({A:DAY})
        self.row = dict(revision=1,user_id=ID,data=copy.deepcopy(self.initial))
        self.calls = []
        self.mode = ''

    def api(self,url,method,body):
        self.calls.append(method)
        if 'grant_type=refresh_token' in url:
            return [200,self.session(9999999999)]
        if self.mode=='error':
            return [503,{}]
        if method=='GET':
            return [200,[self.row]]
        if method=='PATCH':
            if self.mode=='disconnect':
                return [0,None]
            if not url.endswith('revision=eq.'+str(self.row['revision'])):
                return [200,[]]
            self.row=dict(self.row,revision=self.row['revision']+1,data=json.loads(body)['data'])
            if self.mode=='lost_ack':
                return [0,None]
            return [200,[self.row]]
        return [400,{}]

    def session(self, expiry):
        return dict(user={'id':ID},access_token='test',refresh_token='test',expires_at=expiry)

    def device(self,local=None,phone=False,expired=False):
        c=self.browser.new_context(ignore_https_errors=True,is_mobile=phone,has_touch=phone,
            viewport={'width':390 if phone else 1280,'height':844})
        self.addCleanup(c.close)
        c.set_default_timeout(7000)
        p=c.new_page()
        p.on('pageerror',lambda e:self.errors.append(str(e)))
        p.on('dialog',lambda d:(self.dialogs.append(d.message),d.accept() if self.accept else d.dismiss()))
        p.expose_function('testApi',self.api)
        p.add_init_script("""window.fetch=async(url,o)=>{
          if(!navigator.onLine)throw TypeError('offline');
          const [status,body]=await window.testApi(url,o.method,o.body||'');
          if(!status)throw TypeError('offline');
          return Response.json(body,{status});
        }""")
        p.goto(self.url)
        p.evaluate("""x=>{for(const [k,v] of Object.entries(x))localStorage[k]=v}""",{
            'ms-cloud-session-v1':json.dumps(self.session(1 if expired else 9999999999)),
            'ms-sync-base:'+ID:json.dumps(dict(revision=1,copy=json.dumps(self.initial))),
            **{PREFIX+k:v for k,v in (local or self.initial)['values'].items()}})
        p.reload()
        return p

    def wait(self,p,state='ok'):
        p.wait_for_function("state=>$('syncDot').dataset.state===state",arg=state)

    def choose(self,p,side):
        self.wait(p,'error')
        p.evaluate("""side=>{for(const s of $('syncChoices').querySelectorAll('select'))s.value=side;
           $('syncChoices').querySelector('button').click()}""",side)
        self.wait(p)

    def remote(self,rows):
        self.row.update(revision=2,data=copy_of(rows))

    def test_devices(self):
        self.init()
        phone=self.device(phone=True)
        pc=self.device()
        for p in [phone,pc]:
            self.wait(p)
            p.context.set_offline(True)
        self.add(B,phone,'night12')
        self.add(C,pc)
        for p in [phone,pc]:
            p.context.set_offline(False)
        # Tek posle drugog potvrđenog upisa prvi uređaj može preuzeti spojenu kopiju.
        deadline=time.monotonic()+15
        while self.row['revision']<3 and time.monotonic()<deadline:
            phone.wait_for_timeout(100)
        self.assertEqual(self.row['revision'],3)
        for p in [phone,pc]:
            self.wait(p)
            if p.evaluate('Object.keys(entries).length')==2:
                p.evaluate("$('syncNow').click()")
            p.wait_for_function("Object.keys(entries).length===3")
            self.assertEqual(p.evaluate('entries'),{A:DAY,B:NIGHT,C:DAY})

    def test_choose_date(self):
        self.init()
        self.remote({A:NIGHT,B:DAY})
        p=self.device(copy_of({A:OFF,C:DAY}))
        self.wait(p,'error')
        text=p.locator('#syncChoices').text_content()
        self.assertIn('Noćna',text)
        self.assertIn('Slobodno',text)
        self.choose(p,'remote')
        self.assertEqual(p.evaluate('entries'),{A:NIGHT,B:DAY,C:DAY})
        p.evaluate("$('historyOpen').onclick()")
        self.assertIn('rešavanja sukoba',p.locator('#versions').text_content())

    def test_delete_edit(self):
        self.init()
        self.remote({B:NIGHT})
        p=self.device(copy_of({A:OFF}))
        self.wait(p,'error')
        self.assertIn('Obrisano',p.locator('#syncChoices').text_content())
        self.choose(p,'local')
        self.assertEqual(p.evaluate('entries'),{A:OFF,B:NIGHT})

    def test_delete_only(self):
        self.init(copy_of({A:DAY,B:NIGHT}))
        self.remote({B:NIGHT})
        p=self.device()
        self.wait(p)
        self.assertEqual(p.evaluate('entries'),{B:NIGHT})

    def test_conflict_changed(self):
        self.init()
        self.remote({A:NIGHT})
        p=self.device(copy_of({A:OFF}))
        self.wait(p,'error')
        self.row.update(revision=3,data=copy_of({A:NIGHT,B:DAY}))
        p.evaluate("$('syncChoices').querySelector('select').value='local';$('syncChoices').querySelector('button').click()")
        p.wait_for_function("$('cloudStatus').textContent.includes('tokom izbora')")
        self.assertNotIn('PATCH',self.calls)

    def test_employers_and_settings(self):
        settings=self.p.evaluate('settings')
        def data(rate,name):
            d=copy_of({A:DAY})
            d['values'].update({SET:json.dumps(dict(settings,rate=rate)),
                PROFILES:json.dumps([dict(id='main',name=name),dict(id='p-b',name='Drugi')]),
                STORE+':p-b':json.dumps({B:NIGHT})})
            return d
        self.init(data(500,'Prvi'))
        self.row.update(revision=2,data=data(600,'Alfa'))
        p=self.device(data(700,'Beta'))
        self.wait(p,'error')
        self.assertEqual(p.locator('#syncChoices select').count(),2)
        self.choose(p,'remote')
        self.assertEqual(p.evaluate('settings.rate'),600)
        self.assertEqual(p.evaluate('profiles[0].name'),'Alfa')
        self.assertEqual(json.loads(self.row['data']['values'][STORE+':p-b']),{B:NIGHT})

    def test_offline_days(self):
        self.init()
        p=self.device()
        self.wait(p)
        p.clock.install(time=1767276000000)
        p.context.set_offline(True)
        for i,d in enumerate([B,C,'2026-03-06']):
            p.clock.set_fixed_time(1767276000000+i*86400000)
            self.add(d,p)
        self.wait(p,'offline')
        self.assertIn('izmene: 3',p.locator('#syncCount').text_content())
        p.context.set_offline(False)
        self.wait(p)
        self.assertEqual(len(json.loads(self.row['data']['values'][STORE])),4)

    def test_failed_send(self):
        for mode in ['disconnect','lost_ack']:
            with self.subTest(mode=mode):
                self.init()
                self.mode=mode
                p=self.device(copy_of({A:DAY,B:NIGHT}))
                self.wait(p,'error')
                self.assertEqual(p.evaluate('entries')[B],NIGHT)
                self.mode=''
                p.evaluate("$('syncNow').click()")
                self.wait(p)
                self.assertEqual(self.row['revision'],2)
                self.assertEqual(len(json.loads(self.row['data']['values'][STORE])),2)
                p.context.close()

    def test_refresh(self):
        self.init()
        p=self.device(expired=True)
        self.wait(p)
        self.assertEqual(self.calls,['POST','GET'])

    def test_switch_account(self):
        self.init()
        p=self.device()
        self.wait(p)
        self.add(B,p)
        other=p.context.new_page()
        other.goto(self.url)
        with p.expect_navigation():
            other.evaluate("""()=>{const s=readSession();s.user.id='22222222-2222-2222-2222-222222222222';
              rawStorage[sessionKey]=JSON.stringify(s)}""")
        self.assertEqual(p.evaluate('entries'),{})
        p.evaluate("$('historyOpen').onclick()")
        self.assertEqual(p.locator('#versions details').count(),0)

    def test_backoff(self):
        self.init()
        self.mode='error'
        p=self.device()
        self.wait(p,'error')
        self.assertIn('3 s',p.locator('#cloudStatus').text_content())
        p.wait_for_function("$('cloudStatus').textContent.includes('6 s')")
        self.assertEqual(self.calls,['GET','GET'])
        self.mode=''
        self.wait(p)

    def test_invalid_server(self):
        for kind in ['empty','broken','stale','foreign']:
            with self.subTest(kind=kind):
                self.init()
                self.row['revision']=2
                if kind=='empty':self.row['data']['values']={}
                if kind=='broken':self.row['data']['values'][STORE]='{'
                if kind=='stale':self.row['revision']=0
                if kind=='foreign':self.row['user_id']='22222222-2222-2222-2222-222222222222'
                p=self.device(copy_of({A:DAY,B:NIGHT}))
                self.wait(p,'error')
                self.assertEqual(p.evaluate('entries'),{A:DAY,B:NIGHT})
                self.assertNotIn('PATCH',self.calls)
                p.context.close()

    def test_large(self):
        start=datetime.date(2016,1,1)
        shifts={str(start+datetime.timedelta(days=i)):DAY for i in range(3500)}
        self.init(copy_of(shifts))
        self.remote({**shifts,B:NIGHT})
        p=self.device(copy_of({**shifts,C:OFF}))
        self.wait(p)
        self.assertEqual(p.evaluate('Object.keys(entries).length'),3502)

    def test_upgrade_094(self):
        (self.root/'094.html').write_bytes(subprocess.check_output(['git','show','520d3c4:index.html'],cwd=base.ROOT))
        p=self.page('094.html')
        self.add(A,p)
        self.add(B,p)
        before=self.export('backupAll',p)
        p.goto(self.url)
        self.assertEqual(self.export('backupAll',p),before)
        p.evaluate("$('historyOpen').onclick()")
        self.assertEqual(p.locator('#versions details > summary').first.text_content().split(' · ')[0],'Dnevna kopija')
