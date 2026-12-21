import json
import os
from datetime import datetime
from urllib.request import urlopen

from bot import BASE, STATE, VN, parse, save, zalo


def notice(path, event, closed=False):
    deadline = datetime.fromisoformat(event['end']).astimezone(VN).strftime('%H:%M • %d/%m/%Y')
    title = event['title']
    if closed:
        return f'🔒 VAU • ĐÃ ĐÓNG ĐĂNG KÝ\n{title}\n\nHết hạn lúc {deadline} (giờ VN)'
    lines = ['🟢 VAU • ĐANG MỞ ĐĂNG KÝ', title, '',
             f"👥 Còn {event['left']} chỗ · Đã đăng ký {event['used']}/{event['total']}",
             f'⏳ Hạn đăng ký  {deadline}']
    if event.get('start'):
        lines.append('📅 Bắt đầu  ' + event['start'])
    lines.extend(['', '👉 Đăng ký tại VAU', BASE + path])
    return '\n'.join(lines)


def update(events, state, now, send):
    for path, event in events.items():
        prev = state.get(path)
        # A full event is not a closed registration. Only announce it if
        # it becomes available and has never been announced before.
        if prev is None and not event['left']:
            continue
        if prev is None:
            send(notice(path, event))
        if not isinstance(prev, dict) or prev['end'] != event['end'] or prev['title'] != event['title']:
            state[path] = event
            save(STATE, state)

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
    with urlopen(BASE + '/events', timeout=25) as response:
        page = response.read().decode()
    now = datetime.now(VN)
    events = dict(parse(page, now, details=True))
    print('Số sự kiện trong hạn', len(events))

    def send(text):
        zalo(token, 'sendMessage', {'chat_id': chat, 'text': text})

    update(events, state, now, send)


if __name__ == '__main__':
    run()
