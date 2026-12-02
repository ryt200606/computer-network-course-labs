/** Short real-browser check. Requires frontend npm dependencies, Streamlit and a Chromium browser. */
import { strict as assert } from 'node:assert';
import { spawn, spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { createServer } from 'node:net';
import { once } from 'node:events';
import { createWriteStream, existsSync } from 'node:fs';
import { writeFile, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(here,'../frontend/package.json'));
const { chromium } = require('playwright');
const out = path.resolve(process.argv[2] || path.join(here,'evidence/iris/browser'));
await mkdir(out,{recursive:true});
const cachedPython = path.join(process.env.LOCALAPPDATA || '', 'NetLabCourse/iris-venv/Scripts/python.exe');
const python = process.env.NETLAB_IRIS_PYTHON || (existsSync(cachedPython) ? cachedPython : 'python');
const endpoint = createServer();
endpoint.listen(0,'127.0.0.1');
await once(endpoint,'listening');
const { port }=endpoint.address();
await new Promise(resolve => endpoint.close(resolve));
const origin='http://127.0.0.1:'+port;
const service=spawn(python,['-m','streamlit','run',path.join(here,'iris_course.py'),
    '--server.address=127.0.0.1','--server.port='+port,'--server.headless=true',
    '--browser.gatherUsageStats=false'],{windowsHide:true,stdio:['ignore','pipe','pipe']});
const log=createWriteStream(path.join(out,'streamlit-server.log'));
service.stdout.pipe(log,{end:false});
service.stderr.pipe(log,{end:false});
const browsers=[], captured=[], errors=[];
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function state(page){
    return page.getByRole('slider').evaluateAll(nodes=>nodes.map(node=>({
        name:node.getAttribute('aria-label') || node.getAttribute('aria-labelledby'),
        value:Number(node.value ?? node.getAttribute('aria-valuenow') ?? node.getAttribute('aria-valuetext'))
    })));
}
async function predict(page,expected){
    await page.getByRole('button',{name:'预测品种'}).click();
    await page.locator('[data-testid="stAlert"]').getByText(expected,{exact:true}).waitFor({timeout:20000});
}
async function record(session,page,expected,filename){
    const sliders=await state(page);
    captured.push({session,sliders,prediction:expected,screen:filename});
    await page.screenshot({path:path.join(out,filename),fullPage:true});
}
try{
    let ready=false;
    for(let i=0;i<200;i++){
        if(service.exitCode!==null)throw new Error('Streamlit exited '+service.exitCode);
        try{ready=(await fetch(origin+'/_stcore/health',{signal:AbortSignal.timeout(750)})).ok;}catch{}
        if(ready)break;
        await delay(100);
    }
    assert.ok(ready,'Streamlit health check');
    for(let i=0;i<2;i++){
        const browser=await chromium.launch({...process.env.NETLAB_CHROME
            ?{executablePath:process.env.NETLAB_CHROME}
            :(process.platform==='win32'?{channel:'msedge'}:{}),headless:true});
        browsers.push(browser);
    }
    const sessions=await Promise.all(browsers.map(async browser=>{
        const context=await browser.newContext({locale:'zh-CN',viewport:{width:1360,height:900}});
        const page=await context.newPage();
        page.on('pageerror',error=>errors.push(error.message));
        await page.goto(origin,{timeout:30000});
        await page.getByRole('button',{name:'预测品种'}).waitFor({timeout:30000});
        assert.equal(await page.getByRole('slider').count(),5);
        return page;
    }));
    const [a,b]=sessions;
    const defaults=await state(a);
    assert.deepEqual(defaults.map(s=>s.value),[3,5,3,1.5,.2]);
    await predict(a,'setosa');
    const slides=b.getByRole('slider');
    await slides.nth(0).press('ArrowRight');
    await slides.nth(0).press('ArrowRight');
    await slides.nth(3).press('End');
    await slides.nth(4).press('End');
    await predict(b,'virginica');
    const changed=await state(b);
    assert.equal(changed[0].value,5);
    assert.ok(changed[3].value>6 && changed[4].value>2);
    assert.deepEqual(await state(a),defaults);
    await a.locator('[data-testid="stAlert"]').getByText('setosa',{exact:true}).waitFor();
    await record('A',a,'setosa','A-default.png');
    await record('B',b,'virginica','B-edited.png');
    await a.getByRole('slider').nth(0).press('Home');
    await predict(a,'setosa');
    assert.equal((await state(a))[0].value,1);
    assert.deepEqual(await state(b),changed);
    await b.locator('[data-testid="stAlert"]').getByText('virginica',{exact:true}).waitFor();
    await record('A after B',a,'setosa','A-edited.png');
    await b.screenshot({path:path.join(out,'B-preserved.png'),fullPage:true});
    assert.deepEqual(errors,[]);
    const result={source:'真实浏览器实测 · 两个独立 Chromium 浏览器进程及 Streamlit WebSocket 会话',
        status:'passed',browser:browsers[0].version(),timestamp:new Date().toISOString(),
        assertions:[{label:'A 保留默认输入与 setosa',passed:true,detail:'A-default.png'},
                    {label:'B 的 K=5 且花瓣输入变化、预测 virginica',passed:true,detail:'B-edited.png'},
                    {label:'A 独立改 K=1 后 B 的全部控件及预测保持',passed:true,detail:'A-edited.png 与 B-preserved.png'}],
        metrics:[{label:'实际浏览器进程',value:2,unit:'个'}],captured,errors};
    await writeFile(path.join(out,'result.json'),JSON.stringify(result,null,2)+'\n','utf8');
    console.log('PASS: two independent browser sessions, bidirectional state isolation');
}finally{
    await Promise.all(browsers.map(b=>b.close()));
    if(service.pid && service.exitCode===null){
        if(process.platform==='win32')spawnSync('taskkill',['/PID',String(service.pid),'/T','/F'],{windowsHide:true});
        else service.kill('SIGTERM');
    }
    log.end();
}
