"""Visual theme: near-black sidebar, light grey canvas, white rounded cards, slate + soft-blue accents (fintech dashboard style)."""

INK, MUTED, SLATE_DK, BLUE, BLUE_DK = "#0E1015", "#8A90A0", "#2B3140", "#BFD6FF", "#5B8DEF"

CSS = """
<style>
:root{--ink:#0E1015;--side:#0B0C10;--bg:#F4F5F7;--card:#fff;--line:#E7E9EE;--muted:#8A90A0;--p:#1B1F2A;--p2:#3A4154;--blue:#BFD6FF;--blue2:#5B8DEF;
--green:#1FA971;--amber:#F0A93A;--red:#E5484D;--shadow:0 1px 2px rgba(15,17,24,.04),0 8px 24px rgba(15,17,24,.05);--shadow-h:0 2px 4px rgba(15,17,24,.06),0 14px 32px rgba(15,17,24,.11)}
html,body,[class*="css"],.stApp,button,input,textarea{font-family:'Times New Roman',Times,serif,system-ui,-apple-system,'Segoe UI',sans-serif !important}
.stApp{background:var(--bg)}
.block-container{padding-top:3.4rem;max-width:1280px}
@keyframes fkzIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes fkzPop{0%{opacity:0;transform:translateY(8px) scale(.7)}100%{opacity:1;transform:none}}
@keyframes fkzPulse{0%{box-shadow:0 0 0 0 rgba(91,141,239,.55)}100%{box-shadow:0 0 0 12px rgba(91,141,239,0)}}
@keyframes fkzFloat{0%,100%{transform:translateY(0) rotate(-6deg)}50%{transform:translateY(-12px) rotate(-4deg)}}
@keyframes fkzFloat2{0%,100%{transform:translateY(0) rotate(7deg)}50%{transform:translateY(10px) rotate(5deg)}}
h1,h2,h3,h4{color:var(--ink) !important;letter-spacing:-.02em;font-weight:600 !important}
h1{font-size:1.7rem !important}
h2{font-size:1.35rem !important}
p,li,label,span{color:inherit}
header[data-testid="stHeader"]{background:transparent}
/* ---------- sidebar (dark) ---------- */
section[data-testid="stSidebar"]{background:var(--side);border-right:0}
section[data-testid="stSidebar"] *{color:#C9CDD8}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a{border-radius:10px;margin:3px 10px;padding:.5rem .8rem;transition:all .2s ease;font-weight:500;color:#9AA0AE}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover{background:#171A22;color:#fff}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"]{background:#fff;color:var(--ink)}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] *{color:var(--ink) !important;font-weight:600}
section[data-testid="stSidebar"] hr{border-color:#1E222C !important}
section[data-testid="stSidebar"] .stButton>button{background:#171A22;border:1px solid #232834;color:#E8EAF0;box-shadow:none}
section[data-testid="stSidebar"] .stButton>button:hover{background:#fff;color:var(--ink);border-color:#fff}
section[data-testid="stSidebar"] .stButton>button p{color:inherit !important}
section[data-testid="stSidebar"] .fkz-brand{color:#fff;background:none;-webkit-text-fill-color:#fff}
section[data-testid="stSidebar"] .fkz-sub{color:#7C8294}
section[data-testid="stSidebar"] .fkz-feed{border-bottom:0}
section[data-testid="stSidebar"] .fkz-feed .n{color:#fff}section[data-testid="stSidebar"] .fkz-feed .d{color:#8A90A0}
.fkz-help{background:#171A22;border:1px solid #232834;border-radius:14px;padding:12px 14px;margin:14px 0 8px}
.fkz-help b{color:#fff;font-size:13px;display:block}.fkz-help span{font-size:11px;color:#8A90A0;line-height:1.4;display:block;margin-top:2px}
/* ---------- buttons ---------- */
.stButton>button,.stFormSubmitButton>button,.stDownloadButton>button{border-radius:10px;border:1px solid var(--line);background:#fff;color:var(--ink);font-weight:500;padding:.5rem 1.1rem;transition:all .2s ease;box-shadow:0 1px 2px rgba(15,17,24,.04)}
.stButton>button:hover,.stFormSubmitButton>button:hover{border-color:var(--p);color:var(--p);transform:translateY(-1px);box-shadow:var(--shadow-h)}
.stButton>button[kind="primary"],.stFormSubmitButton>button[kind="primary"],.stFormSubmitButton>button[kind="primaryFormSubmit"]{background:var(--p);color:#fff;border:0;box-shadow:0 6px 16px rgba(27,31,42,.25)}
.stButton>button[kind="primary"]:hover,.stFormSubmitButton>button[kind="primary"]:hover,.stFormSubmitButton>button[kind="primaryFormSubmit"]:hover{color:#fff;background:#2B3140;box-shadow:0 10px 22px rgba(27,31,42,.32)}
.stButton>button[kind="primary"] p,.stFormSubmitButton>button[kind="primary"] p,.stFormSubmitButton>button[kind="primaryFormSubmit"] p{color:#fff !important}
.stButton>button:active{transform:scale(.98)}
/* ---------- inputs ---------- */
.stTextInput input,.stNumberInput input,.stDateInput input,.stTextArea textarea,div[data-baseweb="select"]>div{border-radius:10px !important;background:#fff !important;border:1px solid var(--line) !important;transition:all .2s}
.stTextInput input:focus,.stNumberInput input:focus,.stTextArea textarea:focus{border-color:var(--p) !important;box-shadow:0 0 0 3px rgba(27,31,42,.08) !important}
/* ---------- cards ---------- */
div[data-testid="stVerticalBlockBorderWrapper"]{background:var(--card);border:1px solid var(--line) !important;border-radius:16px !important;box-shadow:var(--shadow);transition:box-shadow .25s ease}
div[data-testid="stVerticalBlockBorderWrapper"]:hover{box-shadow:var(--shadow-h)}
[data-testid="stForm"]{background:var(--card);border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow);padding:1.4rem}
[data-testid="stMetric"]{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 18px;box-shadow:var(--shadow);transition:all .25s ease}
[data-testid="stMetric"]:hover{transform:translateY(-3px);box-shadow:var(--shadow-h)}
[data-testid="stMetricLabel"] p{color:var(--muted) !important;font-weight:500;font-size:.82rem}
[data-testid="stMetricValue"]{color:var(--ink);font-weight:600;letter-spacing:-.02em}
[data-testid="stPlotlyChart"]{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:10px 8px 2px;box-shadow:var(--shadow);overflow:hidden;transition:box-shadow .25s}
[data-testid="stPlotlyChart"]:hover{box-shadow:var(--shadow-h)}
[data-testid="stDataFrame"]{border-radius:14px;overflow:hidden;border:1px solid var(--line);box-shadow:var(--shadow)}
[data-testid="stExpander"]{background:#fff;border:1px solid var(--line) !important;border-radius:14px !important;box-shadow:var(--shadow)}
/* ---------- tabs as segmented control ---------- */
.stTabs [role="tablist"]{gap:4px;background:#fff;padding:4px;border-radius:12px;border:1px solid var(--line);width:fit-content;box-shadow:var(--shadow)}
.stTabs [role="tab"]{border-radius:9px;padding:7px 18px;height:auto;font-weight:500;color:var(--muted);transition:all .2s}
.stTabs [role="tab"][aria-selected="true"]{background:var(--p);color:#fff}
.stTabs [role="tab"][aria-selected="true"] *{color:#fff !important}
.stTabs [role="tablist"]>*:not([role="tab"]){display:none !important}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"],.stTabs [role="tablist"] [class*="highlight"]{display:none}
.stProgress>div>div>div>div{background:linear-gradient(90deg,#2B3140,#5B8DEF) !important;border-radius:99px}
.stProgress>div>div>div{background:#E7E9EE !important;border-radius:99px}
.stAlert{border-radius:12px;border:0}
hr{border-color:var(--line) !important}
/* ---------- components ---------- */
.fkz-banner{background:#fff;color:#2B3140;text-align:center;font-size:12px;font-weight:500;padding:6px;border-radius:999px;margin-bottom:14px;border:1px solid var(--line);box-shadow:var(--shadow)}
.fkz-banner::before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--amber);margin-right:8px;vertical-align:1px}
.fkz-pill{display:inline-block;padding:2px 11px;border-radius:999px;font-size:11.5px;font-weight:500;margin:0 2px}
.fkz-green{background:#DDF5EA;color:#14744F}.fkz-amber{background:#FDEFD6;color:#9A6212}.fkz-red{background:#FDE3E4;color:#B0262B}
.fkz-blue{background:#E1ECFF;color:#2A58B8}.fkz-slate{background:#ECEEF3;color:#566074}.fkz-violet{background:#E7E9F5;color:#3C4478}
.fkz-brand{font-weight:700;font-size:20px;letter-spacing:-.3px;color:var(--ink)}
.fkz-sub{color:var(--muted);font-size:12.5px;margin-top:-6px;font-weight:400}
.fkz-hero{background:linear-gradient(135deg,#12151C 0%,#2A3042 70%,#3B4A6E 130%);color:#fff;border-radius:18px;padding:24px 28px;margin-bottom:16px;box-shadow:var(--shadow-h);position:relative;overflow:hidden}
.fkz-hero::before,.fkz-hero::after{content:"";position:absolute;border-radius:50%;background:rgba(191,214,255,.10)}
.fkz-hero::before{width:220px;height:220px;right:-60px;top:-90px}.fkz-hero::after{width:150px;height:150px;right:90px;bottom:-90px}
.fkz-hero h2{color:#fff !important;margin:4px 0 6px 0}.fkz-hero p{color:#C9D3E8;margin:0}
.fkz-hero small{color:#9DB8EE;letter-spacing:1.5px;font-weight:600}
.fkz-decision{border-radius:18px;padding:22px 28px;color:#fff;margin-bottom:14px;box-shadow:var(--shadow-h)}
.fkz-decision h1,.fkz-decision h2,.fkz-decision h3{color:#fff !important}
.fkz-alert{border-radius:12px;padding:12px 16px;margin-bottom:8px;font-size:14px;border:1px solid}
/* ---------- dark bank card (used in dashboards + login) ---------- */
.fkz-card{background:radial-gradient(120% 140% at 85% 0%,#2E3445 0%,#14171F 60%);border-radius:18px;color:#fff;padding:18px 20px;box-shadow:0 18px 36px rgba(15,17,24,.35);position:relative;overflow:hidden;min-height:176px;transition:transform .3s ease}
.fkz-card:hover{transform:translateY(-3px)}
.fkz-card .chip{width:36px;height:26px;border-radius:6px;background:linear-gradient(135deg,#FFE3A6,#F2B84B);margin:10px 0 12px}
.fkz-card .num{font-size:15px;letter-spacing:2px;font-weight:500;color:#fff}
.fkz-card .meta{display:flex;justify-content:space-between;font-size:10.5px;margin-top:12px;color:#9AA0AE;letter-spacing:.8px}
.fkz-card .meta b{display:block;color:#fff;font-size:13px;letter-spacing:.1px;font-weight:500}
.fkz-card::after{content:"";position:absolute;right:-70px;top:-10px;width:230px;height:230px;border-radius:50%;border:34px solid rgba(255,255,255,.05)}
.fkz-card .visa{position:absolute;right:20px;top:46px;font-weight:700;font-style:italic;font-size:20px;letter-spacing:-.5px;color:#fff}
/* ---------- KPI tiles ---------- */
.fkz-kpi{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:var(--shadow);transition:all .25s ease;height:100%}
.fkz-kpi:hover{transform:translateY(-3px);box-shadow:var(--shadow-h)}
.fkz-kpi .ic{width:36px;height:36px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:17px;margin-bottom:10px}
.fkz-kpi .lb{color:var(--muted);font-size:12.5px;font-weight:500}.fkz-kpi .vl{font-size:23px;font-weight:600;color:var(--ink);letter-spacing:-.02em}
.fkz-kpi .sb{font-size:11.5px;color:var(--muted);margin-top:2px}
.fkz-kpi.grad{background:linear-gradient(135deg,#12151C,#2F3648);border:0}.fkz-kpi.grad .lb,.fkz-kpi.grad .sb{color:#A9B2C6}.fkz-kpi.grad .vl{color:#fff}
.fkz-kpi.peach{background:linear-gradient(135deg,#DDEAFF,#BFD6FF);border:0}.fkz-kpi.peach .vl{color:#12254A}.fkz-kpi.peach .lb,.fkz-kpi.peach .sb{color:#3C5486}
/* ---------- dashboard header + panels ---------- */
.fkz-dh{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin:2px 0 14px}
.fkz-dh h1{margin:0 !important;font-size:1.55rem !important}.fkz-dh .w{color:var(--muted);font-size:13px;margin-top:2px}
.fkz-dh .tools{display:flex;gap:8px;align-items:center}
.fkz-chipbtn{background:#fff;border:1px solid var(--line);border-radius:10px;padding:7px 14px;font-size:12px;font-weight:500;color:var(--ink);box-shadow:var(--shadow)}
.fkz-chipbtn.ic{width:34px;height:34px;padding:0;display:flex;align-items:center;justify-content:center}
.fkz-seg{display:inline-flex;background:#ECEEF3;border-radius:10px;padding:3px;gap:2px;margin-bottom:12px}
.fkz-seg span{padding:5px 16px;font-size:12px;border-radius:8px;color:var(--muted);font-weight:500}
.fkz-seg span.on{background:#fff;color:var(--ink);box-shadow:0 1px 3px rgba(15,17,24,.1)}
.fkz-panel{background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow);padding:16px 18px;height:100%}
.fkz-panel .ph{display:flex;justify-content:space-between;align-items:center;font-weight:600;font-size:14px;color:var(--ink);margin-bottom:6px}
.fkz-panel .ph small{font-weight:400;color:var(--muted);font-size:11.5px}
.fkz-bal .big{font-size:2rem;font-weight:600;letter-spacing:-.03em;color:var(--ink);margin:6px 0 2px}
.fkz-bal .cur{font-size:11.5px;color:var(--muted)}
.fkz-bal .trend{font-size:12px;color:var(--green);font-weight:500}
.fkz-bal .btns{display:flex;gap:8px;margin-top:14px}
.fkz-bal .btns span{flex:1;text-align:center;background:var(--p);color:#fff;border-radius:9px;padding:9px;font-size:12.5px;font-weight:500}
.fkz-bal .btns span.alt{background:var(--p);opacity:.92}
.fkz-tx{display:flex;gap:12px;align-items:center;padding:11px 0;border-bottom:1px solid #F0F1F5}
.fkz-tx:last-child{border-bottom:0}
.fkz-tx .ico{width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:15px;flex:none}
.fkz-tx .n{font-weight:500;font-size:13px;color:var(--ink)}.fkz-tx .d{font-size:11.5px;color:var(--muted)}
.fkz-tx .a{margin-left:auto;text-align:right;font-weight:600;font-size:13px;color:var(--ink)}.fkz-tx .a small{display:block;color:var(--muted);font-weight:400;font-size:11px}
.fkz-tx .a.pos{color:var(--green)}.fkz-tx .a.neg{color:var(--red)}
/* ---------- stepper timeline ---------- */
.fkz-steps{position:relative;padding-left:6px}
.fkz-step{display:flex;gap:12px;align-items:flex-start;padding:7px 0;position:relative;animation:fkzIn .5s ease both}
.fkz-step:not(:last-child)::before{content:"";position:absolute;left:11px;top:30px;bottom:-7px;width:2px;background:#E3E6EC}
.fkz-step.done:not(:last-child)::before{background:linear-gradient(#1B1F2A,#9DB8EE)}
.fkz-dot{width:24px;height:24px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600;background:#ECEEF3;color:#9AA0AE}
.fkz-step.done .fkz-dot{background:var(--p);color:#fff}
.fkz-step.current .fkz-dot{background:var(--blue2);color:#fff;animation:fkzPulse 1.4s infinite}
.fkz-step .tx{font-size:14px;font-weight:500;color:var(--ink);line-height:24px}.fkz-step.pending .tx{color:#9AA0AE;font-weight:400}
.fkz-step .tm{font-size:11px;color:#9AA0AE;margin-left:6px;font-weight:400}
/* ---------- auto-filled OTP ---------- */
.fkz-sms{display:flex;gap:12px;align-items:center;background:#fff;border:1px solid var(--line);border-left:4px solid var(--p);border-radius:12px;padding:12px 14px;box-shadow:var(--shadow);animation:fkzPop .5s ease both;margin:8px 0}
.fkz-sms .ic{font-size:22px}.fkz-sms .t{font-size:11px;color:var(--muted);font-weight:500}.fkz-sms .m{font-size:13.5px;color:var(--ink);font-weight:500}
.fkz-otp{display:flex;gap:10px;margin:10px 0}
.fkz-otp span{width:46px;height:56px;border-radius:12px;background:#fff;border:1.5px solid #CBD2E0;display:flex;align-items:center;justify-content:center;font-size:23px;font-weight:600;color:var(--p);box-shadow:var(--shadow);animation:fkzPop .45s ease both}
.fkz-otp.ok span{border-color:#34c38f;color:#14744F;background:#F0FBF6}
/* ---------- login ---------- */
.fkz-login-hero{background:radial-gradient(120% 90% at 85% 5%,#2E3548 0%,#12151C 62%);border-radius:24px;color:#fff;padding:34px 34px;min-height:600px;position:relative;overflow:hidden;box-shadow:0 24px 50px rgba(15,17,24,.35)}
.fkz-login-hero h1{color:#fff !important;font-size:2.15rem !important;line-height:1.18;margin:16px 0 10px;font-weight:600 !important}
.fkz-login-hero p{color:#B4BDD0;font-size:14px;line-height:1.6;max-width:360px}
.fkz-login-hero .logo{font-weight:700;font-size:20px;letter-spacing:-.3px;color:#fff}
.fkz-login-hero .glow{position:absolute;border-radius:50%;filter:blur(40px)}
.fkz-login-hero .g1{width:260px;height:260px;right:-60px;bottom:40px;background:rgba(91,141,239,.35)}
.fkz-login-hero .g2{width:180px;height:180px;left:-40px;bottom:-40px;background:rgba(191,214,255,.18)}
.fkz-login-hero .feat{position:relative;z-index:2;display:flex;gap:10px;align-items:center;margin:8px 0;font-weight:500;font-size:13px;color:#E8ECF6;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.08);padding:9px 14px;border-radius:12px;width:fit-content}
.fkz-stage{position:relative;height:250px;margin:10px 0 6px}
.fkz-cc{position:absolute;width:300px;height:184px;border-radius:18px;padding:18px 20px;color:#fff;box-shadow:0 26px 50px rgba(0,0,0,.45)}
.fkz-cc.main{left:52px;top:34px;background:linear-gradient(135deg,#0B0D12 0%,#242A3A 55%,#3A4A72 130%);border:1px solid rgba(255,255,255,.12);animation:fkzFloat 6s ease-in-out infinite;z-index:3}
.fkz-cc.back{left:150px;top:0;background:linear-gradient(135deg,#BFD6FF,#7FA6F2);width:280px;height:170px;animation:fkzFloat2 7s ease-in-out infinite;z-index:2;opacity:.95}
.fkz-cc .top{display:flex;justify-content:space-between;align-items:center;font-weight:600;font-size:14px}
.fkz-cc .chip{width:40px;height:30px;border-radius:7px;background:linear-gradient(135deg,#FFE3A6,#F2B84B);margin:18px 0 12px;position:relative}
.fkz-cc .chip::after{content:"";position:absolute;inset:7px 10px;border:1px solid rgba(0,0,0,.25);border-radius:3px}
.fkz-cc .num{font-size:17px;letter-spacing:2.5px;font-weight:500}
.fkz-cc .row{display:flex;justify-content:space-between;align-items:flex-end;margin-top:14px;font-size:10px;color:#9AA0AE;letter-spacing:.8px}
.fkz-cc .row b{display:block;color:#fff;font-size:12.5px;letter-spacing:.2px;font-weight:500}
.fkz-cc .visa{font-weight:700;font-style:italic;font-size:22px;color:#fff;letter-spacing:-.5px}
.fkz-cc .wave{font-size:18px;opacity:.8}
.fkz-mini{display:flex;gap:10px;margin-top:16px;position:relative;z-index:2}
.fkz-mini div{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:9px 14px;font-size:11px;color:#B4BDD0}
.fkz-mini b{display:block;font-size:17px;color:#fff;font-weight:600}
.fkz-feed{display:flex;gap:12px;align-items:center;padding:10px 0;border-bottom:1px dashed var(--line)}
.fkz-feed:last-child{border-bottom:0}
.fkz-feed .av{width:36px;height:36px;border-radius:50%;background:linear-gradient(135deg,#BFD6FF,#5B8DEF);color:#fff;font-weight:600;display:flex;align-items:center;justify-content:center;flex:none}
.fkz-feed .n{font-weight:500;font-size:13.5px;color:var(--ink)}.fkz-feed .d{font-size:12px;color:var(--muted)}
.fkz-feed .a{margin-left:auto;font-weight:600;font-size:13px;color:var(--ink)}

/* ===== v6: professional theme ===== */
html,body,.stApp,.stApp *:not([data-testid="stIconMaterial"]):not(code):not(pre):not([class*="material"]),
div[role="dialog"] *:not([data-testid="stIconMaterial"]):not(code):not(pre),[data-baseweb="popover"] *:not([data-testid="stIconMaterial"]){font-family:"Times New Roman",Times,serif !important}
h1,h2,h3,h4{font-weight:700 !important;letter-spacing:0 !important}
/* flat, restrained look */
.fkz-step,.fkz-step *,.fkz-sms,.fkz-otp span{animation:none !important}
.fkz-panel,.fkz-kpi,.fkz-off,.fkz-ok,.fkz-why,.fkz-fit,.fkz-warnbox{box-shadow:none !important}
.fkz-panel,.fkz-kpi,.fkz-feed,.fkz-sms,.fkz-off,.fkz-ok,.fkz-why,.fkz-fit,.fkz-warnbox{border-radius:6px !important}
.fkz-panel,.fkz-kpi{background:#fff !important;border:1px solid #D5DAE3 !important}
.fkz-kpi.grad{background:#1F3A5F !important;border-color:#1F3A5F !important}.fkz-kpi.grad *{color:#fff !important}
.fkz-kpi.peach{background:#F3F5F9 !important}
.fkz-pill{border-radius:4px !important}
.fkz-banner{border-radius:4px !important}
.fkz-bal .btns,.fkz-bal .trend{display:block}
.fkz-bal .btns{display:none !important}
[class*="fkz-"] .ic:empty,[class*="fkz-"] .ico:empty,[class*="fkz-"] .i:empty{display:none !important}
/* sidebar: brand on top, compact menu */
section[data-testid="stSidebar"]{width:14.5rem !important;min-width:14.5rem !important;max-width:14.5rem !important}
[data-testid="stSidebar"] > div:first-child{width:100% !important}
[data-testid="stSidebarHeader"]{padding:.5rem .75rem 0}
[data-testid="stSidebarUserContent"]{padding:.2rem .75rem .8rem}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.22rem}
[data-testid="stSidebar"] hr{margin:.4rem 0}
.fkz-sidebrand{font-size:1rem;font-weight:700;letter-spacing:.1em;color:#fff;line-height:1.1;padding:0 0 2px}
.fkz-sidesub{color:#AEB8C8;font-size:.7rem;letter-spacing:.05em;padding-bottom:6px;border-bottom:1px solid rgba(255,255,255,.22);margin-bottom:4px}
[data-testid="stSidebar"] .stButton>button{justify-content:flex-start;text-align:left;border-radius:4px;border:1px solid transparent;background:transparent;color:#E6EBF3;padding:.18rem .55rem;min-height:1.8rem}
[data-testid="stSidebar"] .stButton>button:hover{background:rgba(255,255,255,.10);border-color:rgba(255,255,255,.18);color:#fff}
[data-testid="stSidebar"] .stButton>button[kind="primary"]{background:#2563EB;color:#fff;border-color:#2563EB}
[data-testid="stSidebar"] .stButton>button p{font-size:.82rem;line-height:1.15}
[data-testid="stSidebar"] .stButton>button span[data-testid="stIconMaterial"]{font-size:1rem}
[data-testid="stSidebar"] .fkz-feed{padding:2px 0}
[data-testid="stSidebar"] .fkz-feed .av{width:26px;height:26px;font-size:.72rem}
[data-testid="stSidebar"] .fkz-feed .n{font-size:.82rem !important}[data-testid="stSidebar"] .fkz-feed .d{font-size:.7rem !important}

/* blue bars */
.fkz-bar{margin:8px 0 12px}.fkz-bar .bt{display:flex;justify-content:space-between;color:#111827;margin-bottom:4px}.fkz-bar .bt span:last-child{color:#1D4ED8;font-weight:700}
.fkz-bar .bk{height:12px;background:#DBEAFE;border:1px solid #BFDBFE;border-radius:3px;overflow:hidden}.fkz-bar .bf{height:100%;border-radius:2px}
/* circular progress loader */
.fkz-loader{max-width:560px;margin:12px auto;padding:26px 30px;border:1px solid #CBD5E1 !important;border-radius:8px !important;background:#fff;text-align:center}
.fkz-ringwrap{position:relative;width:140px;height:140px;margin:0 auto 14px}
.fkz-ringwrap .arc{position:absolute;inset:0;border-radius:50%}
.fkz-ringwrap .hole{position:absolute;inset:13px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;font-size:1.7rem;font-weight:700;color:#1D4ED8}
.fkz-loader .fkz-ringwrap .sp{position:absolute;inset:-7px;border-radius:50%;border:3px solid transparent;border-top-color:#60A5FA;border-right-color:#BFDBFE;animation:fkzspin 1.1s linear infinite !important}
@keyframes fkzspin{to{transform:rotate(360deg)}}
.fkz-lt{font-size:1.25rem;font-weight:700;color:#111827}.fkz-lsub{color:#4B5563;margin:2px 0 14px}
.fkz-ls{display:flex;justify-content:space-between;text-align:left;padding:6px 2px;border-top:1px solid #E5E7EB;color:#9CA3AF}
.fkz-ls.done{color:#166534}.fkz-ls.cur{color:#1D4ED8;font-weight:700}.fkz-ls .st{font-size:.92rem}
/* messages */
.fkz-ok{background:#EFF6FF;border:1px solid #BFDBFE;padding:10px 14px;margin:6px 0}
.fkz-off{background:#fff;border:1px solid #D5DAE3;border-left:4px solid #1F3A5F;padding:10px 14px;margin:6px 0}.fkz-off span{color:#4B5563}
.fkz-doc{padding:9px 2px;border-bottom:1px solid #E5E7EB}.fkz-doc b{display:block}.fkz-doc span{color:#4B5563}
.fkz-why{background:#FEF2F2;border:1px solid #FECACA;padding:10px 14px;margin:8px 0;color:#7F1D1D}
.fkz-fit{background:#F0FDF4;border:1px solid #BBF7D0;padding:10px 14px;margin:8px 0;color:#14532D}
.fkz-warnbox{background:#FFFBEB;border:1px solid #FDE68A;padding:10px 14px;margin:8px 0;color:#78350F}

/* ===== v7: professional sidebar ===== */
section[data-testid="stSidebar"]{background:#0D1320 !important;border-right:1px solid #1B2433 !important}
[data-testid="stSidebarUserContent"]{padding:.2rem .9rem 1rem !important}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.15rem !important}
[data-testid="stSidebar"] [data-testid="stElementContainer"]{margin:0 !important}
[data-testid="stSidebar"] hr{display:none !important}
.fkz-sidebrand{font-size:1.3rem !important;font-weight:700;letter-spacing:.16em;color:#FFFFFF !important;padding:.4rem .3rem 0;line-height:1.2}
.fkz-sidesub{font-size:.8rem !important;color:#8FA0B8 !important;letter-spacing:.06em;padding:.05rem .3rem .9rem;border-bottom:1px solid #1F2A3C !important;margin:0 0 .35rem 0 !important}
.fkz-sidelabel{font-size:.7rem !important;letter-spacing:.16em;text-transform:uppercase;color:#6B7B93 !important;font-weight:700;padding:.9rem .35rem .55rem;line-height:1.5;margin-bottom:.25rem}
[data-testid="stSidebar"] .stButton>button{justify-content:flex-start !important;background:transparent !important;border:0 !important;border-left:3px solid transparent !important;border-radius:4px !important;
  padding:.45rem .75rem !important;min-height:2.25rem !important;box-shadow:none !important;color:#CBD5E1 !important;transform:none !important;transition:background .15s}
[data-testid="stSidebar"] .stButton>button>div{justify-content:flex-start !important;width:100% !important;text-align:left !important}
[data-testid="stSidebar"] .stButton>button p{font-size:.98rem !important;line-height:1.2 !important;text-align:left !important;white-space:nowrap;color:inherit !important}
[data-testid="stSidebar"] .stButton>button:hover{background:rgba(255,255,255,.07) !important;color:#FFFFFF !important;border-left-color:rgba(255,255,255,.25) !important}
[data-testid="stSidebar"] .stButton>button[kind="primary"]{background:rgba(59,130,246,.18) !important;border-left-color:#3B82F6 !important;color:#FFFFFF !important}
[data-testid="stSidebar"] .stButton>button[kind="primary"] p{font-weight:700 !important;color:#FFFFFF !important}
[data-testid="stSidebar"] .stButton>button span[data-testid="stIconMaterial"]{font-size:1.15rem !important;color:#8FA0B8 !important;margin-right:.35rem}
[data-testid="stSidebar"] .stButton>button:hover span[data-testid="stIconMaterial"]{color:#FFFFFF !important}
.st-key-btn_signout button:hover{background:rgba(239,68,68,.14) !important;border-left-color:#EF4444 !important;color:#FCA5A5 !important}
.fkz-user{display:flex;gap:.75rem;align-items:center;padding:.7rem .8rem;background:#131C2B;border:1px solid #1F2A3C;border-radius:6px;margin:.1rem 0 .45rem 0}
.fkz-user .av{width:36px;height:36px;border-radius:50%;background:#2563EB;color:#FFFFFF !important;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:.9rem;flex:none}
.fkz-user .n{color:#F1F5F9 !important;font-weight:700;font-size:.98rem;line-height:1.2}
.fkz-user .d{color:#8FA0B8 !important;font-size:.8rem;line-height:1.3}
</style>
"""

DARK_CSS = """<style>
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"],[data-testid="stHeader"]{background:#0F141B !important;color:#E5E7EB}
[data-testid="stMain"] h1,[data-testid="stMain"] h2,[data-testid="stMain"] h3,[data-testid="stMain"] h4,[data-testid="stMain"] p,[data-testid="stMain"] li,[data-testid="stMain"] label,
[data-testid="stMain"] [data-testid="stMarkdownContainer"],[data-testid="stMain"] [data-testid="stCaptionContainer"],[data-testid="stMain"] [data-testid="stWidgetLabel"] p{color:#E5E7EB}
[data-testid="stMain"] [data-testid="stCaptionContainer"]{color:#9CA3AF}
.fkz-panel,.fkz-kpi,.fkz-sms,.fkz-feed,.fkz-loader,.fkz-off{background:#161C26 !important;border-color:#2B3442 !important;color:#E5E7EB}
[data-testid="stMain"] .fkz-feed .n{color:#F3F4F6}
.fkz-kpi.peach{background:#1B2230 !important}
.fkz-panel .ph,.fkz-kpi .vl,.fkz-bal .big,.fkz-lt,.fkz-tx .n,.fkz-bar .bt,.fkz-dh h1,.fkz-off b,.fkz-doc b{color:#F3F4F6 !important}
.fkz-kpi .lb,.fkz-kpi .sb,.fkz-panel .ph small,.fkz-bal .cur,.fkz-bal .trend,.fkz-tx .d,.fkz-dh .w,.fkz-lsub,.fkz-off span,.fkz-doc span{color:#9CA3AF !important}
.fkz-tx{border-color:#2B3442 !important}.fkz-ls{border-color:#2B3442 !important}
.fkz-bar .bk{background:#1E293B;border-color:#334155}
[data-testid="stMain"] [data-baseweb="input"],[data-testid="stMain"] [data-baseweb="base-input"],[data-testid="stMain"] [data-baseweb="select"] > div,[data-testid="stMain"] [data-baseweb="textarea"]{background:#1B2230 !important;border-color:#374151 !important}
[data-testid="stMain"] input,[data-testid="stMain"] textarea,[data-testid="stMain"] [data-baseweb="select"] *{background:transparent;color:#E5E7EB !important}
[data-baseweb="popover"] ul,[data-baseweb="popover"] [role="listbox"],[data-baseweb="menu"]{background:#1B2230 !important}
[data-baseweb="popover"] li,[data-baseweb="menu"] li{color:#E5E7EB !important}
[data-testid="stMain"] .stButton>button[kind="secondary"],[data-testid="stMain"] [data-testid="stBaseButton-secondary"]{background:#1B2230 !important;color:#E5E7EB !important;border-color:#374151 !important}
[data-testid="stMain"] .stButton>button[kind="secondary"] p{color:#E5E7EB !important}
[data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"]{border-color:#2B3442 !important}
[data-testid="stMain"] [data-testid="stExpander"]{background:#161C26;border-color:#2B3442}
[data-testid="stMain"] [data-testid="stExpander"] summary *{color:#E5E7EB !important}
[data-testid="stMain"] [data-testid="stAlert"]{background:#1B2230 !important}
[data-testid="stMain"] [data-testid="stAlert"] *{color:#E5E7EB !important}
[data-testid="stMain"] .stTabs [role="tab"]{color:#9CA3AF}[data-testid="stMain"] .stTabs [aria-selected="true"]{color:#fff}
[data-testid="stMain"] [data-testid="stMetric"]{background:#161C26;border-color:#2B3442}
[data-testid="stMain"] [data-testid="stMetricValue"],[data-testid="stMain"] [data-testid="stMetricLabel"] p{color:#F3F4F6}
div[role="dialog"]{background:#161C26 !important}
div[role="dialog"] h1,div[role="dialog"] h2,div[role="dialog"] h3,div[role="dialog"] p,div[role="dialog"] li,div[role="dialog"] label,div[role="dialog"] span,div[role="dialog"] b{color:#E5E7EB}
div[role="dialog"] [data-baseweb="input"],div[role="dialog"] [data-baseweb="select"] > div{background:#1B2230 !important}
[data-testid="stDataFrame"]{filter:invert(.92) hue-rotate(180deg)}
.stPlotlyChart text{fill:#E5E7EB !important}
.stPlotlyChart .gridlayer path,.stPlotlyChart .xgrid,.stPlotlyChart .ygrid{stroke:#2B3442 !important}
</style>"""
