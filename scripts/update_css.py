import re

with open('frontend/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

new_css = """<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{
  --ink:#0f172a;--ink2:#1e293b;--gold:#f59e0b;--gold-lt:#fef3c7;--gold-bd:#fcd34d;
  --bg:#f8fafc;--card:#ffffff;--bd:#e2e8f0;--bd2:#f1f5f9;
  --t1:#0f172a;--t2:#334155;--t3:#64748b;--t4:#94a3b8;
  --green:#15803d;--gbg:#f0fdf4;--amber:#b45309;--abg:#fffbeb;
  --red:#b91c1c;--rbg:#fef2f2;--blue:#2563eb;--bbg:#eff6ff;--bbd:#bfdbfe;
  --gray:#475569;--graybg:#f8fafc;
  --r:10px;--r2:16px;--sh:0 4px 6px -1px rgba(0,0,0,.05),0 2px 4px -2px rgba(0,0,0,.05);
  --sh-lg:0 10px 25px -3px rgba(0,0,0,.1),0 4px 6px -4px rgba(0,0,0,.05);
  --fs:15px;--fsm:14px;--fss:13px;--fsl:22px;
}
*{box-sizing:border-box;margin:0;padding:0;}
html,body{height:100%;font-family:'Inter','Noto Sans Devanagari',sans-serif;background:var(--bg);color:var(--t1);font-size:var(--fs);line-height:1.6;letter-spacing:-0.01em;}
button,input,select,textarea{font-family:inherit;font-size:var(--fs);}
.app{display:flex;height:100vh;overflow:hidden;}
.rail{width:260px;background:#0f172a;display:flex;flex-direction:column;flex-shrink:0;overflow-y:auto;border-right:1px solid rgba(255,255,255,.05);}
.rail-head{padding:24px 20px 16px;border-bottom:1px solid rgba(255,255,255,.08);}
.rail-logo{width:44px;height:44px;background:linear-gradient(135deg,var(--gold),#d97706);box-shadow:0 2px 10px rgba(245,158,11,.3);border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:14px;font-weight:700;color:#fff;margin-bottom:12px;}
.rail-title{color:#fff;font-size:15px;font-weight:700;line-height:1.3;letter-spacing:0;}
.rail-sub{color:rgba(255,255,255,.5);font-size:12px;margin-top:4px;}
.rail-nav{padding:16px 12px;flex:1;}
.nav-grp-label{color:rgba(255,255,255,.4);font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.8px;padding:12px 12px 6px;}
.nb{display:flex;align-items:center;gap:12px;width:100%;padding:10px 14px;border:none;background:none;border-radius:var(--r);cursor:pointer;color:#94a3b8;font-size:var(--fsm);font-weight:500;text-align:left;margin-bottom:4px;transition:all .2s ease;}
.nb:hover{background:rgba(255,255,255,.05);color:#f8fafc;}
.nb.on{background:rgba(37,99,235,.15);color:#60a5fa;box-shadow:inset 3px 0 0 var(--blue);}
.nb.sub{padding-left:30px;font-size:var(--fss);}
.nb svg{width:16px;height:16px;flex-shrink:0;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;}
.nbadge{margin-left:auto;background:var(--blue);color:#fff;font-size:11px;font-weight:700;padding:2px 8px;border-radius:12px;}
.rail-foot{padding:16px 20px;border-top:1px solid rgba(255,255,255,.08);font-size:12px;color:rgba(255,255,255,.3);}
.body{flex:1;display:flex;flex-direction:column;overflow:hidden;}
.topbar{background:rgba(255,255,255,.9);backdrop-filter:blur(8px);border-bottom:1px solid var(--bd);padding:16px 32px;display:flex;align-items:center;justify-content:space-between;flex-shrink:0;z-index:10;}
.tb-left h1{font-size:var(--fsl);font-weight:700;color:var(--ink);}
.tb-left p{font-size:var(--fsm);color:var(--t3);margin-top:2px;}
.tb-right{display:flex;align-items:center;gap:16px;}
.tb-date{font-size:var(--fsm);color:var(--t3);font-weight:500;}
.ltog{display:flex;border:1px solid var(--bd);border-radius:var(--r);overflow:hidden;background:var(--bd2);padding:2px;}
.lbtn{padding:6px 14px;border:none;background:transparent;border-radius:calc(var(--r) - 2px);cursor:pointer;font-size:var(--fss);font-weight:600;color:var(--t3);transition:all .2s ease;}
.lbtn.on{background:var(--card);color:var(--ink);box-shadow:0 1px 3px rgba(0,0,0,.1);}
.btn{padding:8px 16px;border-radius:var(--r);font-size:var(--fsm);font-weight:600;cursor:pointer;border:1px solid transparent;transition:all .2s cubic-bezier(.4,0,.2,1);display:inline-flex;align-items:center;justify-content:center;gap:6px;}
.btn:active{transform:scale(.97);}
.btn-dk{background:var(--ink);color:#fff;box-shadow:0 1px 2px rgba(0,0,0,.1);}
.btn-dk:hover{background:var(--ink2);box-shadow:0 4px 12px rgba(15,23,42,.15);transform:translateY(-1px);}
.btn-ol{background:var(--card);color:var(--t2);border-color:var(--bd);box-shadow:0 1px 2px rgba(0,0,0,.05);}
.btn-ol:hover{border-color:var(--ink);color:var(--ink);background:var(--graybg);}
.btn-rd{background:var(--red);color:#fff;box-shadow:0 2px 4px rgba(185,28,28,.2);}
.btn-rd:hover{background:#991b1b;box-shadow:0 4px 12px rgba(185,28,28,.3);transform:translateY(-1px);}
.btn-sm{padding:6px 14px;font-size:var(--fss);}
.content{flex:1;overflow-y:auto;padding:32px;}
.screen{display:none;animation:fadeIn .3s ease;}
@keyframes fadeIn{from{opacity:0;transform:translateY(5px);}to{opacity:1;transform:translateY(0);}}
.screen.on{display:block;}
.empty{padding:48px;text-align:center;color:var(--t3);font-size:var(--fsm);}
.card{background:var(--card);border:1px solid var(--bd);border-radius:var(--r2);padding:24px;box-shadow:var(--sh);margin-bottom:20px;transition:box-shadow .2s ease;}
.card:hover{box-shadow:var(--sh-lg);}
.sc{background:var(--card);border:1px solid var(--bd);border-radius:var(--r2);overflow:hidden;box-shadow:var(--sh);margin-bottom:20px;transition:box-shadow .2s ease;}
.sc:hover{box-shadow:var(--sh-lg);}
.sch{padding:16px 20px;border-bottom:1px solid var(--bd2);font-size:var(--fsm);font-weight:700;background:#fafaf9;display:flex;justify-content:space-between;align-items:center;color:var(--ink);}
.scn{font-size:var(--fss);font-weight:500;color:var(--t3);}
.uwrap{max-width:760px;margin:0 auto;}
.phase-row{display:flex;gap:12px;margin-bottom:20px;}
.pbtn{flex:1;padding:12px;border:2px solid var(--bd);border-radius:var(--r);background:var(--card);cursor:pointer;font-weight:700;font-size:var(--fsm);color:var(--t2);transition:all .2s ease;}
.pbtn.on{border-color:var(--blue);background:var(--bbg);color:var(--blue);box-shadow:0 2px 8px rgba(37,99,235,.15);}
.dz{border:2px dashed var(--bd);border-radius:var(--r2);padding:48px 24px;text-align:center;cursor:pointer;transition:all .3s ease;background:#fafaf9;}
.dz:hover,.dz.drag{border-color:var(--blue);background:var(--bbg);transform:translateY(-2px);box-shadow:var(--sh);}
.dz-ico{width:48px;height:48px;margin:0 auto 16px;color:var(--blue);opacity:.8;}
.dz-ico svg{width:100%;height:100%;fill:none;stroke:currentColor;stroke-width:1.5;}
.dz h3{font-size:16px;font-weight:700;margin-bottom:6px;color:var(--ink);}
.dz p{font-size:var(--fsm);color:var(--t3);}
.fchip{display:none;align-items:center;gap:12px;padding:14px 16px;background:var(--card);border:1px solid var(--bd);border-left:4px solid var(--blue);border-radius:var(--r);margin-top:16px;box-shadow:var(--sh);}
.fchip.show{display:flex;animation:fadeIn .3s ease;}
.fcn{font-size:var(--fsm);font-weight:600;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--ink);}
.fcrm{background:none;border:none;cursor:pointer;color:var(--t3);font-size:18px;padding:4px 8px;border-radius:4px;transition:all .2s ease;}
.fcrm:hover{background:var(--rbg);color:var(--red);}
.subbtn{display:none;width:100%;margin-top:16px;padding:14px;background:linear-gradient(135deg,var(--blue),#1d4ed8);color:#fff;border:none;border-radius:var(--r);font-size:var(--fs);font-weight:600;cursor:pointer;transition:all .2s ease;box-shadow:0 2px 6px rgba(37,99,235,.2);}
.subbtn.show{display:block;animation:fadeIn .3s ease;}
.subbtn:hover{box-shadow:0 4px 15px rgba(37,99,235,.3);transform:translateY(-1px);}
.subbtn:active{transform:scale(.98);}
.subbtn:disabled{opacity:.6;cursor:not-allowed;transform:none;box-shadow:none;}
.progbox{display:none;background:var(--card);border:1px solid var(--bd);border-radius:var(--r2);padding:24px;margin-top:16px;box-shadow:var(--sh);}
.progbox.show{display:block;animation:fadeIn .3s ease;}
.progtop{display:flex;align-items:center;gap:12px;margin-bottom:16px;}
.spin{width:22px;height:22px;border:3px solid var(--bd2);border-top-color:var(--blue);border-radius:50%;animation:spin 1s linear infinite;flex-shrink:0;}
@keyframes spin{to{transform:rotate(360deg);}}
.steps{list-style:none;font-size:var(--fsm);color:var(--t3);}
.step{padding:6px 0 6px 24px;position:relative;transition:all .3s ease;}
.step::before{content:"·";position:absolute;left:8px;font-weight:700;}
.step.done{color:var(--green);font-weight:600;}.step.done::before{content:"✓";}
.rpw{display:none;}.rpw.show{display:block;animation:fadeIn .4s ease;}
.rbar{padding:16px 20px;border-radius:var(--r2);margin-bottom:20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap;box-shadow:var(--sh);}
.risk-RED{background:var(--rbg);border:1px solid #fca5a5;color:var(--red);}
.risk-YELLOW{background:var(--abg);border:1px solid #fcd34d;color:var(--amber);}
.risk-GREEN{background:var(--gbg);border:1px solid #86efac;color:var(--green);}
.rico{font-size:28px;flex-shrink:0;}.rtxt{flex:1;}.rtitle{font-size:18px;font-weight:700;}.rdesc{font-size:var(--fsm);font-weight:500;margin-top:2px;opacity:.9;}
.rbtns{display:flex;gap:10px;flex-shrink:0;flex-wrap:wrap;}
.mg{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:16px;}
.mk{font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--t3);margin-bottom:4px;font-weight:600;}
.mv{font-size:var(--fs);font-weight:600;color:var(--ink);}
.srow{display:flex;align-items:center;gap:16px;margin-top:20px;background:#fafaf9;padding:12px;border-radius:var(--r);}
.strack{flex:1;height:12px;background:var(--bd2);border-radius:6px;overflow:hidden;box-shadow:inset 0 1px 2px rgba(0,0,0,.05);}
.sfill{height:100%;border-radius:6px;transition:width 1s cubic-bezier(.4,0,.2,1);}
.snum{font-size:22px;font-weight:700;white-space:nowrap;color:var(--ink);}
.ctrs{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-bottom:20px;}
.ctr{background:var(--card);border:1px solid var(--bd);border-radius:var(--r2);padding:16px 8px;text-align:center;box-shadow:var(--sh);transition:transform .2s ease;}
.ctr:hover{transform:translateY(-2px);box-shadow:var(--sh-lg);border-color:var(--bd2);}
.ctr-n{font-size:28px;font-weight:700;line-height:1.1;}
.ctr-l{font-size:12px;color:var(--t3);text-transform:uppercase;letter-spacing:.5px;margin-top:4px;font-weight:600;}
.c-ink{color:var(--ink);}.c-g{color:var(--green);}.c-a{color:var(--amber);}.c-r{color:var(--red);}.c-gy{color:var(--gray);}
.cr{display:grid;grid-template-columns:110px 1fr 100px 80px 40px;gap:16px;padding:16px 20px;border-bottom:1px solid var(--bd2);font-size:var(--fsm);align-items:start;transition:background .2s ease;}
.cr:last-child{border-bottom:none;}
.cr:hover{background:#fafaf9;}
.op{display:inline-block;font-size:11px;font-weight:700;padding:4px 10px;border-radius:6px;letter-spacing:.3px;}
.op-PASS{background:var(--gbg);color:var(--green);border:1px solid #bbf7d0;}
.op-FAIL{background:var(--rbg);color:var(--red);border:1px solid #fecaca;}
.op-CANNOT_VERIFY{background:var(--abg);color:var(--amber);border:1px solid #fde68a;}
.op-INSUFFICIENT_DATA{background:var(--graybg);color:var(--gray);border:1px solid #e2e8f0;}
.ctitle{font-weight:600;font-size:15px;color:var(--ink);line-height:1.4;}
.creason{font-size:var(--fsm);color:var(--t2);margin-top:4px;line-height:1.5;}
.csnip{font-size:13px;color:var(--t3);font-style:italic;margin-top:8px;padding:8px 12px;border-left:3px solid var(--blue);background:var(--bbg);border-radius:0 4px 4px 0;}
.aitag{display:inline-flex;align-items:center;font-size:10px;background:var(--blue);color:#fff;padding:2px 6px;border-radius:4px;margin-left:8px;font-weight:700;vertical-align:middle;}
.sv{display:inline-block;font-size:11px;font-weight:700;padding:3px 8px;border-radius:4px;}
.sv-critical{background:var(--rbg);color:var(--red);}
.sv-major{background:var(--abg);color:var(--amber);}
.sv-minor{background:var(--graybg);color:var(--gray);}
.mcb{width:18px;height:18px;cursor:pointer;accent-color:var(--blue);}
.sgr{display:grid;grid-template-columns:24px 1fr;gap:12px;padding:16px 20px;border-bottom:1px solid var(--bd2);font-size:var(--fsm);}
.sgr:last-child{border-bottom:none;}
.sgtitle{font-weight:700;font-size:15px;color:var(--ink);}
.sgact{font-size:var(--fsm);color:var(--t2);margin-top:4px;line-height:1.5;}
.rbody{padding:24px;}
.frow{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px;}
.fgrp{display:flex;flex-direction:column;gap:6px;}
.flbl{font-size:var(--fsm);font-weight:600;color:var(--t2);}
.finp{padding:10px 14px;border:1px solid var(--bd);border-radius:var(--r);font-size:var(--fsm);color:var(--t1);background:var(--card);transition:all .2s ease;}
.finp:focus{outline:none;border-color:var(--blue);box-shadow:0 0 0 3px rgba(37,99,235,.15);}
.fta{padding:10px 14px;border:1px solid var(--bd);border-radius:var(--r);font-size:var(--fsm);color:var(--t1);background:var(--card);resize:vertical;min-height:80px;transition:all .2s ease;}
.fta:focus{outline:none;border-color:var(--blue);box-shadow:0 0 0 3px rgba(37,99,235,.15);}
.ract{display:flex;gap:12px;justify-content:flex-end;margin-top:20px;flex-wrap:wrap;padding-top:16px;border-top:1px solid var(--bd2);}
.htbl{background:var(--card);border:1px solid var(--bd);border-radius:var(--r2);overflow:hidden;box-shadow:var(--sh);}
.hh{display:grid;grid-template-columns:1fr 120px 120px 90px 100px;padding:12px 20px;background:#fafaf9;border-bottom:1px solid var(--bd);font-size:12px;font-weight:700;color:var(--t3);text-transform:uppercase;letter-spacing:.5px;}
.hr{display:grid;grid-template-columns:1fr 120px 120px 90px 100px;padding:16px 20px;border-bottom:1px solid var(--bd2);cursor:pointer;align-items:center;font-size:var(--fsm);transition:background .2s ease;}
.hr:hover{background:#fafaf9;}
.hr:last-child{border-bottom:none;}
.hfn{font-weight:600;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.hsub{font-size:var(--fss);color:var(--t3);margin-top:2px;}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;margin-left:6px;box-shadow:0 0 4px currentColor;}
.dot-G{background:var(--green);color:var(--green);}.dot-Y{background:var(--amber);color:var(--amber);}.dot-R{background:var(--red);color:var(--red);}
.fr2{display:grid;grid-template-columns:1fr 130px 120px 80px 100px;padding:16px 20px;border-bottom:1px solid var(--bd2);cursor:pointer;align-items:center;font-size:var(--fsm);transition:background .2s ease;}
.fr2:hover{background:#fafaf9;}.fr2:last-child{border-bottom:none;}
.failrow{padding:16px 20px;border-bottom:1px solid var(--bd2);font-size:var(--fsm);}
.failrow:last-child{border-bottom:none;}
.fcode{font-size:11px;font-weight:700;padding:3px 8px;border-radius:4px;display:inline-block;margin-right:8px;}
.fcode-CRITICAL{background:var(--rbg);color:var(--red);border:1px solid #fecaca;}
.fcode-MAJOR{background:var(--abg);color:var(--amber);border:1px solid #fde68a;}
.fcode-MINOR{background:var(--graybg);color:var(--gray);border:1px solid #e2e8f0;}
.fcourt{font-size:13px;color:var(--t3);font-style:italic;margin-top:6px;padding:8px 12px;border-left:3px solid var(--bd);background:#fafaf9;}
.draftbox{background:var(--abg);border:1px solid #fde68a;border-radius:var(--r);padding:20px;white-space:pre-wrap;font-size:var(--fsm);line-height:1.7;color:var(--ink);}
.rtbl{width:100%;border-collapse:collapse;}
.rtbl th{padding:12px 16px;font-size:12px;font-weight:700;color:var(--t3);text-transform:uppercase;letter-spacing:.5px;background:#fafaf9;border-bottom:1px solid var(--bd);text-align:left;}
.rtbl td{padding:14px 16px;font-size:var(--fsm);border-bottom:1px solid var(--bd2);color:var(--t2);}
.rtbl tr:last-child td{border-bottom:none;}.rtbl tr:hover td{background:#fafaf9;}
.sg{color:var(--green);font-weight:700;}.sw{color:var(--amber);font-weight:700;}.sb{color:var(--red);font-weight:700;}
.pat{background:var(--card);border:1px solid var(--bd);border-left:4px solid var(--blue);border-radius:var(--r);padding:16px 20px;margin-bottom:12px;box-shadow:var(--sh);transition:box-shadow .2s ease;}
.pat:hover{box-shadow:var(--sh-lg);}
.pat-type{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;color:var(--blue);margin-bottom:4px;}
.pat-desc{font-size:15px;font-weight:600;margin-bottom:4px;color:var(--ink);}
.pat-meta{font-size:var(--fss);color:var(--t3);}
.insuff{background:var(--abg);border:1px solid #fcd34d;border-left:4px solid var(--amber);border-radius:var(--r);padding:14px 16px;margin-bottom:16px;font-size:var(--fsm);color:var(--amber);display:none;align-items:center;gap:8px;}
.insuff.show{display:flex;}
@media print{
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact;}
  .rail,.topbar,.phase-row,.progbox,.subbtn,.dz,.fchip,
  .rbtns,.ract,.ltog,.nb,.rail-foot,
  #scHist,#scSamHist,#scPat,#scRank{display:none!important;}
  .app,.body,.content{display:block!important;height:auto;overflow:visible;}
  .screen{display:none!important;}
  #scSop{display:block!important;}
  .rpw{display:block!important;}
  body{font-size:13px;background:#fff;color:#000;}
  .phdr{display:block!important;}
  .sc,.card{border:1px solid #ccc;page-break-inside:avoid;margin-bottom:12px;box-shadow:none;}
  .cr{font-size:12px;padding:8px 12px;grid-template-columns:85px 1fr 90px 60px;page-break-inside:avoid;}
  .cr>div:last-child{display:none;}
  .ctrs{gap:8px;}.ctr{padding:10px;border:1px solid #ccc;}
  .ctr-n{font-size:20px;}
}.phdr{display:none;}
@media (max-width: 768px) {
  .app{flex-direction:column;height:auto;min-height:100vh;}
  .rail{width:100%;max-height:none;flex-shrink:0;}
  .rail-nav{display:flex;flex-wrap:wrap;gap:8px;padding:12px;}
  .nav-grp-label{width:100%;margin-bottom:0;}
  .nb{width:calc(50% - 4px);margin-bottom:0;padding:12px;}
  .content{padding:16px;}
  .tb-right{display:none;}
  .topbar{padding:16px;flex-direction:column;align-items:flex-start;gap:8px;}
  .ctrs{grid-template-columns:repeat(2,1fr);}
  .frow{grid-template-columns:1fr;}
  .cr,.hh,.hr,.fr2{grid-template-columns:1fr;gap:8px;}
  .cr>div:last-child{display:none;}
  .cr>div:first-child{display:flex;gap:8px;align-items:center;}
}
</style>"""

content = re.sub(r'<link href="[^"]+".*?>\s*<style>.*?</style>', new_css, content, flags=re.DOTALL)

with open('frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(content)
