import json
import os
from datetime import datetime
from urllib.request import urlopen

from bot import BASE, STATE, VN, parse, reason, save, zalo


def notice(path, event, label):
    deadline = datetime.fromisoformat(event['end']).strftime('%H:%M • %d/%m/%Y')
    title = event['title']
    if label == 'closed':
        return f'🔒 VAU • ĐÃ ĐÓNG ĐĂNG KÝ\n{title}\n\nĐã hết hạn lúc {deadline} (giờ VN)'
    left = event['left']
    icon = '🔴' if not left else '🟠' if label == 'Sắp hết chỗ' else '🟢'
    seats = f'Còn {left} chỗ' if left else 'Hết chỗ'
    lines = [f'{icon} VAU • {seats}', title, '', label.upper(),
             f"👥 Đã đăng ký {event['used']}/{event['total']}",
             f'⏳ Hạn đăng ký  {deadline}']
    if event['start']:
        lines.append('📅 Bắt đầu  ' + event['start'])
    lines.extend(['', '👉 Đăng ký tại VAU' if left else 'Xem sự kiện', BASE + path])
    return '\n'.join(lines)


def update(events, state, now, send, manual=False):
    sent = 0
    for path, event in events.items():
        prev = state.get(path)
        if isinstance(prev, dict):
            label = reason(prev['left'], event['left'])
            if prev['end'] != event['end'] and not label:
                label = 'Thay đổi hạn đăng ký'
        else:
            # Upgrade the old integer record with a first formatted notice.
            label = reason(None, event['left'])
        if label or manual:
            send(notice(path, event, label or reason(None, event['left'])))
            sent += 1
        if prev != event:
            state[path] = event
            save(STATE, state)

    # A missing card alone does not prove closure. Wait for its saved deadline.
    for path, prev in list(state.items()):
        if path in events or not isinstance(prev, dict):
            continue
        if now >= datetime.fromisoformat(prev['end']):
            send(notice(path, prev, 'closed'))
            del state[path]
            save(STATE, state)
            sent += 1
    if manual and not sent:
        send('VAU • Chưa tìm thấy sự kiện đang mở đăng ký.\n' + BASE + '/events')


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

    update(events, state, now, send, os.getenv('FIRST') == 'true')


if __name__ == '__main__':
    run()
