/* Real-browser checks against synthetic data; outside network calls are blocked. */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const BASE = process.env.UI_BASE || 'http://127.0.0.1:5095';
const out = process.env.UI_OUTPUT || '/tmp/intuitive-ui-results';
fs.mkdirSync(out, {recursive:true});
(async () => {
  const browser = await chromium.launch({headless:true});
  const results = [];
  try {
    for (const width of [360,768,1280]) {
      const context = await browser.newContext({viewport:{width,height:900}});
      await context.route('**/*', route => {
        const url = route.request().url();
        return url.startsWith(BASE) || url.startsWith('data:') ? route.continue() : route.abort();
      });
      const page = await context.newPage(), errors = [];
      page.on('pageerror', error => errors.push(String(error)));
      async function visit(path, name) {
        const response = await page.goto(BASE+path);
        assert.equal(response.status(),200,path);
        assert.equal(await page.locator('.page-context, [data-page-current]').count(),0,'navigation trail remains');
        await page.waitForLoadState('networkidle');
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),'horizontal overflow: '+path);
        for (const link of await page.locator('main a.button').all()) {
          if (/^voltar/i.test(await link.textContent())) assert.ok(await link.locator(':scope > svg').count()<=1);
        }
        if (name) await page.screenshot({path:`${out}/${name}-${width}.png`,fullPage:true});
      }
      await visit('/__visual__/public','home');
      const simulator=page.locator('[data-package-simulator]');
      for(const [name,value] of Object.entries({length:'30',width:'30',height:'20',weight:'10'}))await simulator.locator('[name='+name+']').fill(value);
      await simulator.locator('[type=submit]').click();
      await page.waitForFunction(()=>document.querySelector('[data-simulator-result]').textContent.includes('Pacote Pequeno'));
      assert.ok((await simulator.locator('[data-simulator-result]').textContent()).includes('R$ 4,90'));
      await simulator.locator('[name=weight]').fill('10,01');
      assert.equal(await simulator.locator('[data-simulator-result]').isVisible(),false);
      await simulator.locator('[type=submit]').click();
      await page.waitForFunction(()=>document.querySelector('[data-simulator-result]').textContent.includes('Pacote Grande'));
      await simulator.locator('[name=weight]').fill('20,01');await simulator.locator('[type=submit]').click();
      await page.waitForFunction(()=>document.querySelector('[data-simulator-result]').textContent.includes('não pode ser recebido'));
      await simulator.locator('[type=reset]').click();
      assert.equal(await simulator.locator('[name=length]').inputValue(),'');
      assert.equal(await simulator.locator('[data-simulator-result]').isVisible(),false);

      assert.equal(await page.locator('.login-mobile').textContent().then(t=>t.trim()),'Login');
      const sizes = await page.locator('.single-package-prices article > svg').evaluateAll(els=>els.map(e=>e.getBoundingClientRect().width));
      assert.ok(sizes[1]>sizes[0]);
      for (const path of ['/duvidas-frequentes','/cadastro','/condicoes']) await visit(path);
      await visit('/cliente/login','login');
      assert.equal(await page.getByRole('button',{name:'Entrar',exact:true}).locator('svg[data-icon="login"]').count(),1);
      for (const tab of ['visao-geral','pacotes','plano','historico','dados','contratos']) {
        await visit('/__visual__/customer/'+tab);
        const edges=await page.locator('.customer-area > .panel-head, .customer-area > .customer-tabs, .customer-tab > .panel-card').evaluateAll(els=>els.map(e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right};}));
        assert.ok(edges.length>=3,tab);
        const rows=await page.locator('.customer-tabs').evaluate(nav=>{
          const n=nav.getBoundingClientRect(), rows=new Map();
          for(const button of nav.children){const r=button.getBoundingClientRect(),y=Math.round(r.top);const row=rows.get(y)||{left:r.left,right:r.right};row.left=Math.min(row.left,r.left);row.right=Math.max(row.right,r.right);rows.set(y,row);}
          return [...rows.values()].map(row=>Math.abs((row.left+row.right)/2-(n.left+n.right)/2));
        });
        assert.ok(rows.every(offset=>offset<2),'customer tabs not centered: '+tab);

        assert.ok(edges.every(e=>Math.abs(e.left-edges[0].left)<2&&Math.abs(e.right-edges[0].right)<2),'customer alignment: '+tab+' '+JSON.stringify(edges));
      }
      await visit('/__visual__/customer/visao-geral','customer-overview');
      assert.equal(await page.getByRole('heading',{name:'Avisos de retirada'}).locator('svg[data-icon="parcel-notice"]').count(),1);
      await visit('/__visual__/customer/pacotes','customer-packages');
      assert.equal(await page.getByRole('button',{name:'Pagar antes da retirada',exact:true}).locator('svg[data-icon="wallet-clock"]').count(),1);
      await visit('/__visual__/customer/dados','customer-data');
      assert.equal(await page.getByRole('button',{name:'Alterar senha',exact:true}).locator('svg[data-icon="password-change"]').count(),1);
      assert.equal(await page.getByRole('link',{name:'Desvincular conta Google',exact:true}).locator('svg[data-icon="google-unlink"]').count(),1);
      assert.equal(await page.getByRole('heading',{name:'Dados para entrega',exact:true}).locator('svg[data-icon="address-card"]').count(),1);
      await visit('/__visual__/customer/contratos','contracts');
      const contractButtons=page.locator('.contract-actions > a');
      assert.equal(await contractButtons.first().locator('svg[data-icon="contract"]').count(),1);
      if(width>600){const a=await contractButtons.nth(0).boundingBox(),b=await contractButtons.nth(1).boundingBox();assert.ok(Math.abs(a.y-b.y)<2);assert.ok(Math.abs(a.height-b.height)<2);}
      await visit('/cliente/plano','customer-plan');
      assert.equal(await page.locator('.plan-payment-label svg[data-icon="pix"]').count(),1);
      await visit('/__visual__/staff','staff-home');
      const shortcuts=await page.locator('.dashboard-shortcuts').boundingBox();
      assert.ok(Math.abs(shortcuts.x+shortcuts.width/2-width/2)<2);
      assert.match(await page.locator('main').textContent(),/Pequeno — [0-9,]+ \+ [0-9,]+ \+ [0-9,]+ = [0-9,]+ cm — [0-9,]+ kg/);
      await page.getByRole('link',{name:'Todos os pacotes',exact:true}).click();
      await page.getByRole('searchbox',{name:'Buscar pacotes'}).waitFor();
      await page.waitForLoadState('networkidle');
      assert.equal(new URL(page.url()).pathname,'/painel/pacotes');
      assert.ok(await page.locator('.catalog-list article.package').count()>0);
      await page.getByRole('link',{name:/^Retirados \(/}).click();
      await page.getByRole('searchbox',{name:'Buscar pacotes'}).waitFor();
      assert.equal(new URL(page.url()).searchParams.get('status'),'picked');
      await page.getByRole('link',{name:'Visão geral',exact:true}).click();
      await page.locator('#pickup-form').waitFor();
      await page.waitForLoadState('networkidle');
      for(const [kind,title] of [['today','Vencem hoje'],['late','Atrasados'],['expired','Prazo de 10 dias encerrado']]){
        await page.locator('.alert-card[href$="/'+kind+'"]').click();
        await page.getByRole('heading',{name:title,exact:true}).waitFor();
        assert.equal(new URL(page.url()).pathname,'/painel/alertas/'+kind);
        assert.equal(await page.locator('article.package').count(),0);
        await page.getByRole('link',{name:'Voltar ao painel'}).click();
        await page.locator('#pickup-form').waitFor();
        await page.waitForLoadState('networkidle');
      }
      const methods = await page.locator('[name=payment_method]').evaluateAll(els=>els.map(e=>e.value));
      assert.deepEqual(methods,['Pix Fast','Pix AI','Dinheiro']);
      let switched=false,switchCalls=0;
      const summary={total:4.9,fast_available:true,pix_zero_total:false,pix_configured:true,package_coverage:[],package_total_display:'R$ 4,90',surcharge_display:'R$ 0,00',discount_display:'R$ 0,00',total_display:'R$ 4,90',payment_url:'/painel/retirada/pix-fast/fixture',pix_code:'fixture',qr_code:'data:image/gif;base64,R0lGODlhAQABAAAAACw='};
      await page.route('**/painel/retirada/resumo',route=>{
        const method=route.request().postData().match(/name="payment_method"\r?\n\r?\n([^\r\n]+)/)?.[1];
        const held=!switched&&method!=='Pix Fast';
        return route.fulfill({status:held?409:200,json:held?{error:'Pix reservado',payment_url:summary.payment_url,switch_required:true,switch_order_ids:['fixture']}:summary});
      });
      await page.route('**/painel/retirada/trocar-modalidade',route=>{switchCalls++;switched=true;return route.fulfill({json:{switched:true,message:'Modalidade liberada.'}});});
      await page.locator('[name="package_ids"]').first().check();
      await page.locator('[name="payment_method"][value="Pix Fast"]').check();
      await page.locator('#existing-pickup-fast').waitFor({state:'visible'});
      const buttons=await page.locator('.pickup-payment-actions>.button:visible').evaluateAll(els=>els.map(e=>{const r=e.getBoundingClientRect();return {y:r.y,height:r.height};}));
      if(width>=768)assert.ok(buttons.every(r=>Math.abs(r.y-buttons[0].y)<2&&Math.abs(r.height-buttons[0].height)<2),'payment buttons misaligned');
      assert.equal(await page.locator('#generate-pickup-advance svg[data-icon="wallet-clock"]').count(),1);
      page.once('dialog',dialog=>dialog.dismiss());
      await page.locator('[name="payment_method"][value="Dinheiro"]').check();
      await page.waitForFunction(()=>document.querySelector('[name="payment_method"][value="Pix Fast"]').checked);
      assert.equal(switchCalls,0,'cancelled switch must not call API');
      page.on('dialog',dialog=>dialog.accept());
      const switchResponse=page.waitForResponse(response=>response.url().endsWith('/painel/retirada/trocar-modalidade'));
      await page.locator('[name="payment_method"][value="Pix AI"]').check();
      await switchResponse;
      await page.waitForFunction(()=>!document.querySelector('#pix-area').hidden);
      assert.equal(switchCalls,1);
      // A configured receiver without a usable payload must not show a broken image.
      summary.pix_code=null;summary.qr_code=null;
      await page.locator('[name="payment_method"][value="Dinheiro"]').check();
      await page.locator('[name="payment_method"][value="Pix AI"]').check();
      await page.waitForFunction(()=>document.querySelector('#pix-area').hidden&&!document.querySelector('#pickup-payment-error').hidden);
      assert.equal(await page.locator('#pix-qr').getAttribute('src'),null);
      assert.equal(await page.locator('#pix-code').inputValue(),'');
      assert.equal(await page.locator('#pickup-submit').isDisabled(),true);

      await page.unroute('**/painel/retirada/resumo');await page.unroute('**/painel/retirada/trocar-modalidade');

      await visit('/painel/configuracoes','settings');
      assert.equal(await page.locator('.settings-card').filter({hasText:'Envio de códigos'}).locator('svg[data-icon="mail-code"]').count(),1);

      await visit('/painel/retiradas/historico','history');
      assert.equal(await page.getByLabel('Data específica').count(),0);
      await visit('/painel/configuracoes/pagamentos-cliente','payment-order');
      if(width>800) {
        const first=await page.locator('.payment-order-table tbody tr').first().locator('td').first().boundingBox();
        assert.ok(first.width<130,'order column too wide: '+first.width);
      }
      assert.equal(await page.getByRole('link',{name:'Contratação do plano',exact:true}).locator('svg[data-icon="contract-add"]').count(),1);
      assert.equal(await page.getByRole('link',{name:'Renovação do plano',exact:true}).locator('svg[data-icon="refresh"]').count(),1);
      for (const path of ['/painel/configuracoes/aparencia','/painel/configuracoes/notificacoes','/painel/configuracoes/usuarios','/painel/configuracoes/pix','/painel/configuracoes/banners']) {
        await visit(path);
        const edges=await page.locator('main > .section-tabs, main > .panel-card').evaluateAll(els=>els.map(e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right};}));
        if(edges.length>1) assert.ok(edges.every(e=>Math.abs(e.left-edges[0].left)<2&&Math.abs(e.right-edges[0].right)<2),'staff alignment: '+path);
      }
      await visit('/painel/configuracoes/identidade','identity');
      assert.equal(await page.getByRole('link',{name:'Aparência',exact:true}).locator('svg[data-icon="palette"]').count(),1);
      assert.equal(await page.getByRole('link',{name:'Gerenciar banners',exact:true}).count(),0);
      await visit('/painel/blog','blog-editor');
      assert.equal(await page.locator('#blog-compose').getAttribute('open'),null);
      await page.getByRole('link',{name:'Novo artigo',exact:true}).click();
      assert.equal(await page.locator('#blog-compose').evaluate(e=>e.open),true);
      await page.getByLabel('Título',{exact:true}).fill('Artigo visual '+width);
      await page.getByLabel('Introdução / resumo',{exact:true}).fill('Resumo fictício para a validação do editor.');
      await page.getByLabel('Corpo do artigo',{exact:true}).fill('## Como receber\n\nConteúdo fictício de verificação.');
      await page.getByLabel('Endereço do artigo',{exact:true}).fill('visual-'+width);
      await page.getByRole('button',{name:'Pré-visualizar',exact:true}).click();
      await page.locator('[data-blog-dialog]').waitFor({state:'visible'});
      await page.getByRole('button',{name:'Fechar prévia'}).click();
      await page.getByRole('button',{name:'Salvar rascunho',exact:true}).click();
      await page.waitForLoadState('networkidle');
      assert.ok((await page.textContent('main')).includes('Artigo salvo com sucesso!'));
      await visit('/blog','public-blog');
      const article=page.locator('.blog-card h2 a').first();
      if(await article.count()) {await article.click();await page.waitForLoadState('networkidle');await page.screenshot({path:`${out}/article-${width}.png`,fullPage:true});}
      await visit('/painel/configuracoes/plano','plan-admin');
      if(width<=600) assert.ok(await page.locator('.plan-orders-table').evaluate(e=>e.scrollWidth<=e.parentElement.clientWidth+2),'plan cards overflow');
      for (const title of ['Validar participação de clientes','Ciclos e créditos']) {
        const rect=await page.locator('main > details').filter({has:page.locator('summary').filter({hasText:title})}).boundingBox();
        assert.ok(Math.abs(rect.x+rect.width/2-width/2)<2,title+' not centered');
      }
      await page.getByRole('button',{name:'Arquivar',exact:true}).first().click();
      await page.waitForLoadState('networkidle');
      await page.getByRole('link',{name:'Arquivadas',exact:true}).click();
      await page.getByRole('button',{name:'Restaurar',exact:true}).first().click();
      await page.waitForLoadState('networkidle');
      await page.getByRole('link',{name:'Ativas',exact:true}).click();
      assert.ok(await page.getByRole('button',{name:'Arquivar',exact:true}).count());
      assert.deepEqual(errors,[]);
      results.push({width,methods,approvedIcons:true,archiveRestore:true,blogDraft:true,errors});
      await context.close();
    }
    fs.writeFileSync(`${out}/results.json`,JSON.stringify(results,null,2));
    console.log(JSON.stringify(results));
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
