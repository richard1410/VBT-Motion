"""Filma pelo navegador passando pela internet de verdade."""
import sys,time,subprocess,tempfile,traceback
from pathlib import Path
sys.path.insert(0,'app')
import celular,rede
pasta=Path(tempfile.mkdtemp())
celular.Tunel=lambda p:rede.Tunel(p,pasta)
c=celular.Celular(None,lambda x:None,pasta=pasta); print(c.aviso,rede.redes(),flush=True)
c.camera=(1920,1080,60)
for volta in range(2):
    t=time.time(); c.internet(); ult=''
    while not c.url_internet():
        e=c.tunel.estado()
        if e!=ult: print(f'{time.time()-t:.1f}s',e,flush=True); ult=e
        time.sleep(.1)
        assert time.time()-t<120
    print(f'endereço em {time.time()-t:.1f}s',flush=True)
    Path('nav.js').write_text('''const {chromium}=require('playwright');(async()=>{
const b=await chromium.launch({args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
const p=await(await b.newContext({locale:'pt-BR',permissions:['camera'],viewport:{width:393,height:800}})).newPage();p.on('pageerror',e=>console.log('ERRO',e.message));
await p.goto(process.argv[2],{timeout:20000});await p.click('#b_camera');await p.waitForTimeout(12000);
console.log(await p.evaluate(()=>JSON.stringify([filme.cfg&&filme.cfg.codec,filme.taxa,filme.longe,$('f_titulo').textContent,$('f_texto').textContent])));
await b.close()})()''')
    p=subprocess.Popen(['node','nav.js',c.url_internet()]); ini=None
    while p.poll() is None:
        for x in c.cameras():
            if not ini: ini=time.time(),x.n
            fim=time.time(),x.n,x.ping,x.longe,(x.quadro.width,x.quadro.height)
        time.sleep(.05)
    print('fps %.1f'%((fim[1]-ini[1])/(fim[0]-ini[0])),'ida e volta',fim[2],'ms','pela internet',fim[3],fim[4],flush=True)
    assert fim[3] and fim[4]==(1280,720) and p.returncode==0
    time.sleep(1); pr=c.tunel.proc; c.internet(False); time.sleep(3); assert pr.poll() is not None and not c.tunel; print('fechou',flush=True)
c.fecha()
