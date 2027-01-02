"""Pokrenuti samo u izolovanoj mreži probnih kontejnera. Bez stvarnih naloga."""
import concurrent.futures
import json
import secrets
import urllib.error
import urllib.request

AUTH = 'http://ms095auth:9999'
REST = 'http://ms095rest:3000/user_data'
http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(url, method='GET', body=None, session=None):
    headers = {'Content-Type': 'application/json', 'Prefer': 'return=representation'}
    if session:
        headers['Authorization'] = 'Bearer '+session['access_token']
    req = urllib.request.Request(url, method=method, headers=headers,
                                 data=None if body is None else json.dumps(body).encode())
    try:
        with http.open(req, timeout=10) as response:
            return response.status, json.loads(response.read() or b'null')
    except urllib.error.HTTPError as error:
        return error.code, None


def account():
    status, session = call(AUTH+'/signup','POST',dict(
        email=secrets.token_hex(8)+'@example.com',password=secrets.token_urlsafe(20)))
    assert status == 200 and session.get('access_token'), status
    return session


import time
for attempt in range(30):
    try:
        if call(AUTH+"/health")[0]==200 and call(REST)[0] in (401,403): break
    except urllib.error.URLError:
        pass
    time.sleep(1)
a, b = account(), account()
uid = a['user']['id']
own = REST+'?user_id=eq.'+uid
data = dict(format='mojesmene-cloud-1',values={'mojesmene-v1':'{}'})
record = dict(user_id=uid,data=data)
assert call(REST)[0] in (401,403)
assert call(REST,'POST',record,b)[0] in (401,403)
print('OK 1 — anoniman pristup i upis pod tuđim ID odbijeni')
status, rows = call(REST,'POST',record,a)
assert status == 201 and rows[0]['revision'] == 1, status
assert call(own,session=b) == (200,[])
assert call(own,'PATCH',dict(data=data),b) == (200,[])
assert call(own,'DELETE',session=b)[0] in (401,403)
print('OK 2 — nalog B ne vidi, ne menja i ne briše podatke naloga A')
assert call(own,'PATCH',dict(revision=12),a)[0] == 403
assert call(own,'PATCH',dict(user_id=b['user']['id']),a)[0] == 403
print('OK 3 — vlasnik i verzija zaštićeni')
def update(day):
    shift=dict(kind='day12',start='07:00',end='19:00')
    copy=dict(data,values={'mojesmene-v1':json.dumps({'2026-04-0'+day:shift})})
    return call(own+'&revision=eq.1','PATCH',dict(data=copy),a)


with concurrent.futures.ThreadPoolExecutor(2) as pool:
    outputs=list(pool.map(update,['1','2']))
assert all(status==200 for status,_ in outputs)
assert sorted(len(rows) for _,rows in outputs)==[0,1]
assert call(own,session=a)[1][0]['revision']==2
print('OK 4 — od dva istovremena upisa iste revizije prihvaćen jedan')
status, refreshed=call(AUTH+'/token?grant_type=refresh_token','POST',dict(refresh_token=a['refresh_token']))
assert status==200 and refreshed['user']['id']==uid
assert call(own,session=refreshed)[1][0]['revision']==2
print('OK 5 — obnovljena sesija ima pristup istom zapisu')
