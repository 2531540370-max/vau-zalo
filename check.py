import json
import os
from datetime import datetime
from urllib.request import urlopen

from bot import BASE, STATE, VN, parse, save
from health import channel, read_retry, send


def notice(path, event, closed=False):
    end = datetime.fromisoformat(event['end']).astimezone(VN).strftime('%d/%m/%Y %H:%M')
    soon = event.get('phase') == 'soon'
    status = '🔒 ĐÃ ĐÓNG ĐĂNG KÝ' if closed else '🟠 SẮP MỞ ĐĂNG KÝ' if soon else '🟢 ĐANG MỞ ĐĂNG KÝ'
    lines = ['VAU • ' + status, event['title'], '']
    registration = event.get('registration')
    lines.append('📝 Thời gian đăng ký\n' + (registration+' – '+end if registration else 'Đến '+end))
    if event.get('start'):
        lines.append('📅 Thời gian diễn ra\n' + ' – '.join(filter(None,[event['start'],event.get('finish')])))
    if not closed:
        lines.append(f"👥 Chỉ tiêu: {event['total']}" if soon else f"👥 Còn {event['left']} chỗ · Đã đăng ký {event['used']}/{event['total']}")
        lines.extend(['', 'Xem sự kiện' if soon else 'Đăng ký tại VAU', BASE+path])
    return '\n'.join(lines)


def update(events, state, now, send):
    for path, event in events.items():
        prev = state.get(path)
        phase = event.get('phase','open')
        old = prev.get('phase','open') if isinstance(prev,dict) else 'open' if prev is not None else None
        if phase=='open' and not event['left'] and old!='open':
            if old=='soon' and prev['end']!=event['end']:
                state[path]={**event,'phase':'soon'}
                save(STATE,state)
            continue
        if phase!=old:
            send(notice(path,event))
        fields=('phase','title','registration','end','start','finish')
        if not isinstance(prev,dict) or any(prev.get(k)!=event.get(k) for k in fields):
            state[path]=event
            save(STATE,state)

    # The listing may omit an event temporarily. Use its last known deadline.
    for path, prev in list(state.items()):
        if path in events or not isinstance(prev, dict):
            continue
        if now >= datetime.fromisoformat(prev['end']):
            send(notice(path, prev, closed=True))
            del state[path]
            save(STATE, state)


def run():
    token, chat = os.environ['ZALO_TOKEN'], os.environ['ZALO_CHAT']
    if not token or not chat:
        raise RuntimeError('Thiếu ZALO_TOKEN hoặc ZALO_CHAT')
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    channel('getMe')
    def fetch():
        with urlopen(BASE + '/events', timeout=20) as response:
            return response.read().decode()
    page = read_retry(fetch)
    now = datetime.now(VN)
    events = dict(parse(page, now, details=True))
    print('Số sự kiện đang hoặc sắp mở', len(events))

    update(events, state, now, send)
    today = now.date().isoformat()
    if now.hour >= 7 and state.get('_daily') != today:
        soon = sum(e['phase']=='soon' for e in events.values())
        available = sum(e['phase']=='open' and e['left']>0 for e in events.values())
        send(f'🟢 VAU • {now:%H:%M %d/%m}\nĐã kiểm tra trang rèn luyện.\nSắp mở: {soon} · Đang mở: {len(events)-soon} · Còn chỗ: {available}')
        state['_daily'] = today
        save(STATE, state)
    print('SCAN_OK VAU', now.isoformat())


if __name__ == '__main__':
    run()
