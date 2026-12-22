import json, re, html, secrets, time, getpass, sys, os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

BASE='https://nrl.vau.edu.vn'
VN=timezone(timedelta(hours=7))
CONFIG=Path('zalo.json')
STATE=Path('events.json')
def save(file,data):
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(data),encoding='utf8')
    tmp.replace(file)

def parse(page,now,details=False):
    cards=re.findall(r'<a\b[^>]*href="(/events/[\w-]+)"[^>]*>(.*?)</a>',page,re.S)
    if not cards and ('Danh sách sự kiện' not in page or '/events/' in page):
        raise ValueError('Kiểm tra lại cấu trúc trang VAU')
    for path,card in cards:
        s=' '.join(html.unescape(re.sub('<[^>]+>',' ',card)).split())
        dates=re.findall(r'\d\d/\d\d/\d{4} \d\d:\d\d',s.partition('Thời gian đăng ký')[2])
        count=re.search(r'Đã đăng ký:\s*([\d.,]+)\s*/\s*([\d.,]+)',s)
        if len(dates)<2 or not count:
            print('Không đọc được dữ liệu',path)
            continue
        start,end=[datetime.strptime(d,'%d/%m/%Y %H:%M').replace(tzinfo=VN) for d in dates[:2]]
        upcoming = now < start and 'SẮP MỞ ĐĂNG KÝ' in s.upper()
        opened = start <= now < end and 'ĐANG MỞ ĐĂNG KÝ' in s.upper()
        if not (opened or (details and upcoming)): continue
        used,total=[int(re.sub(r'\D','',x)) for x in count.groups()]
        title=s.split('Học kỳ')[0].strip()[:220]
        left=max(0,total-used)
        if details:
            times = re.findall(r'\d\d/\d\d/\d{4} \d\d:\d\d', s.partition('Thời gian đăng ký')[0])
            yield path, dict(title=title, left=left, total=total, used=used,
                             end=end.isoformat(), start=times[-2] if len(times)>=2 else '',
                             finish=times[-1] if len(times)>=2 else '',
                             registration=dates[0], phase='soon' if upcoming else 'open')
            continue
        yield path,left,f'{title}\nCòn {left} chỗ • Đã đăng ký {used}/{total}\nHạn đăng ký {dates[1]} (giờ VN)\n{BASE}{path}'

def zalo(token,method,body):
    try:
        req=Request('https://bot-api.zaloplatforms.com/bot'+token+'/'+method,
                    json.dumps(body).encode(),{'Content-Type':'application/json'})
        with urlopen(req,timeout=40) as r: result=json.load(r)
        if result.get('ok'): return result.get('result')
    except Exception: pass
    raise RuntimeError('Zalo chưa phản hồi thành công. Kiểm tra mạng, token, hạn mức và webhook.')

def connect():
    if CONFIG.exists(): return json.loads(CONFIG.read_text())
    token=getpass.getpass('Dán token Zalo Bot rồi Enter (ẩn ký tự): ').strip()
    if not re.fullmatch(r'[\w:.-]+',token): raise ValueError('Token không hợp lệ')
    code='VAU'+secrets.token_hex(4)
    print('Trong 2 phút, nhắn riêng cho bot trên Zalo đúng mã',code)
    until=time.monotonic()+120
    while time.monotonic()<until:
        try: msg=(zalo(token,'getUpdates',{'timeout':15}) or {}).get('message',{})
        except RuntimeError:
            time.sleep(3)
            continue
        if msg.get('chat',{}).get('chat_type')=='PRIVATE' and msg.get('text','').strip()==code:
            chat=msg['chat']['id']
            zalo(token,'sendMessage',{'chat_id':chat,'text':'Đã kết nối bot VAU. Đã ghép thiết bị.'})
            save(CONFIG,[token,chat])
            return token,chat
    raise RuntimeError('Chưa ghép được Zalo. Kiểm tra token, dùng bot riêng không bật webhook rồi chạy lại.')

def reason(old,n):
    if old is None: return 'Đang mở đăng ký' if n else 'Đã đủ chỗ'
    if n==old: return ''
    if not old: return 'Có chỗ trở lại'
    if not n: return 'Đã đủ chỗ'
    if any(n<=k<old for k in (5,10,20,50)): return 'Sắp hết chỗ'
    return 'Cập nhật' if os.getenv('ALL_CHANGES')=='1' else ''

def main():
    preview='--preview' in sys.argv
    if not preview: token,chat=connect()
    state=json.loads(STATE.read_text()) if STATE.exists() else {}
    while True:
        try:
            with urlopen(BASE+'/events',timeout=25) as r: page=r.read().decode()
            now=datetime.now(VN)
            events=list(parse(page,now))
            print(now.strftime('%d/%m %H:%M'),len(events),'sự kiện trong hạn')
            for path,n,body in events:
                print(body)
                if preview: continue
                label=reason(state.get(path),n)
                if label:
                    zalo(token,'sendMessage',{'chat_id':chat,'text':f'VAU • {label}\n{body}'})
                if state.get(path)!=n:
                    state[path]=n
                    save(STATE,state)
        except Exception as e:
            print('Lỗi:',e)
            if preview: raise
        if preview: return
        time.sleep(120)
if __name__=='__main__': main()
