import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def read_retry(action):
    for attempt in range(3):
        try:
            return action()
        except (URLError, TimeoutError, ConnectionError) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (429,500,502,503,504):
                raise
            if attempt==2:
                raise
            time.sleep(2**(attempt+1))


def channel(method, text=None):
    data={} if text is None else {'chat_id':os.environ['ZALO_CHAT'].strip(),'text':text}
    def post():
        req=Request('https://bot-api.zaloplatforms.com/bot'+os.environ['ZALO_TOKEN'].strip()+'/'+method,
                    json.dumps(data).encode(),{'Content-Type':'application/json'})
        with urlopen(req,timeout=15) as res:
            return json.load(res)
    for attempt in range(3):
        try:
            result=post()
            if result.get('ok') is True:
                print('ZALO_OK',method,flush=True)
                return
            status=str(result.get('error_code',''))
            if status not in ('429','500','502','503','504','401','403','400'):
                status='rejected'
        except HTTPError as exc:
            status=str(exc.code)
        except Exception:
            status='network'
        print('ZALO_FAIL',method,status,flush=True)
        # Retry rejected sends only on explicit rate limiting.
        if attempt==2 or not (status=='429' or (method=='getMe' and status in ('500','502','503','504','network'))):
            break
        time.sleep(3*(attempt+1))
    raise RuntimeError('Zalo '+method+' failed: '+status)


def send(text):
    channel('sendMessage',text)
