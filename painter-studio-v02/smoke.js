setTimeout(async()=>{
 const check=(name,ok)=>send('check',{name,ok:!!ok})
 try{
 check('loaded',items.length&&selected&&pic.naturalWidth&&!busy)
 $('theme').click();check('light',body.classList.contains('light'))
 $('theme').click();check('dark',!body.classList.contains('light'))
 $('nav').children[3].click();check('history',$('dialog').open);$('close').click()
 $('nav').children[0].click();check('layout',document.documentElement.scrollWidth<=innerWidth)
 $('engines').children[1].click();check('indrema',$('modes').children.length===4&&$('steps').value==='24')
 $('advanced').click();check('advanced',!$('neg').hidden)
 $('random').click();check('random',$('seed').value!=='42')
 $('advanced').click();check('simple',$('neg').hidden)
 $('engines').children[0].click();check('bonsai',$('modes').children.length===2&&mode==='original')
 $('go').click();check('prompt',$('state').textContent==='Enter a prompt')
 $('plus').click();check('zoom',!fitting)
 stage.dispatchEvent(new PointerEvent('pointerdown',{pointerId:1}))
 $('fit').click();check('fit',fitting)
 $('raw').click();await new Promise(r=>setTimeout(r,900));check('original',variant==='raw'&&!pic.hidden)
 $('final').click();await new Promise(r=>setTimeout(r,900));check('final',variant==='final'&&!pic.hidden)
 $('full').click();await new Promise(r=>setTimeout(r,600));check('fullscreen',body.classList.contains('full')&&innerWidth>=screen.width-2);$('full').click()
 $('modes').children[1].click();$('prompt').value='test'
 $('go').click();check('missing reference',!busy&&$('state').textContent.includes('reference'))
 const dt=new DataTransfer();dt.items.add(new File(['invalid'],'bad.png',{type:'image/png'}));$('file').files=dt.files
 $('go').click();await new Promise(r=>setTimeout(r,1500))
 check('error recovery',!busy&&!$('go').disabled&&$('state').textContent.includes('Failed'))
 }catch(e){check(String(e),false)}
},3000)
