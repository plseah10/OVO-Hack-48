"""The look shared by every page."""

LOGO = """<svg xmlns="http://www.w3.org/2000/svg" width="168" height="32" viewBox="0 0 168 32">
<rect y="2" width="28" height="28" rx="8" fill="#06b6d4"/>
<path d="M6 11l8 6 8-6M6 10h16v12H6z" fill="none" stroke="#06222e" stroke-width="2" stroke-linejoin="round"/>
<text x="38" y="22" font-family="Figtree,Segoe UI,Arial,sans-serif" font-size="18" font-weight="600" fill="#06222e">Reply in five</text></svg>"""

CSS = """<style>
.block-container{max-width:1320px;padding:5rem 2rem 3rem}
h1,h2,h3{letter-spacing:-.015em;text-wrap:balance}

.st-key-nav{position:fixed;top:.6rem;left:50%;transform:translateX(-50%);width:auto;z-index:999991}
.st-key-nav button{padding:.3rem .8rem;min-height:2.4rem;white-space:nowrap}
.st-key-nav button[kind="primary"]{background:#cff6fd;border-color:#cff6fd;color:#06222e}

/* Inbox */
[class*="st-key-open_"] button{justify-content:flex-start;text-align:left;padding:.7rem .9rem}
[class*="st-key-open_"] button>div{justify-content:flex-start}
[class*="st-key-open_"] button p{text-align:left}
[class*="st-key-open_"] button[kind="primary"]{background:#cff6fd;border-color:#0e7490;color:#06222e}
.st-key-mail,.st-key-deal,.st-key-chart_total,.st-key-chart_new{background:#fff}
.mail{white-space:pre-wrap;line-height:1.6;overflow-wrap:anywhere}
.mail mark,.shot mark{background:#a5f0fb;color:#06222e;border-radius:3px;padding:1px 3px}

.stTextArea textarea:disabled{color:#1d4350;-webkit-text-fill-color:#1d4350;opacity:1}

/* Home */
.st-key-hero{background:radial-gradient(60% 55% at 8% 30%,#8eeafa 0,transparent 100%),radial-gradient(55% 60% at 95% 55%,#67dff5 0,transparent 100%),#e6fafe;
  border-radius:24px;padding:4.5rem 2rem 0;overflow:hidden}
.hero{text-align:center;max-width:780px;margin:0 auto}
.hero h1{font-size:clamp(2.2rem,5vw,3.8rem);line-height:1.08;letter-spacing:-.03em;font-weight:600;margin:0;padding:0;color:#06222e}
.hero h1 span{color:#0b7285}
.hero p{font-size:1.125rem;line-height:1.55;margin:1.25rem auto .5rem;max-width:56ch;color:#1d4350}
.stage{position:relative;max-width:1040px;margin:2rem auto 0;background:linear-gradient(120deg,#06b6d4,#22d3ee 55%,#8eeafa);border-radius:18px 18px 0 0;padding:2.5rem 2.5rem 0}
.shot{display:grid;grid-template-columns:1.05fr 1fr;background:#fff;border-radius:12px 12px 0 0;text-align:left;color:#06222e;font-size:.94rem;line-height:1.55;overflow:hidden}
.shot>div{padding:1.4rem 1.5rem 5.5rem}
.shot>div+div{border-left:1px solid #cdeaf1;background:#f6fdff}
.shot b{display:block;font-size:1.12rem;font-weight:600;margin-bottom:.15rem}
.shot small{font-size:.86rem;color:#45636e;display:block;margin-bottom:.8rem}
.shot p{margin:0 0 .7rem}
.note{position:absolute;right:-1rem;bottom:1.25rem;width:330px;background:#06222e;color:#e6fafe;border-radius:12px;padding:.9rem 1rem;font-size:.92rem;line-height:1.45;text-align:left;box-shadow:0 12px 30px #06222e40}

/* Info blocks on Home and How to use */
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:2rem;margin:.5rem 0 1rem}
.three h3{font-size:1.2rem;margin:0 0 .35rem;padding:0}
.three p{margin:0;line-height:1.55;color:#1d4350}
.steps{list-style:none;counter-reset:s;margin:0;padding:0;max-width:820px}
.steps li{counter-increment:s;position:relative;margin:0!important;padding:0 0 1.7rem 3.6rem;font-size:1rem;line-height:1.6}
.steps li::before{content:counter(s);position:absolute;left:0;top:0;width:2.3rem;height:2.3rem;border-radius:50%;background:#06b6d4;color:#06222e;font-weight:600;display:grid;place-items:center}
.steps li:not(:last-child)::after{content:"";position:absolute;left:1.1rem;top:2.6rem;bottom:.3rem;width:2px;background:#cdeaf1}
.steps b{display:block;font-size:1.15rem;font-weight:600;line-height:2.3rem}

/* Analytics */
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:1rem}
.cards div{border:1px solid #cdeaf1;border-radius:12px;padding:1.1rem 1.25rem}
.cards span{display:block;font-size:.95rem;font-weight:600}
.cards strong{display:block;font-size:2.3rem;line-height:1.25;font-weight:600;letter-spacing:-.02em}
.cards small{font-size:.88rem;color:#45636e}

@media(max-width:900px){.cards{grid-template-columns:repeat(2,1fr)}.note{display:none}}
@media(max-width:900px){.st-key-nav{position:static;transform:none;width:100%}}
@media(max-width:700px){.block-container{padding:4.5rem 1rem 2rem}.st-key-nav button{padding:.3rem .55rem}.st-key-hero{padding:2.75rem 1rem 0;border-radius:18px}
  .stage{padding:1rem 1rem 0}.shot,.three{grid-template-columns:1fr}.shot>div{padding-bottom:1.4rem}.three{gap:1.25rem}.shot>div+div{border-left:0;border-top:1px solid #cdeaf1}}
</style>"""
