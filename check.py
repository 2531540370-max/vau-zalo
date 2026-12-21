from bot import *
def run():
    token,chat=os.environ['ZALO_TOKEN'],os.environ['ZALO_CHAT']
    state=json.loads(STATE.read_text()) if STATE.exists() else {}
    with urlopen(BASE+'/events',timeout=25) as r: page=r.read().decode()
    events=list(parse(page,datetime.now(VN)))
    print('Số sự kiện trong hạn',len(events))
    if os.getenv('FIRST')=='true':
        zalo(token,'sendMessage',{'chat_id':chat,'text':f'VAU • GitHub Actions đã đọc trang. Có {len(events)} sự kiện trong hạn.'})
    for path,n,body in events:
        label=reason(state.get(path),n)
        if label: zalo(token,'sendMessage',{'chat_id':chat,'text':f'VAU • {label}\n{body}'})
        if state.get(path)!=n:
            state[path]=n
            save(STATE,state)
if __name__=='__main__': run()
