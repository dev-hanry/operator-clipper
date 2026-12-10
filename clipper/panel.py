"""HTML / CSS / JS of the Settings panel on the review page (kept apart from review.py's server code)."""

CSS = r"""
body.cp main,body.cp .tools,body.cp #fb,body.cp #fs,body.cp #fr{display:none}
#cp{display:none;max-width:1180px;margin:0 auto;padding:14px 16px 80px}
#cp{--cp-top:calc(var(--hdr-h,84px) + 16px)}
body.cp #cp{display:grid;grid-template-columns:220px minmax(0,1fr);gap:32px;align-items:start}
.cp-nav{position:sticky;top:var(--cp-top);display:flex;flex-direction:column;gap:2px;max-height:calc(100vh - var(--cp-top) - 16px);overflow-y:auto}
.cp-nav a{display:flex;flex-direction:column;gap:1px;padding:8px 10px 8px 12px;border-left:3px solid transparent;border-radius:var(--radius-sm);color:var(--txt);text-decoration:none}
.cp-nav a b{font-size:14px;font-weight:600}
.cp-nav a small{font-size:12px;color:var(--dim);line-height:1.35}
.cp-nav a:hover{background:var(--chip)}
.cp-nav a.on{border-left-color:var(--acc);background:var(--acc-bg);color:var(--acc-text)}
.cp-nav a.on small{color:var(--acc-text);opacity:.85}
.cp-nav a:focus-visible,.sw input:focus-visible+.sw-t,.seg button:focus-visible,.csave button:focus-visible,.cbtn:focus-visible,.rng input:focus-visible,.chk input:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.cp-main{min-width:0;max-width:860px;width:100%}
#cp .csec{display:none;margin:0}
#cp .csec.on{display:block}
.cs-h{margin:0 0 14px}
.cs-h h2{margin:0;font-family:var(--f-disp);font-size:22px;font-weight:650;color:var(--txt);line-height:1.25}
.cs-d{margin:4px 0 0;font-size:13px;color:var(--dim)}
.cs-live:not(:empty)::before{content:" \00B7 "}
.csec>.cbody{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius-lg,14px);padding:16px}
.sub{background:var(--sunk);border:1px solid var(--line2);border-radius:var(--radius);padding:12px 14px;display:flex;flex-direction:column;gap:12px}
.sub>h3{margin:0;font-size:13px;font-weight:650;color:var(--txt)}
@media(max-width:899px){
 body.cp #cp{display:block}
 .cp-nav{position:relative;flex-direction:row;gap:8px;overflow-x:auto;overflow-y:hidden;max-height:none;margin:0 0 14px;padding:2px 0 4px;scrollbar-width:none}
 .cp-nav::-webkit-scrollbar{display:none}
 .cp-nav a{flex:none;border:1px solid var(--line);border-left-width:1px;border-radius:999px;padding:6px 14px;background:var(--panel)}
 .cp-nav a small{display:none}
 .cp-nav a.on{border-color:transparent}
 .csec>.cbody{padding:12px}
}
.sw{display:inline-flex;gap:10px;align-items:center;cursor:pointer;font-size:14px;color:var(--txt)}
.sw input{position:absolute;opacity:0;width:1px;height:1px}
.sw-t{position:relative;flex:none;width:38px;height:22px;border-radius:999px;background:var(--chip);border:1px solid var(--line);transition:background .15s}
.sw-t::after{content:"";position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:var(--dim);transition:transform .15s,background .15s}
.sw input:checked+.sw-t{background:var(--acc);border-color:transparent}
.sw input:checked+.sw-t::after{transform:translateX(16px);background:var(--acc-ink)}
.wm-grid{display:grid;grid-template-columns:minmax(0,1fr) 200px;gap:18px;align-items:start}
@media(max-width:640px){.wm-grid{grid-template-columns:minmax(0,1fr)}}
.wm-ctl{display:flex;flex-direction:column;gap:14px;min-width:0}
.wm-acs{display:flex;flex-direction:column}
.wm-ac{display:grid;grid-template-columns:auto minmax(0,1fr) minmax(0,1.2fr) auto;gap:10px;align-items:center;padding:8px 0;border-top:1px solid var(--line2);font-size:13px}
.wm-ac:first-child{border-top:0}
.wm-ac .nm{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wm-ac .wt{font-family:var(--f-disp);font-weight:600;color:var(--acc-text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wm-ac.off .wt{color:var(--dim);font-family:inherit;font-weight:400}
.wm-ac .src{color:var(--dim);font-size:12px;white-space:nowrap}
@media(max-width:640px){.wm-ac{grid-template-columns:auto minmax(0,1fr)}.wm-ac .wt{grid-column:1/-1}.wm-ac .src{grid-column:1/-1;white-space:normal}}
.wm-prevw{display:flex;flex-direction:column;gap:8px;align-items:center}
.wm-prev{position:relative;width:180px;height:320px;overflow:hidden;border-radius:var(--radius);border:1px solid var(--line);background:linear-gradient(165deg,#1d2c52 0%,#3b2150 55%,#0c111f 100%)}
.wm-t{position:absolute;left:50%;top:52%;transform:translate(-50%,-50%);color:#fff;font-weight:700;white-space:nowrap;text-shadow:0 1px 3px rgba(0,0,0,.45);font-family:var(--f-ui);pointer-events:none}
.wm-prev[data-size=small] .wm-t{font-size:10px}
.wm-prev[data-size=medium] .wm-t{font-size:14px}
.wm-prev[data-size=large] .wm-t{font-size:19px}
.wm-prev[data-style=center] .wm-t{top:52%}
.wm-prev[data-style=low] .wm-t{top:70%}
.wm-prev[data-style=drift] .wm-t{animation:wmx 17s ease-in-out infinite,wmy 11s ease-in-out infinite}
.wm-prev.off .wm-t{display:none}
.wm-off{display:none;position:absolute;inset:0;align-items:center;justify-content:center;font-size:12px;color:#ffffffb0}
.wm-prev.off .wm-off{display:flex}
@keyframes wmx{0%,100%{left:50%}25%{left:70%}75%{left:30%}}
@keyframes wmy{0%,100%{top:50%}25%{top:58%}75%{top:42%}}
@media(prefers-reduced-motion:reduce){.wm-prev[data-style=drift] .wm-t{animation:none;top:50%}.sw-t,.sw-t::after{transition:none}}
.seg[role=radiogroup]{flex-wrap:wrap;max-width:100%}
.cbody{display:flex;flex-direction:column;gap:12px}
.cgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}
.fld{display:flex;flex-direction:column;gap:4px;min-width:0}
.fld>label,.fld>.lab{font-size:12px;color:var(--dim)}
.fld input[type=text],.fld input[type=number],.fld input[type=url],.fld select,.fld textarea,.cp-in{width:100%;background:var(--field);color:var(--txt);border:1px solid var(--line);border-radius:var(--radius-sm);padding:8px;font:inherit;min-width:0}
.fld input:focus,.fld select:focus,.fld textarea:focus,.cp-in:focus{outline:2px solid var(--acc);border-color:transparent}
.chk{display:flex;gap:8px;align-items:center;font-size:14px;color:var(--txt);cursor:pointer}
.chk input{width:18px;height:18px;accent-color:var(--acc)}
.rng{display:flex;gap:8px;align-items:center}.rng span{flex:none}.rng input{flex:1;min-width:0;accent-color:var(--acc)}.rng output{flex:none;min-width:48px;text-align:right;font-variant-numeric:tabular-nums}
.help{font-size:12px;color:var(--dim)}
.csave{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.csave button,.cbtn{border:0;border-radius:8px;padding:8px 16px;font:inherit;font-weight:600;cursor:pointer;color:var(--acc-ink);background:var(--acc)}
.cbtn.sec{background:var(--btn);color:var(--btn-ink)}.cbtn.dng{background:var(--bad-bg);color:var(--bad-ink)}.cbtn:disabled,.csave button:disabled{opacity:.5;cursor:default}
.cmsg{font-size:13px}.cmsg.ok{color:var(--ok)}.cmsg.bad{color:var(--bad)}.cmsg.warn{color:var(--warn)}
.ai-now{border:1px solid var(--line);border-left:4px solid var(--acc);border-radius:var(--radius-sm);background:var(--panel);padding:10px 12px;font-size:14px;font-weight:600}
.ai-now.warn{border-left-color:var(--warn);background:var(--warn-bg);color:var(--warn-ink)}.ai-now.off{border-left-color:var(--line);color:var(--dim);font-weight:500}
.km-bar{display:flex;gap:10px;flex-wrap:wrap}
#cp [hidden]{display:none!important}
.km-form{border:1px solid var(--line);border-radius:var(--radius);background:var(--panel);padding:14px;display:flex;flex-direction:column;gap:12px}
.km-form>h3,.km-pick>h3{margin:0;font-size:14px}
.km-list{display:flex;flex-direction:column;gap:10px}
.km-card{border:1px solid var(--line);border-radius:var(--radius);background:var(--panel);padding:12px;display:flex;flex-direction:column;gap:8px;min-width:0}
.km-card.on{border-color:var(--ok);box-shadow:0 0 0 1px var(--ok) inset}
.km-head{display:flex;align-items:center;gap:10px;min-width:0}
.km-badge{flex:none;width:36px;height:36px;border-radius:10px;display:grid;place-items:center;color:#fff;font-weight:700;font-size:13px;letter-spacing:.2px}
.km-title{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}.km-title b{font-size:15px;overflow-wrap:anywhere}
.km-chip{align-self:flex-start;border-radius:999px;padding:1px 9px;font-size:12px;background:var(--chip);color:var(--dim)}.km-chip.on{background:var(--ok-bg);color:var(--ok-ink)}
.km-cur{font-size:13px;font-weight:650;color:var(--ok-ink);background:var(--ok-bg);border-radius:8px;padding:7px 12px;white-space:nowrap}
.km-keys{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:6px}
.km-keys li{display:flex;align-items:center;gap:10px;min-width:0;padding:8px 10px;border-radius:var(--radius-sm);background:var(--sunk);border:1px solid var(--line2)}
.km-mask{flex:1;min-width:0;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px;letter-spacing:.5px}
.km-src{font-size:12px;color:var(--dim)}
.km-keys .cbtn{padding:6px 11px}
.km-empty{border:1px dashed var(--line);border-radius:var(--radius);padding:18px;text-align:center;display:flex;flex-direction:column;gap:4px;color:var(--dim)}.km-empty b{color:var(--txt)}
.km-pick{border:1px solid var(--acc);border-radius:var(--radius);background:var(--panel);padding:14px;display:flex;flex-direction:column;gap:10px}
@media(max-width:560px){.km-head{flex-wrap:wrap}.km-head .km-act{width:100%}.km-head .km-act .cbtn,.km-cur{display:block;width:100%;text-align:center}.km-keys li{flex-wrap:wrap}.km-mask{flex-basis:100%}}
.badge{display:inline-block;border-radius:999px;padding:2px 9px;font-size:12px;background:var(--chip);color:var(--txt)}
.badge.ok{background:var(--ok-bg);color:var(--ok-ink)}.badge.bad{background:var(--bad-bg);color:var(--bad-ink)}.badge.warn{background:var(--warn-bg);color:var(--warn-ink)}
.plat{display:inline-block;min-width:34px;text-align:center;border-radius:6px;padding:1px 6px;font-size:11px;font-weight:700;color:#fff;background:var(--muted-fill)}
.plat.twitch{background:#7a4be0}.plat.youtube{background:#d33}.plat.kick{background:#2fa84f}
.stt{width:100%;border-collapse:collapse;font-size:13px}
.stt th{text-align:left;color:var(--dim);font-weight:500;font-size:12px;padding:4px 6px;border-bottom:1px solid var(--line)}
.stt td{padding:6px;border-bottom:1px solid var(--line2);vertical-align:middle}
.stt input[type=text],.stt input[type=number],.stt select{background:var(--field);color:var(--txt);border:1px solid var(--line);border-radius:var(--radius-sm);padding:5px 6px;font:inherit;width:100%;min-width:0}
.stt td.u{max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.stt tr.dirty{background:var(--sel)}.stt tr.off td{opacity:.55}.stt tr.off td:last-child{opacity:1}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--muted-fill);margin-right:6px}.dot.on{background:var(--ok);box-shadow:0 0 6px var(--ok)}
.live-t{color:var(--dim);font-size:12px;display:block;max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.job{border:1px solid var(--line);border-radius:10px;padding:10px;display:flex;flex-direction:column;gap:6px;background:var(--sunk)}
.bar{height:8px;background:var(--chip);border-radius:6px;overflow:hidden}.bar>i{display:block;height:100%;background:var(--acc);transition:width .4s}
.job .top{display:flex;gap:8px;align-items:center;flex-wrap:wrap;justify-content:space-between}
.job .u{color:var(--dim);font-size:12px;word-break:break-all}
.pbk{font-size:12px;color:var(--dim)}
.tr-head{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.tr-head .sp{flex:1}
.tr-card{border:1px solid var(--line);border-radius:10px;padding:10px 12px;background:var(--sunk);display:flex;flex-direction:column;gap:8px}
.tr-card h4{margin:0;font-size:13px;color:var(--dim);font-weight:600}
.tr-card ul{margin:0;padding-left:18px;font-size:13px;display:flex;flex-direction:column;gap:3px}
.tr-diff{font-family:ui-monospace,Menlo,monospace;font-size:12px;border:1px solid var(--line);border-radius:8px;max-height:340px;overflow:auto;background:var(--field)}
.tr-diff div{padding:1px 8px;white-space:pre-wrap;word-break:break-word}
.tr-diff .add{background:var(--ok-bg);color:var(--ok-ink)}.tr-diff .del{background:var(--bad-bg);color:var(--bad-ink)}
.tr-thumb{width:54px;height:96px;object-fit:cover;border-radius:6px;background:var(--chip);display:block}
.stt td.tt{max-width:340px}.stt td.tt a{color:var(--txt)}
.stt td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.stt tr.best{background:var(--ok-bg)}
.tr-rise{display:flex;gap:10px;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line2);padding:6px 0;font-size:13px}
.tr-watch{max-height:260px;overflow:auto;display:flex;flex-direction:column;gap:2px;font-size:13px}
.tr-watch>div{display:flex;gap:8px;align-items:center;padding:3px 0;border-bottom:1px solid var(--line2)}
.tr-watch .n{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tr-cm td{background:var(--field);font-size:12px}.tr-cm ul{margin:0;padding-left:18px}.tr-cmb{border:0;background:none;color:var(--acc);cursor:pointer;font-size:12px;padding:0}
.tr-x{border:0;background:none;color:var(--dim);cursor:pointer;font-size:15px;padding:0 6px}.tr-x:hover{color:var(--bad)}
.ac-card{border:1px solid var(--line);border-radius:var(--radius-lg,14px);background:var(--sunk);padding:12px;display:flex;flex-direction:column;gap:10px}
.ac-top{display:flex;gap:8px 10px;align-items:center;flex-wrap:wrap}
.ac-top .nm{font-weight:650;font-size:15px}.ac-top .sp{flex:1}
.ac-row{display:flex;gap:8px 14px;align-items:center;flex-wrap:wrap;font-size:13px}
.ac-q{margin:0;padding-left:18px;font-size:12px;color:var(--dim);display:flex;flex-direction:column;gap:2px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.seg button{border:0;background:var(--field);color:var(--dim);padding:6px 14px;font:inherit;font-weight:600;cursor:pointer}
.seg button.on{background:var(--acc);color:var(--acc-ink)}.seg button:disabled{opacity:.6;cursor:default}
.plat.instagram{background:#833ab4}
.ac-set{border-top:1px solid var(--line);padding-top:10px;display:flex;flex-direction:column;gap:12px}
.ac-set h5{margin:0;font-size:13px;color:var(--txt);font-weight:650}
.fmsg{font-size:12px;min-height:0}.fmsg.warn{color:var(--warn)}.fmsg.bad{color:var(--bad)}
.chips{display:flex;flex-wrap:wrap;gap:5px;align-items:center;background:var(--field);border:1px solid var(--line);border-radius:8px;padding:5px 6px}
.chips:focus-within{outline:2px solid var(--acc);border-color:transparent}
.chips .c{background:var(--chip);border-radius:6px;padding:1px 4px 1px 8px;font-size:12px;display:inline-flex;gap:4px;align-items:center}
.chips .c button{border:0;background:none;color:var(--dim);cursor:pointer;padding:0 3px;font-size:13px}.chips .c button:hover{color:var(--bad)}
.chips input{border:0;outline:0;background:none;color:var(--txt);font:inherit;flex:1;min-width:90px;padding:3px}
.inl{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.ac-guide{margin:0;padding-left:20px;font-size:13px;display:flex;flex-direction:column;gap:5px}
.ac-guide li::marker{color:var(--dim)}
.codebox{font-family:ui-monospace,Menlo,monospace;font-size:12px;background:var(--field);border:1px solid var(--line);border-radius:8px;padding:8px 10px;white-space:pre-wrap;word-break:break-all;margin:0;user-select:all}
.conn-row{display:flex;gap:8px 12px;align-items:center;flex-wrap:wrap;padding:6px 0;border-bottom:1px solid var(--line2);font-size:13px}
.found-row{display:flex;gap:10px;align-items:center;justify-content:space-between;padding:5px 0;border-bottom:1px solid var(--line2);font-size:13px}
@media(max-width:700px){
 #cp{padding:10px}
 .stt thead{display:none}
 .stt,.stt tbody,.stt tr,.stt td{display:block;width:100%}
 .stt tr{border:1px solid var(--line);border-radius:10px;padding:8px;margin-bottom:10px;background:var(--sunk)}
 .stt td{border:0;padding:3px 0;display:flex;gap:8px;align-items:center}
 .stt td::before{content:attr(data-l);min-width:76px;color:var(--dim);font-size:12px}
 .stt td.u{max-width:none;white-space:normal;word-break:break-all}
 .stt td[data-l=""]::before{display:none}
}
"""

BUTTON = r"""<button class="hbtn" id="gear" title="Streams, posting, look, sound, AI">Settings</button>"""

HTML = r"""
<section id="cp" aria-label="Settings">
<nav class="cp-nav" id="cp-nav" aria-label="Settings sections">
<a href="#settings/accounts" data-sec="accounts"><b>Accounts</b><small>YouTube and Instagram connections</small></a>
<a href="#settings/streams" data-sec="streams"><b>Streams</b><small>Who to watch and clip</small></a>
<a href="#settings/vod" data-sec="vod"><b>Past streams</b><small>Clip a stream that already happened</small></a>
<a href="#settings/post" data-sec="post"><b>Posting</b><small>Connection status and where the rules live</small></a>
<a href="#settings/look" data-sec="look"><b>Look</b><small>Layouts, captions and clip length</small></a>
<a href="#settings/watermark" data-sec="watermark"><b>Watermark</b><small>Your name on posted clips</small></a>
<a href="#settings/sound" data-sec="sound"><b>Sound and edits</b><small>Loudness, music and experiments</small></a>
<a href="#settings/ai" data-sec="ai"><b>Active AI</b><small>Which AI is used and how clips are picked</small></a>
<a href="#settings/keys" data-sec="keys"><b>API Keys</b><small>Your saved keys and which one is in use</small></a>
<a href="#settings/niches" data-sec="niches"><b>Niches</b><small>What each kind of clipping knows</small></a>
<a href="#settings/trends" data-sec="trends"><b>Trends</b><small>What is winning right now</small></a>
</nav>
<div class="cp-main">
<section class="csec" id="s-accounts" data-sec="accounts" aria-labelledby="h-accounts"><header class="cs-h"><h2 id="h-accounts">Accounts</h2><p class="cs-d">YouTube and Instagram connections<span class="cs-live" id="ac-sum"></span></p></header><div class="cbody">
 <div class="help" id="ac-store"></div>
 <div id="ac-list" style="display:flex;flex-direction:column;gap:12px"></div>
 <div class="tr-card" id="ac-yt"><h4>Add a YouTube channel</h4><div id="ac-yt-body" style="display:flex;flex-direction:column;gap:10px"></div></div>
 <div class="tr-card" id="ac-ig"><h4>Add Instagram accounts</h4><div id="ac-ig-body" style="display:flex;flex-direction:column;gap:10px"></div></div>
 <div class="tr-card" id="ac-old" hidden><h4>Old token files</h4><div id="ac-old-body" style="display:flex;flex-direction:column;gap:8px"></div></div>
 <div class="csave"><button class="cbtn sec" id="ac-diag" type="button">Copy diagnostics</button><span class="help">App, accounts and recent log lines for troubleshooting, with every secret removed.</span><span class="cmsg" id="ac-diag-msg"></span></div>
</div></section>

<section class="csec" id="s-streams" data-sec="streams" aria-labelledby="h-streams"><header class="cs-h"><h2 id="h-streams">Streams</h2><p class="cs-d">Who to watch and clip<span class="cs-live" id="st-sum"></span></p></header><div class="cbody">
 <div class="help" id="st-note"></div>
 <div class="sub"><h3>Add a stream</h3>
 <form id="st-add" class="cgrid" autocomplete="off">
  <div class="fld" style="grid-column:1/-1"><label>Add a stream: paste a Twitch / YouTube (channel link or @handle) / Kick link, or any site streamlink supports</label>
   <input type="text" id="sa-url" placeholder="https://www.twitch.tv/name  or  @handle" inputmode="url" autocapitalize="off" spellcheck="false"></div>
  <div class="fld"><label>Name (optional)</label><input type="text" id="sa-name" maxlength="60" placeholder="used in titles"></div>
  <div class="fld"><label>Language</label><select id="sa-lang"><option value="en">English (en)</option><option value="hi">Hindi / Hinglish (hi)</option><option value="other">Other...</option></select>
   <input type="text" id="sa-lang2" maxlength="6" placeholder="code, e.g. es" hidden></div>
  <div class="fld"><label>Niche</label><select id="sa-niche" class="nichesel"><option value="">Auto (by category)</option></select></div>
  <div class="fld"><label>Chat floor per 5 s (optional)</label><input type="number" id="sa-min" min="1" max="1000" placeholder="default"></div>
  <div class="fld"><span class="lab">&nbsp;</span><label class="chk"><input type="checkbox" id="sa-star"> Star streamer</label></div>
  <div class="csave" style="grid-column:1/-1"><button type="submit" id="sa-btn">Add stream</button><span class="cmsg" id="sa-msg"></span></div>
 </form>
 </div>
 <div class="sub"><h3>Your streams</h3>
 <input class="cp-in" id="st-filter" type="search" placeholder="Filter streams..." aria-label="Filter streams">
 <div style="overflow-x:auto"><table class="stt" id="st-tbl"><thead><tr><th>Name</th><th>Site</th><th>Link</th><th>Lang</th><th>Niche</th><th>Star</th><th>Floor</th><th>On</th><th>Live</th><th></th></tr></thead><tbody id="st-body"></tbody></table></div>
 </div>
</div></section>

<section class="csec" id="s-vod" data-sec="vod" aria-labelledby="h-vod"><header class="cs-h"><h2 id="h-vod">Past streams</h2><p class="cs-d">Clip a stream that already happened</p></header><div class="cbody">
 <div class="help" id="vod-na" hidden>Past-stream clipping not installed yet.</div>
 <div class="sub"><h3>Clip a past stream</h3>
 <form id="vod-form" class="cgrid" autocomplete="off">
  <div class="fld" style="grid-column:1/-1"><label>YouTube video, Twitch VOD or Kick video link</label><input type="text" id="v-url" inputmode="url" autocapitalize="off" spellcheck="false" placeholder="https://www.youtube.com/watch?v=..."></div>
  <div class="fld"><label>Streamer name (optional)</label><input type="text" id="v-name" maxlength="60"></div>
  <div class="fld"><label>Language</label><select id="v-lang"><option value="en">English (en)</option><option value="hi">Hindi / Hinglish (hi)</option><option value="other">Other...</option></select><input type="text" id="v-lang2" maxlength="6" placeholder="code" hidden></div>
  <div class="fld"><label>Niche</label><select id="v-niche" class="nichesel"><option value="">Auto (source, then category)</option></select></div>
  <div class="fld"><label>Start (hh:mm:ss, optional)</label><input type="text" id="v-start" placeholder="00:00:00" inputmode="numeric"></div>
  <div class="fld"><label>End (hh:mm:ss, optional)</label><input type="text" id="v-end" placeholder="end of video" inputmode="numeric"></div>
  <div class="fld"><label>Max clips</label><input type="number" id="v-max" min="1" max="50" value="10"></div>
  <div class="csave" style="grid-column:1/-1"><button type="submit" id="v-btn">Clip this stream</button><span class="cmsg" id="v-msg"></span></div>
 </form>
 <div class="help">Jobs run inside the clipper (<code>python -m clipper start</code>). If it is not running they wait in the queue until it starts.</div>
 </div>
 <div class="sub"><h3>Jobs</h3><div id="vod-jobs" style="display:flex;flex-direction:column;gap:8px"></div></div>
</div></section>

<section class="csec" id="s-post" data-sec="post" aria-labelledby="h-post"><header class="cs-h"><h2 id="h-post">Posting</h2><p class="cs-d">Connection status and where the rules live</p></header><div class="cbody">
 <div class="sub"><h3>Clipper status</h3><div id="conn" style="display:flex;gap:8px;flex-wrap:wrap"></div></div>
 <div class="sub"><h3>Per account rules</h3><div>Posting is set per account in <a href="#settings/accounts" id="p-link">Accounts</a>: mode (Manual or Auto), daily limits, quiet hours and which clips each account takes.</div></div>
</div></section>

<section class="csec" id="s-look" data-sec="look" aria-labelledby="h-look"><header class="cs-h"><h2 id="h-look">Look</h2><p class="cs-d">Layouts, captions and clip length</p></header><div class="cbody">
 <div class="sub"><h3>Layout mix</h3>
 <div class="cgrid">
  <div class="fld"><span class="lab">Weights, shown as a share</span>
   <div class="rng"><span style="min-width:70px">Stack</span><input type="range" id="l-stack" min="0" max="100" step="5"><output id="o-stack"></output></div>
   <div class="rng"><span style="min-width:70px">Headline</span><input type="range" id="l-headline" min="0" max="100" step="5"><output id="o-headline"></output></div>
   <div class="rng"><span style="min-width:70px">Meme</span><input type="range" id="l-meme" min="0" max="100" step="5"><output id="o-meme"></output></div>
   <div class="help">Stack: facecam on top, gameplay below. Headline: black canvas with the headline above the clip. Meme: meme-style captions (used when the AI writes meme lines).</div></div>
  </div></div>
 <div class="sub"><h3>Captions</h3><div class="cgrid">
  <div class="fld"><label>Captions</label><select id="l-caps"><option value="reactions">Reactions (short beat captions)</option><option value="transcript">Transcript (word by word)</option></select>
   <label class="chk" style="margin-top:8px"><input type="checkbox" id="l-prem"> Premise line on the stack layout</label></div>
  </div></div>
 <div class="sub"><h3>Headline layout tag</h3><div class="cgrid">
  <div class="fld"><label>Tag text on the headline layout (empty = none)</label><input type="text" id="l-wm" maxlength="40" placeholder="@handle"></div>
  </div></div>
 <div class="sub"><h3>Clip length</h3><div class="cgrid">
  <div class="fld"><label>Minimum clip seconds</label><input type="number" id="l-min" min="3" max="60"></div>
  <div class="fld"><label>Maximum clip seconds</label><input type="number" id="l-max" min="10" max="180"></div>
 </div></div>
 <div class="csave"><button data-save="look">Save</button><span class="cmsg" id="m-look"></span></div>
</div></section>

<section class="csec" id="s-watermark" data-sec="watermark" aria-labelledby="h-watermark"><header class="cs-h"><h2 id="h-watermark">Watermark</h2><p class="cs-d">Your name on posted clips</p></header><div class="cbody">
 <div class="sub"><h3>Look</h3>
  <div class="wm-grid">
   <div class="wm-ctl">
    <label class="sw"><input type="checkbox" id="wm-on" role="switch"><span class="sw-t"></span><span>Put a watermark on posted clips</span></label>
    <div class="fld"><span class="lab" id="wm-st-l">Style</span>
     <div class="seg" role="radiogroup" aria-labelledby="wm-st-l" id="wm-style"><button type="button" role="radio" data-v="drift">Drifting, recommended</button><button type="button" role="radio" data-v="center">Center</button><button type="button" role="radio" data-v="low">Lower middle</button></div></div>
    <div class="fld"><label for="wm-op">Opacity</label><div class="rng"><input type="range" id="wm-op" min="0.1" max="0.6" step="0.05"><output id="o-wm-op" for="wm-op"></output></div></div>
    <div class="fld"><span class="lab" id="wm-sz-l">Size</span>
     <div class="seg" role="radiogroup" aria-labelledby="wm-sz-l" id="wm-size"><button type="button" role="radio" data-v="small">Small</button><button type="button" role="radio" data-v="medium">Medium</button><button type="button" role="radio" data-v="large">Large</button></div></div>
   </div>
   <div class="wm-prevw"><div class="wm-prev" id="wm-prev" data-style="drift" data-size="medium" aria-hidden="true"><span class="wm-t" id="wm-pt">@yourchannel</span><span class="wm-off">Watermark off</span></div><span class="help">Preview</span></div>
  </div>
  <div class="help">Applied when a clip is posted, so each account gets its own name. Your saved clips stay clean.</div>
 </div>
 <div class="sub"><h3>Text per platform</h3>
  <div class="help">Your page names are often different on each platform. Set them here once; every account on that platform uses it.</div>
  <div class="cgrid">
   <div class="fld"><label for="wm-yt"><span class="plat youtube">YouTube</span> text</label><input type="text" id="wm-yt" maxlength="40" placeholder="@yourchannel" autocapitalize="off" spellcheck="false"></div>
   <div class="fld"><label for="wm-ig"><span class="plat instagram">Instagram</span> text</label><input type="text" id="wm-ig" maxlength="40" placeholder="@yourpage" autocapitalize="off" spellcheck="false"></div>
   <div class="fld"><label for="wm-text">Default text</label><input type="text" id="wm-text" maxlength="40" placeholder="@yourname" autocapitalize="off" spellcheck="false">
    <div class="help">Used on downloads, and on accounts with no handle.</div></div>
  </div>
  <div class="help">Empty platform text means each account shows its own handle. An account can still override all of this in Accounts.</div>
 </div>
 <div class="sub"><h3>What each account will show</h3>
  <div class="wm-acs" id="wm-acs"><div class="help">Loading accounts…</div></div>
 </div>
 <div class="csave"><button data-save="watermark">Save</button><span class="cmsg" id="m-watermark"></span></div>
</div></section>

<section class="csec" id="s-sound" data-sec="sound" aria-labelledby="h-sound"><header class="cs-h"><h2 id="h-sound">Sound and edits</h2><p class="cs-d">Loudness, music and experiments</p></header><div class="cbody">
 <div class="sub"><h3>Audio</h3><div class="cgrid">
  <div class="fld"><span class="lab">Loudness</span><label class="chk"><input type="checkbox" id="a-on"> Audio edits on</label><label class="chk"><input type="checkbox" id="a-ln"> Normalise loudness (about -14 LUFS)</label></div>
  </div></div>
 <div class="sub"><h3>Experiments</h3><div class="cgrid">
  <div class="fld"><label>Experiment share: clips that get a test treatment</label><div class="rng"><input type="range" id="a-exp" min="0" max="50" step="5"><output id="o-exp"></output></div></div>
  </div></div>
 <div class="sub"><h3>Music</h3><div class="cgrid">
  <div class="fld"><label>Music bed level (dB under the stream audio)</label><div class="rng"><input type="range" id="a-db" min="-30" max="0" step="1"><output id="o-db"></output></div></div>
  <div class="fld"><span class="lab">Music tracks found in assets/music</span><div id="a-music" class="help"></div></div>
 </div></div>
 <div class="csave"><button data-save="sound">Save</button><span class="cmsg" id="m-sound"></span></div>
</div></section>

<section class="csec" id="s-ai" data-sec="ai" aria-labelledby="h-ai"><header class="cs-h"><h2 id="h-ai">Active AI</h2><p class="cs-d">Which AI service is used, how clips are picked, and No-AI mode</p></header><div class="cbody">
 <div class="sub"><h3>Mode</h3>
  <div class="fld"><label class="chk"><input type="checkbox" id="ai-noai"> <strong>No-AI Mode</strong> — disable all AI calls and use local senses, Whisper captions, MediaPipe facecam, and heuristic clip picking (clips are held for review)</label></div>
  <div class="csave"><button data-save="aimode">Save</button><span class="cmsg" id="m-aimode"></span></div>
 </div>
 <div class="sub" id="ai-conn"><h3>Active AI</h3>
  <div class="ai-now" id="ai-state" aria-live="polite">Checking...</div>
  <div class="fld"><label for="ai-backend">AI service to use</label>
   <select id="ai-backend">
    <option value="auto">Choose automatically</option>
    <option value="api">Anthropic (Claude)</option>
    <option value="groq">Groq</option>
    <option value="gemini">Google Gemini</option>
    <option value="opencode">OpenCode Go</option>
    <option value="ollama">Ollama (on this computer)</option>
    <option value="custom">Custom service</option>
    <option value="cli">Claude Code (on this computer)</option>
   </select>
   <div class="help" id="ai-be-help"></div></div>
  <div id="ai-anth-box">
   <div class="fld"><label for="ai-model">Anthropic model</label><select id="ai-model"><option value="claude-opus-5-5">Opus 5.5 (recommended)</option><option value="claude-sonnet-5-5">Sonnet 5.5</option><option value="claude-haiku-5-5">Haiku 5.5</option></select></div>
  </div>
  <div id="ai-oai-box" hidden>
   <div class="fld" id="ai-oai-url-row"><label for="ai-oai-url">Web address of the service</label><input type="text" id="ai-oai-url" class="cp-in" placeholder="https://api.example.com/v1" spellcheck="false"><div class="help" id="ai-oai-url-help"></div></div>
   <details id="ai-model-adv"><summary><strong id="ai-model-sum">Model</strong> <span class="help">(change)</span></summary>
    <div class="csave" style="margin:10px 0"><button type="button" class="cbtn sec" id="ai-discover">Find models</button><span class="cmsg" id="ai-dmsg"></span></div>
    <div class="cgrid">
     <div class="fld"><label for="ai-oai-model">Model for picking clips</label><select id="ai-oai-model"></select></div>
     <div class="fld"><label for="ai-oai-vis">Model for looking at pictures (optional)</label><select id="ai-oai-vis"></select></div>
    </div>
    <div class="fld" style="margin-top:10px"><label class="chk"><input type="checkbox" id="ai-frames"> Let the AI look at video frames (needs a model that can see pictures)</label></div>
   </details>
  </div>
  <div class="csave"><button data-save="aiconn">Save</button><button type="button" class="cbtn sec" id="ai-test">Test AI</button><span class="cmsg" id="m-aiconn"></span><span class="cmsg" id="ai-tmsg" role="status" aria-live="polite"></span></div>
  <div class="help">Test AI checks only the service shown above, after you press Save. Your keys are in API Keys.</div>
 </div>
 <div class="sub" id="ai-pick-sub"><h3>Picking clips</h3><div class="cgrid">
  <div class="fld"><span class="lab">Launch mode</span><label class="chk"><input type="checkbox" id="i-launch"> First looks of a new game count as postable</label></div>
  <div class="fld"><label>Minimum score (below this a clip is stored as rejected)</label><input type="number" id="i-min" min="0" max="10" step="0.5"></div>
 </div>
 <div class="csave"><button data-save="ai">Save</button><span class="cmsg" id="m-ai"></span></div></div>
 <div class="sub"><h3>Playbook</h3>
 <div class="fld"><label>Playbook of the default niche (data/playbooks/&lt;niche&gt;.md): what is working right now, fed into every AI decision for that niche (only the first ~3500 characters are used)</label><textarea id="pb-text" rows="16" spellcheck="false" style="font-family:ui-monospace,Menlo,monospace;font-size:13px"></textarea></div>
 <div class="csave"><button id="pb-save">Save playbook</button><span class="cmsg" id="pb-msg"></span><span class="pbk" id="pb-info"></span></div></div>
</div></section>

<section class="csec" id="s-keys" data-sec="keys" aria-labelledby="h-keys"><header class="cs-h"><h2 id="h-keys">API Keys</h2><p class="cs-d">Your saved keys, and which AI service is in use</p></header><div class="cbody">
 <div class="ai-now" id="km-now" aria-live="polite">Loading...</div>
 <div class="km-bar"><button type="button" class="cbtn" id="km-add">+ Add API key</button></div>
 <form id="km-form" class="km-form" hidden autocomplete="off">
  <h3>Add an API key</h3>
  <div class="fld"><label for="km-svc">Which service is it for?</label><select id="km-svc"></select></div>
  <div class="fld" id="km-url-row" hidden><label for="km-url">Web address of the service</label><input type="text" id="km-url" class="cp-in" spellcheck="false"><div class="help" id="km-url-help"></div></div>
  <div class="fld"><label for="km-key" id="km-key-l">API key</label><input type="password" id="km-key" class="cp-in" autocomplete="new-password" autocapitalize="off" spellcheck="false" data-lpignore="true"><div class="help" id="km-where"></div></div>
  <div class="csave"><button type="submit" class="cbtn" id="km-save">Save key</button><button type="button" class="cbtn sec" id="km-cancel">Cancel</button><span class="cmsg" id="km-fmsg" role="status" aria-live="polite"></span></div>
  <div class="help">Your key goes into your Keychain (or the restricted secrets folder) and is never shown again, only its last four characters. Usage is billed by the service to your key.</div>
 </form>
 <div class="km-pick" id="km-pick" hidden>
  <h3 id="km-pick-h">Choose a model</h3>
  <div class="help">This service has no recommended model yet. Press “Find models” and choose one, or type its name.</div>
  <div class="csave"><button type="button" class="cbtn sec" id="km-find">Find models</button><span class="cmsg" id="km-pmsg" role="status"></span></div>
  <div class="fld"><select id="km-pick-sel"><option value="">Press “Find models” first</option></select></div>
  <div class="fld"><input type="text" id="km-pick-txt" class="cp-in" placeholder="or type the model name" spellcheck="false"></div>
  <div class="csave"><button type="button" class="cbtn" id="km-pick-go">Use this model</button><button type="button" class="cbtn sec" id="km-pick-cancel">Cancel</button></div>
 </div>
 <div class="km-list" id="km-list" aria-live="polite"></div>
 <div class="cmsg" id="km-msg" role="status" aria-live="polite"></div>
 <div class="sub"><h3>If a key stops working</h3>
  <div class="help">If you saved more than one key for a service, the others are tried automatically.</div>
  <label class="chk"><input type="checkbox" id="km-failover"> Also try my other services as a backup</label>
  <div class="help" id="km-fo-help"></div>
 </div>
</div></section>
<section class="csec" id="s-niches" data-sec="niches" aria-labelledby="h-niches"><header class="cs-h"><h2 id="h-niches">Niches</h2><p class="cs-d">What each kind of clipping knows<span class="cs-live" id="n-sum"></span></p></header><div class="cbody">
 <div class="sub"><h3>Default niche</h3>
 <div class="cgrid"><div class="fld"><label>Default niche (used when a stream or job picks none and its category matches no pack)</label><select id="n-def"></select></div></div>
 <div class="csave"><button data-save="niche" type="button">Save</button><span class="cmsg" id="m-niche"></span></div></div>
 <div class="sub"><h3>Niche packs</h3>
 <div class="help">A niche pack holds the AI examples and themes, title keyword and hashtags, caption rules, starter playbook and research queries for one kind of clipping. Pick a niche per stream in Streams, or per past stream. Built-in packs live in <code>niches/</code>; your own go in <code>data/niches/&lt;id&gt;/pack.toml</code> (same id = yours wins).</div>
 <div id="n-list" style="display:flex;flex-direction:column;gap:8px"></div></div>
</div></section>

<section class="csec" id="s-trends" data-sec="trends" aria-labelledby="h-trends"><header class="cs-h"><h2 id="h-trends">Trends</h2><p class="cs-d">What is winning right now<span class="cs-live" id="tr-sum"></span></p></header><div class="cbody">
 <div class="sub"><h3>Daily update</h3>
 <div class="tr-head">
  <span id="tr-when" class="help">Not loaded yet</span><span class="badge" id="tr-pill">...</span>
  <span class="sp"></span>
  <label class="chk"><input type="checkbox" id="tr-on"> On</label>
  <select id="tr-mode" class="cp-in" style="width:auto" title="Auto writes playbook.md after backing it up; Review waits for your OK"><option value="auto">Auto</option><option value="review">Review</option></select>
  <input type="time" id="tr-at" class="cp-in" style="width:auto" title="Daily run time (the clipper must be running)">
  <button class="cbtn" id="tr-run">Run now</button>
 </div>
 <div class="help" id="tr-next"></div>
 <div class="cmsg" id="tr-msg"></div></div>
 <div class="tr-card" id="tr-research"><h4>Research budget and searches</h4>
  <div class="bar" title="YouTube Data API units used today"><i id="tr-qbar" style="width:0"></i></div>
  <div class="help" id="tr-qtxt"></div>
  <div class="cgrid">
   <div class="fld"><label>Daily budget (API units; the free quota is 10,000)</label><input type="number" id="tr-budget" min="200" max="9500" step="100"></div>
   <div class="fld"><label>Search planner</label><select id="tr-planner"><option value="ai">AI writes today's searches</option><option value="seeds">Seeds only (no AI)</option></select></div>
   <div class="fld"><label>Searches per niche per day</label><input type="number" id="tr-maxq" min="4" max="30" step="1"></div>
  </div>
  <div class="help" id="tr-queries"></div>
  <div class="fld" id="tr-nichebox" hidden style="max-width:260px"><label>Niche shown below</label><select id="tr-niche"></select></div>
 </div>
 <div class="tr-card" id="tr-changes"></div>
 <div class="tr-card" id="tr-prop" hidden></div>
 <div class="tr-card"><h4>Winning right now</h4><div style="overflow-x:auto"><table class="stt" id="tr-win"><thead><tr><th></th><th>Short</th><th>Views</th><th>Outlier</th><th>Views/h</th><th>Length</th><th>Age</th><th>Channel</th></tr></thead><tbody></tbody></table></div><div><button class="cbtn sec" id="tr-more" hidden></button></div></div>
 <div class="tr-card"><h4>Our channel</h4><div style="overflow-x:auto"><table class="stt" id="tr-own"><thead><tr><th>Short</th><th>Views</th><th>Age</th><th>What we chose</th></tr></thead><tbody></tbody></table></div></div>
 <div class="tr-card"><h4>Hot sources to clip</h4><div class="help">Long videos and streams on the topic blowing up this week, fastest first. "Clip this" sends one to the clipper as a past-stream job.</div><div style="overflow-x:auto"><table class="stt" id="tr-hot"><thead><tr><th>Video</th><th>Views</th><th>Views/h</th><th>Length</th><th>Age</th><th>Channel</th><th></th></tr></thead><tbody></tbody></table></div></div>
 <div class="tr-card"><h4>Rising creators</h4><div class="help">Small channels (under 100K subscribers) with a Short at 5x or more of their usual views.</div><div id="tr-creators"></div></div>
 <div class="tr-card"><h4>Our Instagram</h4><div class="cmsg warn" id="tr-ighint"></div><div style="overflow-x:auto"><table class="stt" id="tr-ig-tbl"><thead><tr><th>Post</th><th>Likes</th><th>Comments</th><th>Views</th><th>Reach</th><th>Shares</th><th>Saves</th><th>Avg watch</th><th>What we chose</th></tr></thead><tbody></tbody></table></div></div>
 <div class="tr-card"><h4>Rising streamers</h4><div id="tr-rise"></div><div class="help">Only add streamers whose clipping program you've joined or who allow clips.</div></div>
 <div class="tr-card"><h4>Sources</h4>
  <div class="help" id="tr-src"></div>
  <details><summary class="help" style="cursor:pointer" id="tr-wsum">Watchlist</summary><div class="tr-watch" id="tr-wlist"></div></details>
  <form id="tr-wform" class="csave" autocomplete="off"><input type="text" id="tr-wadd" class="cp-in" style="flex:1;min-width:220px" placeholder="@handle, channel link, or a Short link" autocapitalize="off" spellcheck="false"><button type="submit" class="cbtn" id="tr-wbtn">Add channel</button></form>
  <div class="help" id="tr-api"></div>
  <details id="tr-keyhelp"><summary class="help" style="cursor:pointer">How to get a YouTube API key (free, 2 minutes)</summary>
   <ol class="ac-guide" style="margin-top:6px"><li>Create the key in a <b>SEPARATE Google Cloud project</b> (not the one you upload with), so research never uses your upload quota.</li>
   <li>APIs &amp; Services &gt; Library: enable <b>YouTube Data API v3</b>.</li>
   <li>APIs &amp; Services &gt; Credentials &gt; Create credentials &gt; <b>API key</b>.</li>
   <li>Edit the key and restrict it: API restrictions &gt; YouTube Data API v3 only.</li>
   <li>Paste it in the box below. It is stored in your Keychain and never shown again.</li></ol></details>
  <form id="tr-kform" class="csave" autocomplete="off"><input type="password" id="tr-key" class="cp-in" style="flex:1;min-width:220px" placeholder="Paste API key (AIza...)" autocomplete="new-password" autocapitalize="off" spellcheck="false" data-lpignore="true"><button type="submit" class="cbtn" id="tr-kbtn">Save key</button><button type="button" class="cbtn dng" id="tr-krm" hidden>Remove key</button></form>
  <div class="cmsg" id="tr-kmsg"></div>
  <div class="help" id="tr-ig"></div>
 </div>
</div></section>
</div>
</section>
"""

JS = r"""
(()=>{
const $=s=>document.querySelector(s), esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const j=async(p,o)=>{const r=await fetch(p,o);let d={};try{d=await r.json()}catch(e){}if(!r.ok||d.ok===false)throw new Error(d.error||("HTTP "+r.status));return d};
const post=(p,b)=>j(p,{method:"POST",headers:{"X-Review":"1","Content-Type":"application/json"},body:JSON.stringify(b||{})});
const msg=(id,t,k)=>{const e=$(id);if(e){e.textContent=t||"";e.className="cmsg "+(k||"")}};
let S=null,AC=null,AI=null,aiBackend="auto",streams=[],watcher={},vodTimer=null,liveTimer=null,opened=false,vodOk=true,pbText="";
const val=(id)=>$(id).value, num=(id)=>{const v=val(id).trim();return v===""?null:Number(v)};

function show(on){document.body.classList.toggle("cp",on);$("#gear").classList.toggle("on",on);
 if(on){if(!opened){opened=true}loadAll();startTimers()}else{stopTimers()}}
function stopTimers(){clearTimeout(trTimer);clearTimeout(vodTimer);clearInterval(liveTimer);vodTimer=liveTimer=null}
function startTimers(){stopTimers();liveTimer=setInterval(()=>{if(!document.body.classList.contains("cp"))return;loadStreams(true).catch(()=>{});loadAccounts().catch(()=>{})},15000);loadVod()}
$("#gear").onclick=()=>{if(document.body.classList.contains("cp")){history.replaceState(null,"","#"+(typeof cur!=="undefined"?cur:"pending"));show(false)}else{location.hash="settings/"+curSec}};
const SECS=["accounts","streams","vod","post","look","watermark","sound","ai","keys","niches","trends"],SEC_ALIAS={past:"vod","past-streams":"vod",posting:"post",sound_and_edits:"sound",edits:"sound","api-keys":"keys",apikeys:"keys"};
let curSec="accounts";
function selectSec(id){if(!SECS.includes(id))id="accounts";curSec=id;
 document.querySelectorAll("#cp .csec").forEach(x=>x.classList.toggle("on",x.dataset.sec===id));
 document.querySelectorAll("#cp-nav a").forEach(a=>{const on=a.dataset.sec===id;a.classList.toggle("on",on);if(on)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")});
 const a=document.querySelector("#cp-nav a.on"),n=$("#cp-nav");
 if(a&&n&&n.scrollWidth>n.clientWidth&&getComputedStyle(n).flexDirection==="row")n.scrollLeft=a.offsetLeft-(n.clientWidth-a.offsetWidth)/2;
 return id}
function route(){const h=location.hash;
 if(h==="#accounts"||h.startsWith("#accounts?")){const q=new URLSearchParams(h.split("?")[1]||"");
  history.replaceState(null,"","#settings/accounts");
  if(!document.body.classList.contains("cp"))show(true);
  selectSec("accounts");
  loadAccounts().then(()=>{
   if(q.get("connected")){const a=((AC||{}).accounts||[]).find(x=>x.id===q.get("connected"));toast("Connected: "+(a?a.name:q.get("connected")))}
   if(q.get("error"))toast(q.get("error"),true);
   $("#s-accounts").scrollIntoView({behavior:"smooth",block:"start"})}).catch(e=>toast(e.message,true));return}
 const m=/^#settings(?:\/([\w-]+))?\/?$/.exec(h);
 if(!m){show(false);return}
 let id=m[1]||"accounts";id=SEC_ALIAS[id]||id;if(!SECS.includes(id))id="accounts";
 const was=document.body.classList.contains("cp"),prev=curSec;
 if(!was)show(true);
 selectSec(id);
 if(h!=="#settings/"+id)history.replaceState(null,"","#settings/"+id);
 if(was&&id!==prev)window.scrollTo(0,0)}
window.addEventListener("hashchange",route);

async function loadAll(){await loadNiches().catch(e=>toast(e.message,true));await Promise.all([loadAccounts(),loadSettings(),loadAi(),loadStreams(),loadPlaybook(),loadTrends()].map(p=>p.catch(e=>toast(e.message,true))))}

// ---------- settings sections
function mark(id,path){const el=$(id);if(!el)return;const f=el.closest(".fld");if(!f)return;
 let b=f.querySelector(".ovr");const on=(S.from_override||[]).includes(path);
 if(on&&!b){b=document.createElement("span");b.className="ovr help";b.textContent=" (custom)";b.title="Set from the panel, overrides config.toml";(f.querySelector("label,.lab")||f).appendChild(b)}
 if(!on&&b)b.remove()}
function fillSettings(){
 const s=S.settings;
 const L=s.clip.layouts||{};for(const k of ["stack","headline","meme"]){$("#l-"+k).value=L[k]||0}
 $("#l-caps").value=s.captions.mode;$("#l-prem").checked=!!s.clip.premise;$("#l-wm").value=s.clip.watermark||"";$("#l-min").value=s.clip.min_seconds;$("#l-max").value=s.clip.max_seconds;
 $("#a-on").checked=!!s.audio.enabled;$("#a-ln").checked=!!s.audio.loudnorm;$("#a-exp").value=Math.round((s.audio.experiment_share||0)*100);$("#a-db").value=s.audio.music_db;
 $("#i-launch").checked=!!s.ai.launch_mode;$("#i-min").value=s.ai.min_score;
 $("#ai-noai").checked=!s.ai.enabled;$("#ai-frames").checked=s.ai.frames!==false;
 aiBackend=["auto","cli","api","groq","gemini","ollama","opencode","custom"].includes(s.ai.backend)?s.ai.backend:"auto";$("#ai-backend").value=aiBackend;
 {const m=$("#ai-model"),want=s.ai.api_model||"claude-opus-5-5";if(![...m.options].some(o=>o.value===want)){const o=document.createElement("option");o.value=want;o.textContent=want;m.append(o)}m.value=want}
 mark("#ai-model","ai.api_model");mark("#ai-noai","ai.enabled");syncNoAiUi();syncOaiBox();
 if(s.niche){const nd=$("#n-def");if([...nd.options].some(o=>o.value===s.niche.default))nd.value=s.niche.default}
 mark("#n-def","niche.default");
 const m=S.music||{};$("#a-music").textContent=["emotional","hype","chill"].map(k=>k+": "+(m[k]||0)).join("   ")+((m.emotional||0)+(m.hype||0)+(m.chill||0)===0?"   (no tracks: no music is added)":"");
 sliders();fillWatermark();
 [["#l-stack","clip.layouts"],["#l-caps","captions.mode"],["#l-prem","clip.premise"],["#l-wm","clip.watermark"],["#l-min","clip.min_seconds"],["#l-max","clip.max_seconds"],
  ["#a-on","audio.enabled"],["#a-ln","audio.loudnorm"],["#a-exp","audio.experiment_share"],["#a-db","audio.music_db"],["#i-launch","ai.launch_mode"],["#i-min","ai.min_score"]].forEach(([i,p])=>mark(i,p));
 const b=[watcher.running?`<span class="badge ok">clipper running</span>`:`<span class="badge warn">clipper not running</span>`];
 $("#conn").innerHTML=b.join("")}
const WM_DEF={enabled:false,text:"",style:"drift",opacity:0.25,size:"medium"};
let wmStyle="drift",wmSize="medium";
function setSeg(id,v){document.querySelectorAll(id+" button").forEach(b=>{const on=b.dataset.v===v;b.classList.toggle("on",on);b.setAttribute("aria-checked",on?"true":"false");b.tabIndex=on?0:-1})}
function wmPreview(){const p=$("#wm-prev");if(!p)return;p.dataset.style=wmStyle;p.dataset.size=wmSize;p.classList.toggle("off",!$("#wm-on").checked);
 const t=val("#wm-yt").trim()||val("#wm-ig").trim()||val("#wm-text").trim();$("#wm-pt").textContent=t||"@yourchannel";wmAccts();$("#wm-pt").style.opacity=String(Number(val("#wm-op")));
 $("#o-wm-op").textContent=Math.round(Number(val("#wm-op"))*100)+"%";setSeg("#wm-style",wmStyle);setSeg("#wm-size",wmSize)}
function fillWatermark(){const w=Object.assign({},WM_DEF,(S&&S.settings&&S.settings.watermark)||{});
 $("#wm-on").checked=!!w.enabled;$("#wm-text").value=w.text||"";$("#wm-yt").value=w.youtube_text||"";$("#wm-ig").value=w.instagram_text||"";wmStyle=["drift","center","low"].includes(w.style)?w.style:"drift";wmSize=["small","medium","large"].includes(w.size)?w.size:"medium";
 const o=Number(w.opacity);$("#wm-op").value=Number.isFinite(o)?Math.min(0.6,Math.max(0.1,o)):0.25;
 ["#wm-on","#wm-text","#wm-op"].forEach(i=>mark(i,"watermark."+i.slice(4).replace("on","enabled").replace("op","opacity")));mark("#wm-yt","watermark.youtube_text");mark("#wm-ig","watermark.instagram_text");wmPreview()}
["#wm-on","#wm-text","#wm-op","#wm-yt","#wm-ig"].forEach(i=>$(i).addEventListener("input",wmPreview));
function wmEff(a){const w=a.watermark||{};if(w.enabled===false)return null;
 const h=String(a.handle||"").trim(),hd=h&&!h.startsWith("@")?"@"+h:h,pl=a.platform==="youtube"?val("#wm-yt"):a.platform==="instagram"?val("#wm-ig"):"";
 for(const [t,src] of [[w.text,"set on the account"],[pl,"platform text"],[hd,"account handle"],[val("#wm-text"),"default text"],[a.name,"account name"]]){const x=String(t||"").trim().replace(/\s+/g," ");if(x)return [x.slice(0,40),src]}return ["","nothing set"]}
function wmAccts(){const box=$("#wm-acs");if(!box)return;const accs=(typeof AC!=="undefined"&&AC&&AC.accounts)||[];box.replaceChildren();
 if(!accs.length){box.append(el("div",{class:"help",text:"No accounts yet. Add one in Accounts."}));return}
 const on=$("#wm-on").checked;
 for(const a of accs){const e=wmEff(a),row=el("div",{class:"wm-ac"+(e?"":" off")});
  row.append(el("span",{class:"plat "+a.platform,text:a.platform==="youtube"?"YouTube":a.platform==="instagram"?"Instagram":a.platform}),
   el("span",{class:"nm",text:a.name||a.id}),
   el("span",{class:"wt",text:!e?"Watermark off for this account":(e[0]||"(no text)")}),
   el("span",{class:"src",text:!e?"":(on?"":"global switch is off, ")+"from "+e[1]}));
  box.append(row)}}
for(const [id,set] of [["#wm-style",v=>{wmStyle=v}],["#wm-size",v=>{wmSize=v}]]){
 $(id).addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;set(b.dataset.v);wmPreview()});
 $(id).addEventListener("keydown",e=>{if(!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(e.key))return;const bs=[...$(id).querySelectorAll("button")],i=bs.indexOf(document.activeElement);if(i<0)return;e.preventDefault();
  const n=bs[(i+(e.key==="ArrowLeft"||e.key==="ArrowUp"?-1:1)+bs.length)%bs.length];set(n.dataset.v);wmPreview();n.focus()})}
function sliders(){
 const t=["stack","headline","meme"].reduce((a,k)=>a+Number($("#l-"+k).value),0);
 for(const k of ["stack","headline","meme"]){const v=Number($("#l-"+k).value);$("#o-"+k).textContent=t?Math.round(v/t*100)+"%":"0%"}
 $("#o-exp").textContent=$("#a-exp").value+"%";$("#o-db").textContent=$("#a-db").value+" dB"}
["#l-stack","#l-headline","#l-meme","#a-exp","#a-db"].forEach(s=>$(s).addEventListener("input",sliders));
async function loadSettings(){const d=await j("/api/settings");S=d;watcher=d.watcher||{};fillSettings()}
const payloads={
 look:()=>({clip:{layouts:{stack:Number(val("#l-stack")),headline:Number(val("#l-headline")),meme:Number(val("#l-meme"))},premise:$("#l-prem").checked,watermark:val("#l-wm"),min_seconds:num("#l-min"),max_seconds:num("#l-max")},captions:{mode:val("#l-caps")}}),
 sound:()=>({audio:{enabled:$("#a-on").checked,loudnorm:$("#a-ln").checked,experiment_share:Number(val("#a-exp"))/100,music_db:Number(val("#a-db"))}}),
 ai:()=>({ai:{launch_mode:$("#i-launch").checked,min_score:num("#i-min")}}),
 aimode:()=>({ai:{enabled:!$("#ai-noai").checked}}),
 aiconn:()=>{
  const o={backend:aiBackend,frames:$("#ai-frames").checked};
  if(aiBackend==="api"||aiBackend==="auto")o.api_model=val("#ai-model");
  const mem=parkedMemory(aiBackend);
  if(OAI_PROVIDERS.includes(aiBackend)){
   const t=val("#ai-oai-model"),v=val("#ai-oai-vis");
   o.openai_model=t;o.openai_vision_model=v;mem[aiBackend]={text:t,vision:v};
   if(aiBackend==="ollama")o.ollama_url=val("#ai-oai-url").trim()||"http://localhost:11434/v1";
   if(aiBackend==="custom")o.custom_url=val("#ai-oai-url").trim()}
  o.provider_models=JSON.stringify(mem);
  return {ai:o}},
 niche:()=>({niche:{default:val("#n-def")}}),
 watermark:()=>({watermark:{enabled:$("#wm-on").checked,text:val("#wm-text").trim(),youtube_text:val("#wm-yt").trim(),instagram_text:val("#wm-ig").trim(),style:wmStyle,opacity:Math.round(Number(val("#wm-op"))*100)/100,size:wmSize}})};
document.querySelectorAll("#cp button[data-save]").forEach(b=>b.onclick=async()=>{
 const k=b.dataset.save;b.disabled=true;msg("#m-"+k,"Saving...");
 try{const r=await post("/api/settings",payloads[k]());msg("#m-"+k,r.message+((r.notes||[]).length?" ("+r.notes.join("; ")+")":""),r.restart_needed&&r.restart_needed.length?"warn":"ok");await loadSettings();if(k==="niche")await loadNiches();if(k==="aiconn")await loadAi()}
 catch(e){msg("#m-"+k,e.message,"bad")}finally{b.disabled=false}});

// ---------- Active AI (which service is used) and API Keys (the saved keys)
const OAI_PROVIDERS=["groq","gemini","ollama","opencode","custom"];
const OAI_META={
 groq:{label:"Groq",urlEdit:false,url:"https://api.groq.com/openai/v1"},
 gemini:{label:"Google Gemini",urlEdit:false,url:"https://generativelanguage.googleapis.com/v1beta/openai"},
 ollama:{label:"Ollama",urlEdit:true,url:"http://localhost:11434/v1"},
 opencode:{label:"OpenCode Go",urlEdit:false,url:"https://opencode.ai/zen/v1"},
 custom:{label:"Custom service",urlEdit:true,url:""}};
const SVC_NAME={api:"Anthropic (Claude)",cli:"Claude Code",auto:"Choose automatically",groq:"Groq",gemini:"Google Gemini",opencode:"OpenCode Go",ollama:"Ollama (on this computer)",custom:"Custom service"};
const AI_MODELS_CACHE={};
let KM=null,kmPickSvc=null,kmModels=[];
function svcName(b){
 if(b==="custom"&&/api\.openai\.com/.test(((AI&&AI.providers&&AI.providers.custom&&AI.providers.custom.base_url)||"")))return "OpenAI";
 return SVC_NAME[b]||b}
function savedAi(){return (S&&S.settings&&S.settings.ai)||{}}
function modelMemory(){try{const m=JSON.parse(savedAi().provider_models||"{}");return m&&typeof m==="object"?m:{}}catch(e){return {}}}
// The saved model setting belongs to the service in use. Park it under that service before another one takes over,
// so a model name from one company is never sent to another.
function parkedMemory(newBackend){
 const mem=modelMemory(),left=AI&&AI.backend,sa=savedAi();
 if(OAI_PROVIDERS.includes(left)&&left!==newBackend&&(sa.openai_model||sa.openai_vision_model))mem[left]={text:sa.openai_model||"",vision:sa.openai_vision_model||""};
 return mem}
function wantModels(p){
 const sa=savedAi();
 if(AI&&AI.backend===p)return {text:sa.openai_model||"",vision:sa.openai_vision_model||""};
 const m=modelMemory()[p]||{};return {text:m.text||"",vision:m.vision||""}}
function defModel(p){return ((AI&&AI.providers&&AI.providers[p])||{}).default_model||""}

function syncNoAiUi(){
 const off=$("#ai-noai")&&$("#ai-noai").checked;
 [$("#ai-conn"),$("#ai-pick-sub")].forEach(x=>{if(!x)return;x.style.opacity=off?"0.45":"1";x.style.pointerEvents=off?"none":"auto"});
}
$("#ai-noai").addEventListener("change",syncNoAiUi);

function syncModelSummary(){
 const t=$("#ai-oai-model").value,d=defModel(aiBackend);
 $("#ai-model-sum").textContent="Model: "+(t||(d?d+" (recommended)":"not chosen yet"))}
function fillOaiSelects(models){
 const textSel=$("#ai-oai-model"),visSel=$("#ai-oai-vis"),want=wantModels(aiBackend),d=defModel(aiBackend);
 textSel.replaceChildren();visSel.replaceChildren();
 textSel.append(el("option",{value:"",text:d?"Recommended ("+d+")":"Choose a model..."}));
 visSel.append(el("option",{value:"",text:"None (skip pictures)"}));
 const nonVis=(models||[]).filter(m=>!m.vision),vis=(models||[]).filter(m=>m.vision);
 if(nonVis.length){const g=document.createElement("optgroup");g.label="Text models";for(const m of nonVis)g.append(el("option",{value:m.id,text:m.label||m.id}));textSel.append(g)}
 if(vis.length){
  const g1=document.createElement("optgroup"),g2=document.createElement("optgroup");g1.label="Models that can see pictures";g2.label="Models that can see pictures";
  for(const m of vis){g1.append(el("option",{value:m.id,text:m.label||m.id}));g2.append(el("option",{value:m.id,text:m.label||m.id}))}
  textSel.append(g1);visSel.append(g2)}
 if(want.text&&![...textSel.options].some(o=>o.value===want.text))textSel.append(el("option",{value:want.text,text:want.text+" (saved)"}));
 if(want.vision&&![...visSel.options].some(o=>o.value===want.vision))visSel.append(el("option",{value:want.vision,text:want.vision+" (saved)"}));
 textSel.value=want.text;visSel.value=want.vision;
 syncModelSummary()}
$("#ai-oai-model").addEventListener("change",syncModelSummary);
function syncOaiBox(){
 const isOai=OAI_PROVIDERS.includes(aiBackend);
 $("#ai-anth-box").hidden=!(aiBackend==="api"||aiBackend==="auto");$("#ai-oai-box").hidden=!isOai;
 $("#ai-be-help").textContent=aiBackend==="auto"
  ?"The app uses the first service that is ready. To choose one yourself, pick it here."
  :aiBackend==="cli"?"Uses Claude Code on this computer. No key is needed.":"Add or change the keys for this service in API Keys.";
 if(!isOai)return;
 const meta=OAI_META[aiBackend],sa=savedAi();
 $("#ai-oai-url-row").hidden=!meta.urlEdit;
 $("#ai-oai-url").value=aiBackend==="ollama"?(sa.ollama_url||meta.url):aiBackend==="custom"?(sa.custom_url||""):meta.url;
 $("#ai-oai-url-help").textContent=aiBackend==="ollama"?"Leave this as it is unless Ollama runs somewhere else.":"For example http://localhost:8000/v1";
 msg("#ai-dmsg","");
 fillOaiSelects(AI_MODELS_CACHE[aiBackend]||[]);
 if(!wantModels(aiBackend).text&&!defModel(aiBackend))$("#ai-model-adv").open=true}
$("#ai-backend").addEventListener("change",()=>{aiBackend=$("#ai-backend").value;syncOaiBox()});

async function loadAi(){const d=await j("/api/ai");AI=d;renderAi();await loadKeys()}
function renderAi(){
 const d=AI;if(!d)return;
 let t,cls="";
 if(!d.enabled){t="No-AI Mode is on, so no AI service is used.";cls="off"}
 else if(d.backend==="none"){t="No AI service is ready yet. Add a key in API Keys, or choose Claude Code.";cls="warn"}
 else{
  t="In use: "+svcName(d.backend)+(d.model&&d.backend!=="cli"?" · "+d.model:"")+(d.backend_setting==="auto"?" (chosen automatically)":"");
  if(!d.ready){t+=". Not ready yet: it needs a key. Add one in API Keys.";cls="warn"}}
 const box=$("#ai-state");box.textContent=t;box.className="ai-now "+cls;
 const co=$("#ai-backend option[value=custom]");if(co)co.textContent=svcName("custom");   // same name here and in the status line
 syncNoAiUi();syncOaiBox()}

// Has the person changed the Active AI form without saving? Test AI only ever tests what is saved.
function aiDirty(){
 const sa=savedAi();if(!sa.backend)return false;
 if(aiBackend!==sa.backend)return true;
 if((aiBackend==="api"||aiBackend==="auto")&&val("#ai-model")!==(sa.api_model||"claude-opus-5-5"))return true;
 if(OAI_PROVIDERS.includes(aiBackend)){
  if(val("#ai-oai-model")!==(sa.openai_model||""))return true;
  if(val("#ai-oai-vis")!==(sa.openai_vision_model||""))return true;
  if(aiBackend==="ollama"&&val("#ai-oai-url").trim()!==(sa.ollama_url||""))return true;
  if(aiBackend==="custom"&&val("#ai-oai-url").trim()!==(sa.custom_url||""))return true}
 return false}
$("#ai-discover").onclick=async()=>{const b=$("#ai-discover");if(!OAI_PROVIDERS.includes(aiBackend))return;
 b.disabled=true;msg("#ai-dmsg","Looking for models...");
 try{
  const body={provider:aiBackend};
  if(OAI_META[aiBackend].urlEdit)body.base_url=val("#ai-oai-url").trim();
  const r=await post("/api/ai/models",body);
  AI_MODELS_CACHE[aiBackend]=r.models||[];
  fillOaiSelects(AI_MODELS_CACHE[aiBackend]);
  msg("#ai-dmsg","Found "+AI_MODELS_CACHE[aiBackend].length+" models.","ok");
 }catch(err){msg("#ai-dmsg",err.message,"bad")}finally{b.disabled=false}};
$("#ai-test").onclick=async()=>{const b=$("#ai-test");
 if(aiDirty()){msg("#ai-tmsg","You changed something. Press Save first, then Test.","warn");return}
 b.disabled=true;msg("#ai-tmsg","Testing "+svcName(AI&&AI.backend||aiBackend)+"...");
 try{const r=await post("/api/ai/test",{});
  msg("#ai-tmsg",r.message+(r.model?" Model: "+r.model+".":"")+(r.key_tail?" Key ending "+r.key_tail+".":""),"ok")}
 catch(err){msg("#ai-tmsg",err.message,"bad")}finally{b.disabled=false}};

// ---------- API Keys
const KM_COL={anthropic:"#d97757",groq:"#f55036",gemini:"#4285f4",opencode:"#6b7280",ollama:"#3b3b46",custom:"#7c5cff",openai:"#10a37f"};
const KM_MARK={anthropic:"A",groq:"Gq",gemini:"Ge",opencode:"OC",ollama:"Ol",custom:"C",openai:"AI"};
function kmKind(s){return s.name==="OpenAI"?"openai":s.id}
async function loadKeys(){
 try{KM=await j("/api/ai/keys");renderKeys()}
 catch(err){$("#km-list").innerHTML="";msg("#km-msg","Could not load your keys: "+err.message,"bad")}}
function kmCard(s){
 const kind=kmKind(s),mark=KM_MARK[kind]||esc((s.name||"?")[0]);
 const act=s.active
  ?`<span class="km-cur">Currently in use</span>`
  :`<button type="button" class="cbtn" data-km="switch" data-svc="${esc(s.id)}"${s.can_switch?"":" disabled"}>Use this one</button>`;
 const why=!s.active&&!s.can_switch&&s.reason?`<div class="help">${esc(s.reason)}</div>`:"";
 const model=s.model?`<div class="help">Model: ${esc(s.model)}</div>`:(s.needs_model?`<div class="help">No model chosen yet. You will pick one when you press “Use this one”.</div>`:"");
 const keys=s.keys.map(k=>`<li><span class="km-mask">••••••••${esc(k.tail)}</span><span class="km-src">${k.source==="env"?"From your computer’s settings":"Saved"}</span>${
  k.removable?`<button type="button" class="cbtn dng" data-km="remove" data-svc="${esc(s.id)}" data-src="${esc(k.source)}" data-index="${k.index==null?"":k.index}" data-fp="${esc(k.fp||"")}" data-route="${esc(k.route||"")}" data-tail="${esc(k.tail)}">Remove</button>`:`<span class="help">Cannot be removed here</span>`}</li>`).join("")
  ||`<li><span class="km-mask">${s.key_required?"No key saved":"No key needed"}</span></li>`;
 return `<div class="km-card${s.active?" on":""}" data-svc="${esc(s.id)}">
  <div class="km-head"><span class="km-badge" style="background:${KM_COL[kind]||"#6b7280"}" aria-hidden="true">${mark}</span>
   <div class="km-title"><b>${esc(s.name)}</b><span class="km-chip${s.active?" on":""}">${s.active?"In use":"Saved"}</span></div>
   <div class="km-act">${act}</div></div>
  ${model}${why}<ul class="km-keys">${keys}</ul></div>`}
function renderKeys(){
 const d=KM;if(!d)return;
 $("#km-now").textContent=d.active&&d.active!=="none"
  ?"In use right now: "+(d.active_name||svcName(d.active))+(d.via_auto?" (chosen automatically)":"")
  :"No AI service is ready yet. Add a key below to get started.";
 $("#km-list").innerHTML=d.services.length?d.services.slice().sort((x,y)=>(y.active?1:0)-(x.active?1:0)).map(kmCard).join(""):`<div class="km-empty"><b>No keys yet.</b><span>Press “+ Add API key” to add your first one.</span></div>`;
 $("#km-failover").checked=!!d.failover;
 $("#km-fo-help").textContent=d.failover
  ?"Backup is ON. If your service fails, another service you saved a key for may be tried. It would receive the same text and pictures, and may charge you separately."
  :"Backup is OFF. Your requests are only ever sent to "+(d.active_name||"the service in use")+".";
 if(!$("#km-form").hidden)kmFillSvc(true)}

$("#km-list").addEventListener("click",async e=>{
 const b=e.target.closest("button[data-km]");if(!b||b.disabled)return;
 if(b.dataset.km==="switch")return kmSwitch(b.dataset.svc,b);
 if(b.dataset.km==="remove")return kmRemove(b)});
async function kmSwitch(svc,btn){
 if(btn)btn.disabled=true;msg("#km-msg","Switching...");
 try{
  const r=await post("/api/ai/switch",{provider:svc});
  if(!r.switched&&r.needs_model){msg("#km-msg","");kmOpenPick(svc);return}
  msg("#km-msg",r.message,"ok");$("#km-pick").hidden=true;await loadSettings();await loadAi()
 }catch(err){msg("#km-msg",err.message,"bad")}finally{if(btn)btn.disabled=false}}
async function kmRemove(b){
 const s=(KM&&KM.services||[]).find(x=>x.id===b.dataset.svc),name=s?s.name:"this service",tail=b.dataset.tail;
 let q="Remove the key"+(tail?" ending "+tail:"")+" from "+name+"?";
 if(s&&s.active&&s.keys.length===1)q+="\n\nIt is the only key for the service in use, so the AI will stop working until you add another one.";
 else q+="\n\nYou can add it again later.";
 if(!confirm(q))return;
 b.disabled=true;
 try{
  if(b.dataset.src==="pool")await post("/api/keys/pool/"+encodeURIComponent(b.dataset.svc)+"/remove",{index:Number(b.dataset.index),fp:b.dataset.fp});
  else await post("/api/keys/"+encodeURIComponent(b.dataset.route)+"/remove",{});
  msg("#km-msg","Key removed.","ok");await loadAi()
 }catch(err){msg("#km-msg",err.message,"bad");b.disabled=false}}

// Picking a model, for services that have no built-in default
function kmOpenPick(svc){
 kmPickSvc=svc;kmModels=[];
 const s=(KM&&KM.services||[]).find(x=>x.id===svc);
 $("#km-pick-h").textContent="Choose a model for "+(s?s.name:svc);
 $("#km-pick-sel").innerHTML='<option value="">Press “Find models” first</option>';$("#km-pick-txt").value="";msg("#km-pmsg","");
 $("#km-pick").hidden=false;$("#km-pick").scrollIntoView({block:"nearest",behavior:"smooth"})}
$("#km-find").onclick=async()=>{
 if(!kmPickSvc)return;const b=$("#km-find");b.disabled=true;msg("#km-pmsg","Looking for models...");
 try{
  const r=await post("/api/ai/models",{provider:kmPickSvc});kmModels=r.models||[];
  $("#km-pick-sel").innerHTML=kmModels.length?kmModels.map(m=>`<option value="${esc(m.id)}">${esc(m.label||m.id)}</option>`).join(""):'<option value="">No models found</option>';
  msg("#km-pmsg","Found "+kmModels.length+" models.","ok")
 }catch(err){msg("#km-pmsg",err.message,"bad")}finally{b.disabled=false}};
$("#km-pick-cancel").onclick=()=>{$("#km-pick").hidden=true;kmPickSvc=null};
$("#km-pick-go").onclick=async()=>{
 const model=val("#km-pick-txt").trim()||val("#km-pick-sel");
 if(!model){msg("#km-pmsg","Choose or type a model first.","bad");return}
 const found=kmModels.find(m=>m.id===model);
 const b=$("#km-pick-go");b.disabled=true;
 try{
  const r=await post("/api/ai/switch",{provider:kmPickSvc,model,vision_model:found&&found.vision?model:""});
  msg("#km-msg",r.message,"ok");$("#km-pick").hidden=true;kmPickSvc=null;await loadSettings();await loadAi()
 }catch(err){msg("#km-pmsg",err.message,"bad")}finally{b.disabled=false}};

// Adding a key
function kmCat(){return ((KM&&KM.catalog)||[]).find(c=>c.id===$("#km-svc").value)||null}
function kmSvcChange(){
 const c=kmCat();if(!c)return;
 $("#km-where").textContent=c.where;$("#km-key").placeholder=c.ph;
 $("#km-key-l").textContent=c.key_required?"API key":"API key (optional)";
 $("#km-url-row").hidden=!c.needs_url;
 if(c.needs_url){
  const cur=((KM.services||[]).find(s=>s.id===c.provider)||{}).url;
  $("#km-url").value=cur||c.default_url||"";
  $("#km-url-help").textContent=c.provider==="ollama"?"Leave this as it is unless Ollama runs somewhere else.":"For example http://localhost:8000/v1"}
 msg("#km-fmsg","")}
function kmFillSvc(keep){
 const sel=$("#km-svc"),want=keep?sel.value:"";
 sel.innerHTML=((KM&&KM.catalog)||[]).map(c=>`<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("");
 if(want&&[...sel.options].some(o=>o.value===want))sel.value=want;
 if(!keep)kmSvcChange()}
$("#km-svc").addEventListener("change",kmSvcChange);
$("#km-add").onclick=()=>{const f=$("#km-form");f.hidden=!f.hidden;if(!f.hidden){kmFillSvc(false);$("#km-key").value="";$("#km-key").focus()}};
$("#km-cancel").onclick=()=>{$("#km-form").hidden=true;$("#km-key").value="";msg("#km-fmsg","")};
$("#km-form").onsubmit=async e=>{
 e.preventDefault();const c=kmCat();if(!c)return;
 const key=val("#km-key").trim();
 if(c.key_required&&!key){msg("#km-fmsg","Paste the key first.","bad");return}
 let url=null;
 if(c.needs_url){url=val("#km-url").trim();if(!url){msg("#km-fmsg","Type the web address first.","bad");return}}
 else if(c.fixed_url)url=c.fixed_url;
 const cur=((KM.services||[]).find(s=>s.id===c.provider)||{});
 if(url!==null&&c.provider==="custom"&&cur.url&&cur.url!==url&&cur.keys&&cur.keys.length
    &&!confirm("Your Custom service currently points to "+cur.url+".\n\nSaving this will point it to "+url+" instead. Continue?"))return;
 const btn=$("#km-save");btn.disabled=true;msg("#km-fmsg","Saving...");
 try{
  if(key)await post("/api/keys/pool/"+encodeURIComponent(c.provider)+"/add",{value:key});
  if(url!==null&&url!==(cur.url||""))await post("/api/settings",{ai:{[c.provider==="ollama"?"ollama_url":"custom_url"]:url}});
  $("#km-key").value="";$("#km-form").hidden=true;msg("#km-fmsg","");
  await loadSettings();
  if(!key){await kmSwitch(c.provider);return}   // nothing to store (for example Ollama): just start using it
  const wasActive=cur.active&&(!c.fixed_url||cur.url===c.fixed_url);
  await loadAi();
  msg("#km-msg",wasActive?"Key saved. "+c.name+" will now use all of its saved keys.":"Key saved. Press “Use this one” on "+c.name+" to start using it.","ok")
 }catch(err){$("#km-key").value="";msg("#km-fmsg",err.message,"bad")}finally{btn.disabled=false}};
$("#km-failover").onchange=async()=>{
 const on=$("#km-failover").checked;
 try{await post("/api/settings",{ai:{allow_provider_fallback:on}});msg("#km-msg",on?"Backup services are on.":"Backup services are off.","ok");await loadSettings();await loadAi()}
 catch(err){msg("#km-msg",err.message,"bad");$("#km-failover").checked=!on}};

// ---------- streams
const PL={twitch:"Twitch",youtube:"YouTube",kick:"Kick"};
function langSel(v){const o=["en","hi"];if(v&&!o.includes(v))o.push(v);return `<select class="sl">${o.map(x=>`<option value="${esc(x)}"${x===v?" selected":""}>${esc(x)}</option>`).join("")}<option value="__other">other...</option></select>`}
let NICHES=[];
function nicheSel(v){const o=NICHES.map(p=>`<option value="${esc(p.id)}"${p.id===v?" selected":""}>${esc(p.name)}</option>`);
 if(v&&!NICHES.some(p=>p.id===v))o.push(`<option value="${esc(v)}" selected>${esc(v)} (missing)</option>`);
 return `<select class="sx"><option value=""${v?"":" selected"}>Auto</option>${o.join("")}</select>`}
function rowHtml(s){
 const live=s.live===true?`<span class="dot on"></span>live now${s.title||s.game?`<span class="live-t" title="${esc(s.title)}">${esc(s.title||s.game)}</span>`:""}`:(watcher.running&&s.enabled?`<span class="dot"></span>offline`:`<span class="dot"></span><span class="help">${s.enabled?"clipper off":"paused"}</span>`);
 return `<tr data-key="${esc(s.key)}" class="${s.enabled?"":"off"}">
 <td data-l="Name"><input type="text" class="sn" maxlength="60" value="${esc(s.name||"")}" placeholder="${esc(s.handle||"")}"></td>
 <td data-l="Site"><span class="plat ${esc(s.platform)}">${esc(PL[s.platform]||s.platform)}</span></td>
 <td class="u" data-l="Link" title="${esc(s.url)}"><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.url.replace(/^https?:\/\/(www\.)?/,""))}</a></td>
 <td data-l="Lang">${langSel(s.lang||"en")}</td>
 <td data-l="Niche">${nicheSel(s.niche||"")}</td>
 <td data-l="Star"><input type="checkbox" class="ss"${s.star?" checked":""} title="Star streamer"></td>
 <td data-l="Floor"><input type="number" class="sm" min="1" max="1000" value="${s.min_messages??""}" placeholder="default" style="max-width:90px"></td>
 <td data-l="On"><input type="checkbox" class="se"${s.enabled?" checked":""} title="Watch this stream"></td>
 <td data-l="Live">${live}</td>
 <td data-l=""><button class="cbtn" data-a="save" disabled>Save</button> <button class="cbtn dng" data-a="del">Remove</button></td></tr>`}
function renderStreams(){
 const f=($("#st-filter").value||"").toLowerCase().trim();
 const act=document.activeElement;if(act&&act.closest&&act.closest("#st-body"))return;
 const dirty=new Set([...document.querySelectorAll("#st-body tr.dirty")].map(r=>r.dataset.key));
 if(dirty.size&&!window.__force)return;
 const rows=streams.filter(s=>!f||(s.name+" "+s.url+" "+s.key).toLowerCase().includes(f));
 $("#st-body").innerHTML=rows.map(rowHtml).join("")||`<tr><td colspan="10" class="help">No streams${f?" match":""}.</td></tr>`;
 const on=streams.filter(s=>s.enabled).length,live=streams.filter(s=>s.live===true).length;
 $("#st-sum").textContent=`${on} watched of ${streams.length}${watcher.running?`, ${live} live now`:""}`}
async function loadStreams(quiet){const d=await j("/api/streams");streams=d.streams;watcher=d.watcher||watcher;
 $("#st-note").textContent=d.source==="streams.json"?"The stream list is managed here (data/streams.json). Changes apply to the running clipper within about 10 seconds.":"Streams currently come from config.toml. The first change here copies them into data/streams.json, which then takes over.";
 renderStreams()}
$("#st-filter").addEventListener("input",()=>{window.__force=true;renderStreams();window.__force=false});
function langPick(selId,inId){const s=$(selId),i=$(inId);s.onchange=()=>{i.hidden=s.value!=="other";if(!i.hidden)i.focus()}}
langPick("#sa-lang","#sa-lang2");langPick("#v-lang","#v-lang2");
const langVal=(selId,inId)=>{const v=val(selId);return v==="other"?val(inId).trim().toLowerCase():v};
$("#st-add").onsubmit=async e=>{e.preventDefault();const b=$("#sa-btn");b.disabled=true;msg("#sa-msg","Adding...");
 try{const lang=langVal("#sa-lang","#sa-lang2");
  const r=await post("/api/streams",{action:"add",url:val("#sa-url"),name:val("#sa-name"),lang,star:$("#sa-star").checked,min_messages:num("#sa-min"),niche:val("#sa-niche")});
  msg("#sa-msg",r.message,"ok");["#sa-url","#sa-name","#sa-min"].forEach(s=>$(s).value="");$("#sa-star").checked=false;streams=r.streams;watcher=r.watcher||watcher;window.__force=true;renderStreams();window.__force=false}
 catch(err){msg("#sa-msg",err.message,"bad")}finally{b.disabled=false}};
$("#st-body").addEventListener("input",e=>{const tr=e.target.closest("tr");if(!tr)return;tr.classList.add("dirty");tr.querySelector("[data-a=save]").disabled=false});
$("#st-body").addEventListener("change",e=>{if(e.target.classList.contains("sl")&&e.target.value==="__other"){const c=prompt("Language code (for example es):","");const v=(c||"").trim().toLowerCase();
  if(/^[a-z]{2,3}$/.test(v)){e.target.insertAdjacentHTML("afterbegin",`<option value="${esc(v)}">${esc(v)}</option>`);e.target.value=v}else{e.target.value="en"}}
 const tr=e.target.closest("tr");if(tr){tr.classList.add("dirty");tr.querySelector("[data-a=save]").disabled=false}});
$("#st-body").addEventListener("click",async e=>{const b=e.target.closest("button[data-a]");if(!b)return;const tr=b.closest("tr"),key=tr.dataset.key,s=streams.find(x=>x.key===key);
 if(b.dataset.a==="del"){if(!confirm(`Remove ${s?(s.name||s.url):key} from the list? Its recording stops (a clip already being cut still finishes).`))return;
  try{const r=await post("/api/streams",{action:"delete",key});streams=r.streams;toast(r.message);window.__force=true;renderStreams();window.__force=false}catch(err){toast(err.message,true)}return}
 b.disabled=true;
 try{const r=await post("/api/streams",{action:"update",key,changes:{name:tr.querySelector(".sn").value,lang:tr.querySelector(".sl").value,niche:tr.querySelector(".sx").value,star:tr.querySelector(".ss").checked,min_messages:tr.querySelector(".sm").value===""?null:Number(tr.querySelector(".sm").value),enabled:tr.querySelector(".se").checked}});
  streams=r.streams;toast(r.message);window.__force=true;renderStreams();window.__force=false}catch(err){toast(err.message,true);b.disabled=false}});

// ---------- past streams (VOD)
const DONE=["done","finished","complete","completed","failed","error","cancelled","canceled"];
function pct(p){p=Number(p)||0;if(p<=1)p*=100;return Math.max(0,Math.min(100,Math.round(p)))}
function jobHtml(x){const id=x.id||x.job_id||"",st=String(x.status||"queued").toLowerCase(),running=!DONE.includes(st);
 const k=st==="failed"||st==="error"?"bad":DONE.includes(st)&&!["cancelled","canceled"].includes(st)?"ok":"warn";
 const made=x.clips_made??x.clips??x.n_clips??0,p=pct(x.progress);
 return `<div class="job"><div class="top"><div><b>${esc(x.name||x.streamer||"Past stream")}</b> <span class="badge ${k}">${esc(st)}</span> ${x.stage?`<span class="help">${esc(x.stage)}</span>`:""}</div>
 ${running?`<button class="cbtn dng" data-cancel="${esc(id)}">Cancel</button>`:""}</div>
 <div class="u">${esc(x.url||"")}</div>
 ${running||p?`<div class="bar"><i style="width:${p}%"></i></div>`:""}
 <div class="help">${p?p+"% · ":""}${esc(made)} clip${made==1?"":"s"} made${x.max_clips?" of up to "+esc(x.max_clips):""}</div>
 ${x.error?`<div class="err">${esc(x.error)}</div>`:""}</div>`}
async function loadVod(){clearTimeout(vodTimer);
 try{const d=await j("/api/vod");vodOk=d.available!==false;$("#vod-na").hidden=vodOk;$("#vod-form").style.display=vodOk?"":"none";
  const jobs=d.jobs||[];$("#vod-jobs").innerHTML=jobs.map(jobHtml).join("");
  const any=jobs.some(x=>!DONE.includes(String(x.status||"queued").toLowerCase()));
  if(any&&document.body.classList.contains("cp"))vodTimer=setTimeout(loadVod,3000)}
 catch(e){$("#vod-jobs").innerHTML=`<div class="err">${esc(e.message)}</div>`}}
$("#vod-form").onsubmit=async e=>{e.preventDefault();const b=$("#v-btn");b.disabled=true;msg("#v-msg","Queueing...");
 try{const r=await post("/api/vod",{url:val("#v-url").trim(),name:val("#v-name").trim(),lang:langVal("#v-lang","#v-lang2"),niche:val("#v-niche"),start:val("#v-start").trim(),end:val("#v-end").trim(),max_clips:num("#v-max")||10});
  msg("#v-msg",r.message||"Queued","ok");$("#v-url").value="";loadVod()}catch(err){msg("#v-msg",err.message,"bad")}finally{b.disabled=false}};
$("#vod-jobs").addEventListener("click",async e=>{const b=e.target.closest("[data-cancel]");if(!b)return;b.disabled=true;
 try{await post("/api/vod/"+encodeURIComponent(b.dataset.cancel)+"/cancel",{});toast("Cancel requested")}catch(err){toast(err.message,true)}loadVod()});

// ---------- niches
function fillNicheSelects(){
 const opt=p=>el("option",{value:p.id,text:p.name});
 const nd=$("#n-def"),keep=nd.value;nd.replaceChildren(...NICHES.map(opt));if(keep&&NICHES.some(p=>p.id===keep))nd.value=keep;
 document.querySelectorAll("select.nichesel").forEach(sel=>{const k=sel.value;[...sel.querySelectorAll("option")].forEach(o=>{if(o.value)o.remove()});NICHES.forEach(p=>sel.append(opt(p)));sel.value=k})}
function renderNiches(d){
 const box=$("#n-list");box.replaceChildren();
 for(const p of NICHES){
  const det=el("details",{class:"tr-card"});
  const sum=el("summary",{style:"cursor:pointer"});
  sum.append(el("b",{text:p.name}),document.createTextNode(" "),el("span",{class:"badge",text:p.id}));
  if(p.id===d.default)sum.append(document.createTextNode(" "),el("span",{class:"badge ok",text:"default"}));
  if(p.extends)sum.append(document.createTextNode(" "),el("span",{class:"help",text:"extends "+p.extends}));
  if(p.source==="user")sum.append(document.createTextNode(" "),el("span",{class:"badge warn",text:"your pack"}));
  det.append(sum,el("div",{class:"help",text:p.description||""}),el("div",{class:"help",text:"Default layout: "+(p.layout||"stack")+(["stack","full"].includes(p.layout)?"":" (not built yet: today's look is used)")+". Themes: "+(p.themes||[]).join(", ")}));
  const pre=el("pre",{style:"white-space:pre-wrap;font-size:12px;margin:8px 0 0;max-height:320px;overflow:auto"});
  const lab=el("div",{class:"help",text:"Playbook (read only; the trend radar and the AI use data/playbooks/"+p.id+".md)"});
  det.addEventListener("toggle",async()=>{if(!det.open||det.dataset.loaded)return;det.dataset.loaded="1";pre.textContent="Loading...";
   try{const r=await j("/api/niches/"+encodeURIComponent(p.id)+"/playbook");pre.textContent=r.text||"(no playbook text yet)"}catch(e){pre.textContent=e.message;delete det.dataset.loaded}});
  det.append(lab,pre);box.append(det)}
 for(const b of d.broken||[])box.append(el("div",{class:"help",text:"Pack "+b.id+" could not be loaded: "+b.error}));
 $("#n-sum").textContent=NICHES.length+" packs, default: "+(NICHES.find(p=>p.id===d.default)||{name:d.default}).name}
async function loadNiches(){const d=await j("/api/niches");NICHES=(d.packs||[]).filter(p=>p.source!=="broken");d.broken=(d.packs||[]).filter(p=>p.source==="broken");
 fillNicheSelects();$("#n-def").value=d.default;renderNiches(d);if(streams.length)renderStreams()}

// ---------- playbook
async function loadPlaybook(){const d=await j("/api/playbook");pbText=d.text;$("#pb-text").value=d.text;
 $("#pb-info").textContent=`${d.chars} characters${d.backups&&d.backups.length?" · last backup "+d.backups[0]:""}`}
$("#pb-save").onclick=async()=>{const b=$("#pb-save");b.disabled=true;msg("#pb-msg","Saving...");
 try{const r=await post("/api/playbook",{text:val("#pb-text")});msg("#pb-msg",r.message,"ok");await loadPlaybook()}catch(e){msg("#pb-msg",e.message,"bad")}finally{b.disabled=false}};
// ---------- trends (every string from the data goes in with textContent: it is untrusted web text)
let TR=null,trTimer=null,trAll=false,trWasRunning=false,trNiche="";
const el=(tag,props,...kids)=>{const e=document.createElement(tag);for(const[k,v]of Object.entries(props||{})){if(k==="class")e.className=v;else if(k==="text")e.textContent=v;else if(k.startsWith("on"))e[k]=v;else e.setAttribute(k,v)}for(const c of kids)if(c!=null)e.append(c);return e};
const fmtV=n=>{n=Number(n)||0;return n>=1e6?(n/1e6).toFixed(1).replace(/\.0$/,"")+"M":n>=1e3?(n/1e3).toFixed(1).replace(/\.0$/,"")+"K":String(Math.round(n))};
const fmtAge=h=>{h=Number(h)||0;return h<48?Math.round(h)+" h":Math.round(h/24)+" d"};
const fmtLen=d=>d?Math.round(d)+" s":"-";
const okUrl=(u,pre)=>typeof u==="string"&&pre.some(p=>u.startsWith(p));
const fmtWhen=iso=>{const t=Date.parse(iso);if(!t)return "never";const m=(Date.now()-t)/60000;return m<1?"just now":m<90?Math.round(m)+" min ago":m<2880?Math.round(m/60)+" h ago":new Date(t).toLocaleDateString()};
function lineDiff(a,b){const x=a.split("\n"),y=b.split("\n"),n=x.length,m=y.length,L=Array.from({length:n+1},()=>new Array(m+1).fill(0));
 for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)L[i][j]=x[i]===y[j]?L[i+1][j+1]+1:Math.max(L[i+1][j],L[i][j+1]);
 const out=[];let i=0,j=0;while(i<n&&j<m){if(x[i]===y[j]){out.push(["same",x[i]]);i++;j++}else if(L[i+1][j]>=L[i][j+1]){out.push(["del",x[i++]])}else{out.push(["add",y[j++]])}}
 while(i<n)out.push(["del",x[i++]]);while(j<m)out.push(["add",y[j++]]);return out}
function trThumbCell(it){const td=el("td");if(okUrl(it.thumb,["https://i.ytimg.com/","https://i1.ytimg.com/","https://i2.ytimg.com/","https://i3.ytimg.com/","https://i4.ytimg.com/"])){const im=el("img",{class:"tr-thumb",loading:"lazy",alt:"",referrerpolicy:"no-referrer"});im.src=it.thumb;td.append(im)}return td}
const trView=()=>{const L=TR&&TR.latest;if(!L)return {};const n=L.niches||{};return (trNiche&&n[trNiche])?n[trNiche]:L};
const fmtDur=d=>{d=Math.round(Number(d)||0);if(!d)return "-";const h=Math.floor(d/3600),m=Math.floor(d%3600/60);return h?h+"h "+m+"m":m+" min"};
function trTitleCell(it){const td=el("td",{class:"tt","data-l":"Short"});if(okUrl(it.url,["https://www.youtube.com/"])){td.append(el("a",{href:it.url,target:"_blank",rel:"noopener noreferrer",text:it.title||"(no title)"}))}else td.textContent=it.title||"";return td}
function renderTrends(){
 if(!TR)return;const L=TR.latest,st=TR.settings;
 $("#tr-on").checked=!!st.enabled;$("#tr-mode").value=st.mode;$("#tr-at").value=st.run_at;
 const pill=$("#tr-pill"),status=L?L.status:"never";pill.textContent=TR.running?"running":status;pill.className="badge "+(TR.running?"warn":{applied:"ok",proposed:"warn",collected:"",rejected:"bad",error:"bad"}[status]||"");
 $("#tr-when").textContent=L?"Last run "+fmtWhen(L.ran_at)+(L.error?" - "+L.error:""):"The radar has not run yet";
 $("#tr-next").textContent=!st.enabled?"Trend radar is off.":(TR.watcher.running?"Next automatic run about "+(TR.next_run?new Date(TR.next_run*1000).toLocaleString([], {weekday:"short",hour:"2-digit",minute:"2-digit"}):"-"):"The clipper is not running, so the daily run waits until it starts (Run now works anyway).");
 const rb=$("#tr-run");rb.disabled=!!TR.running;rb.textContent=TR.running?"Running...":"Run now";
 $("#tr-sum").textContent=L&&L.counts?`${L.counts.winners||0} winners from ${(L.sources&&L.sources.watchlist&&L.sources.watchlist.ok)||0} channels`:"";
 // what changed
 const ch=$("#tr-changes");ch.replaceChildren(el("h4",{text:"What changed"}));
 if(L&&(L.summary||(L.changes||[]).length)){ch.append(el("div",{text:L.summary||""}));
  if((L.changes||[]).length)ch.append(el("ul",{},...L.changes.map(c=>el("li",{text:c}))));
  ch.append(el("div",{class:"help",text:"Confidence: "+(L.confidence||"-")+(L.mode?" · mode "+L.mode:"")}))}
 else ch.append(el("div",{class:"help",text:L?"No playbook change from the last run ("+(L.status||"")+").":"Nothing yet. Press Run now."}));
 const rv=el("button",{class:"cbtn dng",text:"Revert to previous playbook"});rv.disabled=!TR.backups;
 rv.onclick=async()=>{if(!confirm("Restore the newest playbook backup? The current playbook is backed up first."))return;rv.disabled=true;
  try{const r=await post("/api/trends/revert",{});msg("#tr-msg",r.message,"ok");await loadTrends();loadPlaybook().catch(()=>{})}catch(e){msg("#tr-msg",e.message,"bad");rv.disabled=false}};
 ch.append(el("div",{},rv));
 // proposal
 const pr=$("#tr-prop");pr.hidden=!TR.proposal;pr.replaceChildren();
 if(TR.proposal){pr.append(el("h4",{text:"Proposed playbook (waiting for your OK)"}));
  const d=el("div",{class:"tr-diff"});for(const[k,t]of lineDiff(TR.playbook_current||"",TR.proposal.playbook||"")){d.append(el("div",{class:k==="same"?"":k,text:(k==="add"?"+ ":k==="del"?"- ":"  ")+t}))}
  pr.append(d);const ap=el("button",{class:"cbtn",text:"Apply"}),di=el("button",{class:"cbtn sec",text:"Discard"});
  const act=async a=>{ap.disabled=di.disabled=true;try{const r=await post("/api/trends/proposal",{action:a});msg("#tr-msg",r.message,"ok");await loadTrends();loadPlaybook().catch(()=>{})}catch(e){msg("#tr-msg",e.message,"bad");ap.disabled=di.disabled=false}};
  ap.onclick=()=>act("apply");di.onclick=()=>act("discard");pr.append(el("div",{class:"csave"},ap,di))}
 // winners
 const V=trView(),W=V.winners||[],tb=$("#tr-win tbody");tb.replaceChildren();
 for(const it of (trAll?W:W.slice(0,15))){const tt=trTitleCell(it),cms=(it.comments||[]).filter(c=>c&&c.text);let cmRow=null;
  if(cms.length){const cb=el("button",{class:"tr-cmb",type:"button",text:"Viewer comments ("+cms.length+")"});
   cmRow=el("tr",{class:"tr-cm"},el("td",{colspan:"8"},el("ul",{},...cms.map(c=>el("li",{text:c.text+"  ("+fmtV(c.likes)+" likes)"})))));cmRow.hidden=true;
   cb.onclick=()=>{cmRow.hidden=!cmRow.hidden};tt.append(el("div",{},cb))}
  tb.append(el("tr",{},trThumbCell(it),tt,
  el("td",{class:"num","data-l":"Views",text:fmtV(it.views)}),el("td",{class:"num","data-l":"Outlier",title:it.subs!=null?fmtV(it.subs)+" subscribers":"",text:"x"+Number(it.outlier||0).toFixed(1)}),
  el("td",{class:"num","data-l":"Views/h",text:fmtV(it.velocity)}),el("td",{class:"num","data-l":"Length",text:fmtLen(it.duration_s)}),
  el("td",{class:"num","data-l":"Age",text:fmtAge(it.age_hours)}),el("td",{"data-l":"Channel",text:it.channel_handle?"@"+it.channel_handle:(it.channel_title||"")})));
  if(cmRow)tb.append(cmRow)}
 if(!W.length)tb.append(el("tr",{},el("td",{colspan:"8",class:"help",text:"No winners yet."})));
 const mb=$("#tr-more");mb.hidden=W.length<=15;mb.textContent=trAll?"Show top 15":"Show all "+W.length;
 // own
 const O=(L&&L.own)||[],ot=$("#tr-own tbody");ot.replaceChildren();
 const bestV=Math.max(0,...O.map(x=>x.views||0));
 for(const it of O){const o=it.ours||{},bits=[o.layout,o.event,o.theme,o.edit].filter(Boolean).join(" · ");
  ot.append(el("tr",{class:it.views===bestV&&bestV>0?"best":""},trTitleCell(it),el("td",{class:"num","data-l":"Views",text:fmtV(it.views)}),el("td",{class:"num","data-l":"Age",text:fmtAge(it.age_hours)}),el("td",{"data-l":"Chosen",class:"help",text:bits||"-"})))}
 if(!O.length)ot.append(el("tr",{},el("td",{colspan:"4",class:"help",text:"No data yet."})));
 // research: budget meter, settings, today's queries, niche picker
 const q=TR.quota||{used:0,budget:0},lq=(L&&L.quota)||{};
 $("#tr-qbar").style.width=Math.min(100,q.budget?100*q.used/q.budget:0)+"%";
 $("#tr-qtxt").textContent=TR.has_api_key?(q.used+" of "+q.budget+" units used today"+(lq.exhausted?". The budget was reached, so later passes were skipped"+((lq.skipped||[]).length?" ("+[...new Set(lq.skipped)].join(", ")+")":"")+".":".")):"No YouTube API key yet: only the free channel feeds are read. Add a key below to turn on open research.";
 $("#tr-budget").value=st.api_daily_budget;$("#tr-planner").value=st.planner;$("#tr-maxq").value=st.max_queries;
 const qs=(V.queries||[]);$("#tr-queries").textContent=qs.length?"Today's searches ("+(V.plan_mode||(L&&L.plan_mode)||"seeds")+"): "+qs.join(" | "):"";
 const nn=(L&&L.niches)||{},nk=Object.keys(nn);$("#tr-nichebox").hidden=nk.length<2;
 if(nk.length>=2){const sel=$("#tr-niche");if(sel.options.length!==nk.length||[...sel.options].some((o,i)=>o.value!==nk[i])){sel.replaceChildren(...nk.map(k=>el("option",{value:k,text:nn[k].name||k})))}sel.value=trNiche&&nn[trNiche]?trNiche:nk[0];if(!trNiche)trNiche=nk[0]}
 // hot sources
 const HS=V.hot_sources||[],ht=$("#tr-hot tbody");ht.replaceChildren();
 for(const h of HS){const b=el("button",{class:"cbtn sec",type:"button",text:"Clip this"});
  b.onclick=async()=>{b.disabled=true;try{const r=await post("/api/vod",{url:h.url,niche:h.niche||trNiche||undefined});msg("#tr-msg",r.message||"Queued.","ok")}catch(e){msg("#tr-msg",e.message,"bad")}finally{b.disabled=false}};
  ht.append(el("tr",{},trTitleCell({url:h.url,title:(h.live?"[stream] ":"")+h.title}),el("td",{class:"num","data-l":"Views",text:fmtV(h.views)}),el("td",{class:"num","data-l":"Views/h",text:fmtV(h.views_per_hour)}),
   el("td",{class:"num","data-l":"Length",text:fmtDur(h.duration_s)}),el("td",{class:"num","data-l":"Age",text:fmtAge(h.age_hours)}),el("td",{"data-l":"Channel",text:h.channel||""}),el("td",{},b)))}
 if(!HS.length)ht.append(el("tr",{},el("td",{colspan:"7",class:"help",text:TR.has_api_key?"No long videos or streams found yet.":"Needs the YouTube API key."})));
 // rising creators
 const cr=$("#tr-creators");cr.replaceChildren();
 for(const r of V.rising_creators||[]){const who=r.handle?"@"+r.handle:(r.title||r.channel_id);
  let act;if(r.watched){act=el("span",{class:"help",text:"on watchlist"})}else{act=el("button",{class:"cbtn sec",type:"button",text:"Add to watchlist"});
   act.onclick=async()=>{act.disabled=true;try{const d=await post("/api/trends/watch",{add:r.channel_id});TR.watchlist=d.watchlist;r.watched=true;msg("#tr-msg",d.message,"ok");renderTrends()}catch(e){msg("#tr-msg",e.message,"bad");act.disabled=false}}}
  cr.append(el("div",{class:"tr-rise"},el("div",{},el("b",{text:who})," ",el("span",{class:"help",text:fmtV(r.subs)+" subscribers · x"+Number(r.outlier).toFixed(0)+" · "+(r.best_title||"")+" ("+fmtV(r.best_views)+" views)"})),act))}
 if(!cr.children.length)cr.append(el("div",{class:"help",text:"None yet."}));
 // our Instagram
 const IG=(L&&L.instagram)||[],it2=$("#tr-ig-tbl tbody");it2.replaceChildren();const hints=[];
 for(const a of IG){if(a.error)hints.push("@"+(a.username||a.account_id)+": "+a.error);if(a.insights_error)hints.push("@"+(a.username||a.account_id)+": "+a.insights_error);
  for(const m of a.media||[]){const o=m.ours||{},bits=[o.layout,o.event,o.theme].filter(Boolean).join(" · "),ig=k=>m[k]!=null?fmtV(m[k]):"-";
   const t=el("td",{class:"tt","data-l":"Post"});const cap=(m.caption||"").slice(0,70)||m.media_product_type||"post";
   if(okUrl(m.permalink,["https://www.instagram.com/"]))t.append(el("a",{href:m.permalink,target:"_blank",rel:"noopener noreferrer",text:cap}));else t.textContent=cap;
   it2.append(el("tr",{},t,el("td",{class:"num",text:fmtV(m.like_count)}),el("td",{class:"num",text:fmtV(m.comments_count)}),el("td",{class:"num",text:ig("views")}),el("td",{class:"num",text:ig("reach")}),el("td",{class:"num",text:ig("shares")}),el("td",{class:"num",text:ig("saved")}),
    el("td",{class:"num",text:m.ig_reels_avg_watch_time!=null?(m.ig_reels_avg_watch_time/1000).toFixed(1)+" s":"-"}),el("td",{class:"help",text:bits||"-"})))}}
 if(!it2.children.length)it2.append(el("tr",{},el("td",{colspan:"9",class:"help",text:IG.length?"No posts read.":"No Instagram account connected, or nothing read yet."})));
 $("#tr-ighint").textContent=[...new Set(hints)].join(" ");
 // rising
 const rs=$("#tr-rise");rs.replaceChildren();
 for(const r of (L&&L.rising_streamers)||[]){const b=el("button",{class:"cbtn sec",text:"Add stream",type:"button"});
  b.onclick=()=>{location.hash="settings/streams";$("#sa-name").value=r.name;$("#sa-url").focus();$("#st-add").scrollIntoView({behavior:"smooth",block:"center"})};
  rs.append(el("div",{class:"tr-rise"},el("div",{},el("b",{text:r.name})," ",el("span",{class:"help",text:r.why||""})),b))}
 if(!rs.children.length)rs.append(el("div",{class:"help",text:"No suggestions yet."}));
 // sources
 const src=(L&&L.sources)||{},w=src.watchlist||{};
 $("#tr-src").textContent=`Watchlist: ${TR.watchlist.length} channels (last run ${w.ok||0} ok, ${w.failed||0} failed). Our channel: ${(src.own&&src.own.videos)||0} Shorts read.`;
 $("#tr-wsum").textContent=`Watchlist (${TR.watchlist.length}) - click to expand`;
 const wl=$("#tr-wlist");wl.replaceChildren();
 for(const r of TR.watchlist){const key=r.handle||r.channel_id;const x=el("button",{class:"tr-x",title:"Remove",text:"\u2715",type:"button"});
  x.onclick=async()=>{if(!confirm("Remove "+(r.handle?"@"+r.handle:r.channel_id)+" from the watchlist?"))return;try{const d=await post("/api/trends/watch",{remove:key});TR.watchlist=d.watchlist;renderTrends()}catch(e){msg("#tr-msg",e.message,"bad")}};
  wl.append(el("div",{},el("span",{class:"n",text:(r.handle?"@"+r.handle:r.channel_id)+(r.title?"  "+r.title:"")}),el("span",{class:"help",text:r.source+(r.fails?" · "+r.fails+" fails":"")}),x))}
 $("#tr-api").textContent=TR.has_api_key?"YouTube API key: connected. Open research is on (searches, charts, subscriber counts, comments, hot sources).":"YouTube API key: not set. Without it the radar only reads the free channel feeds. Open research (searches, charts, hot sources, comments) needs a key.";
 $("#tr-krm").hidden=!TR.has_api_key;$("#tr-key").placeholder=TR.has_api_key?"Paste a new key to replace it":"Paste API key (AIza...)";$("#tr-keyhelp").open=!TR.has_api_key&&$("#tr-keyhelp").open;
 $("#tr-ig").textContent="Public Instagram research (hashtags, other creators) needs Meta app review, so it is off. We read our own account only."}
async function loadTrends(){const d=await j("/api/trends");TR=d;renderTrends();
 clearTimeout(trTimer);if(d.running&&document.body.classList.contains("cp")){trWasRunning=true;trTimer=setTimeout(()=>loadTrends().catch(()=>{}),3000)}
 else if(trWasRunning){trWasRunning=false;loadPlaybook().catch(()=>{});toast("Trend radar finished: "+(d.latest?d.latest.status:"done"))}}
$("#tr-run").onclick=async()=>{const b=$("#tr-run");b.disabled=true;msg("#tr-msg","Starting...");
 try{await post("/api/trends/run",{});msg("#tr-msg","Running... about a minute.","ok");trWasRunning=true;await loadTrends()}catch(e){msg("#tr-msg",e.message,"bad");b.disabled=false}};
const trSave=async()=>{try{const at=$("#tr-at").value;const body={trends:{enabled:$("#tr-on").checked,mode:val("#tr-mode"),planner:val("#tr-planner")}};if(/^\d\d:\d\d$/.test(at))body.trends.run_at=at;
 const nb=num("#tr-budget"),nq=num("#tr-maxq");if(nb!=null)body.trends.api_daily_budget=nb;if(nq!=null)body.trends.max_queries=nq;
 const r=await post("/api/settings",body);msg("#tr-msg",r.message,"ok");await loadTrends()}catch(e){msg("#tr-msg",e.message,"bad");loadTrends().catch(()=>{})}};
["#tr-on","#tr-mode","#tr-at","#tr-budget","#tr-planner","#tr-maxq"].forEach(s=>$(s).addEventListener("change",trSave));
$("#tr-niche").addEventListener("change",()=>{trNiche=val("#tr-niche");renderTrends()});
$("#tr-more").onclick=()=>{trAll=!trAll;renderTrends()};
$("#tr-wform").onsubmit=async e=>{e.preventDefault();const b=$("#tr-wbtn");b.disabled=true;msg("#tr-msg","Looking the channel up...");
 try{const r=await post("/api/trends/watch",{add:val("#tr-wadd")});TR.watchlist=r.watchlist;$("#tr-wadd").value="";msg("#tr-msg",r.message,"ok");renderTrends()}catch(err){msg("#tr-msg",err.message,"bad")}finally{b.disabled=false}};
$("#tr-kform").onsubmit=async e=>{e.preventDefault();const b=$("#tr-kbtn"),v=val("#tr-key").trim();if(!v){msg("#tr-kmsg","Paste the key first.","bad");return}
 b.disabled=true;msg("#tr-kmsg","Checking...");
 try{await post("/api/keys/youtube_api",{value:v});msg("#tr-kmsg","Saved. The key is in your Keychain and will not be shown again.","ok");await loadTrends()}
 catch(err){msg("#tr-kmsg",err.message,"bad")}finally{$("#tr-key").value="";b.disabled=false}};
$("#tr-krm").onclick=async()=>{if(!confirm("Remove the stored YouTube API key?"))return;
 try{await post("/api/keys/youtube_api/remove",{});msg("#tr-kmsg","Removed.","ok");await loadTrends()}catch(err){msg("#tr-kmsg",err.message,"bad")}};
// ---------- accounts (every string from the server goes in with textContent: names, handles, errors are untrusted)
const PLN={youtube:"YouTube",instagram:"Instagram"};
const TZS=["America/New_York","America/Chicago","America/Denver","America/Los_Angeles","America/Toronto","America/Sao_Paulo","Europe/London","Europe/Paris","Europe/Berlin","Asia/Kolkata","Asia/Dubai","Asia/Singapore","Asia/Tokyo","Australia/Sydney","UTC"];
const kids=(e,...c)=>{for(const x of c)if(x!=null&&x!==false)e.append(x);return e};
const acById=id=>((AC||{}).accounts||[]).find(a=>a.id===id);
const acPlat=p=>PLN[p]||p;
const quoteSh=p=>"'"+String(p).replace(/'/g,"'\\''")+"'";
const fmtNext=t=>{const d=new Date(t*1000),now=new Date();return d.toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})+(d.toDateString()===now.toDateString()?"":" ("+d.toLocaleDateString([],{weekday:"short"})+")")};
async function copyText(t){
 try{if(!navigator.clipboard||!window.isSecureContext)throw 0;await navigator.clipboard.writeText(t);return true}
 catch(e){const ta=document.createElement("textarea");ta.value=t;ta.style.cssText="position:fixed;top:0;left:0;opacity:.01";document.body.appendChild(ta);ta.focus();ta.select();
  let ok=false;try{ok=document.execCommand("copy")}catch(e2){}ta.remove();return ok}}
async function loadAccounts(){const d=await j("/api/accounts");AC=d;renderAccounts();wmAccts()}

function chipInput(init,ph){
 let vals=[...(init||[])];const box=el("div",{class:"chips"}),inp=el("input",{type:"text",placeholder:ph||"type, then comma or Enter",autocapitalize:"off",spellcheck:"false",autocomplete:"off"});
 const draw=()=>{box.replaceChildren();for(const v of vals){const x=el("button",{type:"button",title:"Remove","aria-label":"Remove "+v,text:"✕"});
   x.onclick=()=>{vals=vals.filter(y=>y!==v);draw()};box.append(el("span",{class:"c"},el("span",{text:v}),x))}box.append(inp)};
 const commit=()=>{const parts=inp.value.split(",").map(t=>t.trim()).filter(Boolean);for(const t of parts)if(!vals.some(v=>v.toLowerCase()===t.toLowerCase()))vals.push(t.slice(0,60));inp.value="";draw()};
 inp.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===","){e.preventDefault();commit()}else if(e.key==="Backspace"&&!inp.value&&vals.length){vals.pop();draw()}});
 inp.addEventListener("blur",commit);box.addEventListener("click",()=>inp.focus());draw();
 return {node:box,get:()=>{commit();return [...vals]}}}

// ---- the expandable settings of one account
function buildSettings(a){
 const L=a.limits||{},C=a.criteria||{},ceil=a.ceiling||100,F={},slots={};
 const slot=k=>(slots[k]=el("div",{class:"fmsg"}));
 const fld=(k,label,input,help)=>el("div",{class:"fld"},el("label",{text:label}),input,help?el("div",{class:"help",text:help}):null,slot(k));
 const numIn=(v,min,max,step)=>el("input",{type:"number",min:String(min),max:String(max),step:String(step||1),value:v==null?"":String(v)});
 const chk=(v,text)=>{const i=el("input",{type:"checkbox"});i.checked=!!v;return [i,el("label",{class:"chk"},i,text)]};
 const [enI,enL]=chk(a.enabled,"Enabled (turn off to stop all posting from this account)");
 const ppd=numIn(L.posts_per_day,1,ceil),gmin=numIn(L.min_gap_min,0,1440),gmax=numIn(L.max_gap_min,0,1440),qh=el("input",{type:"text",value:L.quiet_hours||"",placeholder:"03:00-07:00, empty = none",maxlength:"11"});
 const tzSel=el("select",{}),tzOther=el("input",{type:"text",placeholder:"e.g. Europe/Madrid",maxlength:"60"});
 const tzList=TZS.includes(L.quiet_tz)||!L.quiet_tz?TZS:[L.quiet_tz,...TZS];
 for(const z of tzList)tzSel.append(el("option",{value:z,text:z}));tzSel.append(el("option",{value:"__other",text:"Other..."}));
 tzSel.value=L.quiet_tz||"America/New_York";tzOther.hidden=true;tzSel.onchange=()=>{tzOther.hidden=tzSel.value!=="__other";if(!tzOther.hidden)tzOther.focus()};
 const psd=numIn(L.per_streamer_daily,1,1000),ramp=el("input",{type:"text",value:(L.ramp||[]).join(", "),placeholder:"20, 25, 30   (empty = no ramp)"}),rst=el("input",{type:"date",value:L.ramp_start||""});
 const ms=numIn(C.min_score,0,10,0.5),[bgI,bgL]=chk(C.bangers_only,"Bangers only"),st=chipInput(C.streamers,"all streamers"),lg=chipInput(C.langs,"any language"),xl=chipInput(C.exclude_langs,"none"),
  age=numIn(C.max_age_hours,0.5,2160,0.5),[skI,skL]=chk(C.skip_if_on_platform!==false,"Skip clips already posted on another "+acPlat(a.platform)+" account");
 const looks=["stack","headline","meme"].map(k=>{const [i,l]=chk((C.layouts||[]).includes(k),k[0].toUpperCase()+k.slice(1));i.dataset.k=k;return [i,l]});
 const orgs=[["live","Live streams"],["vod","Past streams"]].map(([k,t])=>{const [i,l]=chk((C.origins||["live","vod"]).includes(k),t);i.dataset.k=k;return [i,l]});
 const W=a.watermark||{},[wmI,wmL]=chk(W.enabled!==false,"Watermark this account's posts"),wmT=el("input",{type:"text",value:W.text||"",maxlength:"40",placeholder:a.handle||a.name||a.id,autocapitalize:"off",spellcheck:"false"});
 const root=el("div",{class:"ac-set"});
 root.append(enL,
  el("h5",{text:"Limits"}),
  el("div",{class:"cgrid"},
   fld("posts_per_day","Posts per day",el("div",{class:"inl"},ppd,el("span",{class:"help",text:"max "+ceil+" ("+acPlat(a.platform)+" limit)"})),"Manual posts ignore this number, never the platform limit."),
   fld("min_gap_min","Minimum gap between posts (minutes)",gmin),
   fld("max_gap_min","Maximum gap (minutes)",gmax,"Auto picks a random gap between the two."),
   fld("quiet_hours","Quiet hours (no auto posts)",qh,"24 hour clock, in the time zone below."),
   fld("quiet_tz","Time zone",el("div",{style:"display:flex;flex-direction:column;gap:6px"},tzSel,tzOther)),
   fld("per_streamer_daily","Per streamer daily cap",psd,"At most this many posts a day from one streamer."),
   fld("ramp","Ramp for a new account (posts per day, week by week)",ramp,"Week 1, week 2, and so on; the last number carries on."),
   fld("ramp_start","Ramp starts",rst,"Empty = counted from the account's first post.")),
  el("h5",{text:"Which clips Auto picks"}),
  el("div",{class:"cgrid"},
   fld("min_score","Minimum score",ms),
   el("div",{class:"fld"},el("span",{class:"lab",text:"Bangers"}),bgL),
   fld("streamers","Only these streamers (empty = all)",st.node),
   fld("langs","Only these languages (empty = any)",lg.node),
   fld("exclude_langs","Never these languages",xl.node),
   el("div",{class:"fld"},el("span",{class:"lab",text:"Looks (none ticked = any)"}),el("div",{class:"inl"},...looks.map(x=>x[1])),slot("layouts")),
   el("div",{class:"fld"},el("span",{class:"lab",text:"Where clips come from"}),el("div",{class:"inl"},...orgs.map(x=>x[1])),slot("origins")),
   fld("max_age_hours","Maximum clip age (hours)",age),
   el("div",{class:"fld"},el("span",{class:"lab",text:"Duplicates"}),skL)));
 root.append(el("h5",{text:"Watermark"}),el("div",{class:"cgrid"},el("div",{class:"fld"},wmL),fld("watermark","Text",wmT,"Empty uses this account's handle, shown as the placeholder.")));
 let ytG=null,igG=null;
 if(a.platform==="youtube"){const y=a.youtube||{};
  const pv=el("select",{});for(const v of["public","unlisted","private"])pv.append(el("option",{value:v,text:v}));pv.value=y.privacy||"public";
  const cat=el("input",{type:"text",value:y.category_id||"20",inputmode:"numeric",maxlength:"4"}),lang=el("input",{type:"text",value:y.default_language||"en",maxlength:"8"});
  ytG={pv,cat,lang};
  root.append(el("h5",{text:"YouTube"}),el("div",{class:"cgrid"},fld("privacy","Privacy",pv),fld("category_id","Category id",cat,"20 = Gaming."),fld("default_language","Default language",lang)))}
 else if(a.platform==="instagram"){const [i,l]=chk((a.instagram||{}).share_to_feed!==false,"Also share Reels to the feed");igG=i;root.append(el("h5",{text:"Instagram"}),el("div",{class:"fld"},l,slot("share_to_feed")))}
 const save=el("button",{class:"cbtn",type:"button",text:"Save settings"}),sm=el("span",{class:"cmsg"});
 root.append(el("div",{class:"csave"},save,sm));
 const clearMsgs=()=>{for(const s of Object.values(slots)){s.textContent="";s.className="fmsg"}sm.textContent="";sm.className="cmsg"};
 const keyFor=(t,warn)=>{const x=t.toLowerCase();
  if(warn){if(/posts a day|per day/.test(x))return "posts_per_day";if(/gap/.test(x))return "min_gap_min";return null}
  for(const k of Object.keys(slots).sort((p,q)=>q.length-p.length))if(x.includes(k))return k;
  if(/quiet/.test(x))return "quiet_hours";if(/time zone/.test(x))return "quiet_tz";if(/ramp/.test(x))return "ramp";if(/gap/.test(x))return "min_gap_min";return null};
 const put=(t,cls,warn)=>{const k=keyFor(t,warn);if(k&&slots[k]){slots[k].textContent=(slots[k].textContent?slots[k].textContent+" ":"")+t;slots[k].className="fmsg "+cls;return true}return false};
 save.onclick=async()=>{clearMsgs();
  const tz=tzSel.value==="__other"?tzOther.value.trim():tzSel.value,N=x=>x.value.trim()===""?null:Number(x.value);
  const rampArr=ramp.value.split(/[\s,]+/).filter(Boolean).map(Number);
  const body={enabled:enI.checked,
   limits:{posts_per_day:N(ppd),min_gap_min:N(gmin),max_gap_min:N(gmax),quiet_hours:qh.value.trim(),quiet_tz:tz,per_streamer_daily:N(psd),ramp:rampArr,ramp_start:rst.value||""},
   criteria:{min_score:N(ms),bangers_only:bgI.checked,streamers:st.get(),langs:lg.get(),exclude_langs:xl.get(),layouts:looks.filter(x=>x[0].checked).map(x=>x[0].dataset.k),origins:orgs.filter(x=>x[0].checked).map(x=>x[0].dataset.k),max_age_hours:N(age),skip_if_on_platform:skI.checked},
   watermark:{enabled:wmI.checked,text:wmT.value.trim()}};
  if(ytG)body.youtube={privacy:ytG.pv.value,category_id:ytG.cat.value.trim(),default_language:ytG.lang.value.trim()};
  if(igG)body.instagram={share_to_feed:igG.checked};
  if(rampArr.some(n=>!Number.isFinite(n))){put("ramp must be whole numbers like 20, 25, 30","bad");sm.textContent="Not saved.";sm.className="cmsg bad";return}
  save.disabled=true;sm.textContent="Saving...";
  try{const r=await post("/api/accounts/"+encodeURIComponent(a.id),body);
   const i=AC.accounts.findIndex(x=>x.id===a.id);if(i>=0)AC.accounts[i]=r.account;a=r.account;
   const rest=[];for(const w of r.warnings||[])if(!put(w,"warn",true))rest.push(w);
   sm.textContent=(r.warnings||[]).length?"Saved. See the notes in amber.":"Saved.";sm.className="cmsg ok";
   if(rest.length){sm.className="cmsg warn";sm.textContent="Saved. "+rest.join(" ")}
   renderAccounts()}
  catch(err){if(!put(err.message,"bad")){} sm.textContent="Not saved: "+err.message;sm.className="cmsg bad"}
  finally{save.disabled=false}};
 return root}

// ---- one card (head part is rebuilt on every refresh; the settings part is built once and kept so edits survive)
function renderHead(a,head){
 head.replaceChildren();
 const top=el("div",{class:"ac-top"});
 top.append(el("span",{class:"plat "+a.platform,text:acPlat(a.platform)}),el("span",{class:"nm",text:a.name||a.id}));
 if(a.handle)top.append(el("span",{class:"help",text:a.handle}));
 top.append(el("span",{class:"sp"}));
 if(!a.enabled)top.append(el("span",{class:"badge",text:"off"}));
 const stl={connected:["ok","connected"],not_connected:["warn","not connected"],expired:["bad","login expired"],error:["bad","error"]}[a.state]||["","unknown"];
 top.append(el("span",{class:"badge "+stl[0],text:stl[1]+(a.state==="error"&&a.error?": "+a.error:"")}));
 if(a.state!=="error"&&a.error)top.append(el("span",{class:"badge warn",text:a.error}));
 if(a.paused_reason)top.append(el("span",{class:"badge warn",text:"paused: "+a.paused_reason}));
 head.append(top);
 const row=el("div",{class:"ac-row"}),seg=el("div",{class:"seg",role:"group","aria-label":"Posting mode"});
 for(const [m,t] of [["manual","Manual"],["auto","Auto"]]){const b=el("button",{type:"button",text:t});if(a.mode===m)b.className="on";
  b.onclick=async()=>{if(a.mode===m)return;seg.querySelectorAll("button").forEach(x=>x.disabled=true);
   try{const r=await post("/api/accounts/"+encodeURIComponent(a.id),{mode:m});const i=AC.accounts.findIndex(x=>x.id===a.id);if(i>=0)AC.accounts[i]=r.account;toast(a.name+": "+(m==="auto"?"Auto on":"Manual only"));renderAccounts()}
   catch(e){toast(e.message,true);renderAccounts()}};seg.append(b)}
 row.append(seg,el("span",{text:"today "+a.today+"/"+a.cap}));
 if(a.mode==="auto"){row.append(el("span",{class:"help",text:a.next_post_wall?"next post about "+fmtNext(a.next_post_wall):(a.watcher_running?(a.paused_reason?"paused":"waiting for a clip that fits"):"starts when the clipper runs")}))}
 else row.append(el("span",{class:"help",text:"posts only when you click"}));
 if(a.platform==="youtube"&&a.state==="connected"&&!a.remote_id)row.append(el("span",{class:"help",text:"Reconnect to show the channel name."}));
 if(a.login_days_left!=null&&a.login_days_left<=3)row.append(el("span",{class:"fmsg warn",text:"Google login about "+Math.max(0,a.login_days_left).toFixed(1)+" days left. Publish the Google app to stop this."}));
 head.append(row);
 if(a.mode==="auto"){const q=el("ol",{class:"ac-q"});for(const c of (a.queue||[]).slice(0,5))q.append(el("li",{text:(c.score!=null?Number(c.score).toFixed(1)+"  ":"")+(c.title||c.id)+(c.streamer?"  ("+c.streamer+")":"")}));
  head.append(q.children.length?el("div",{},el("div",{class:"help",text:"Up next in the queue"}),q):el("div",{class:"help",text:"Nothing in the queue fits this account's criteria right now."}))}
 const acts=el("div",{class:"ac-row"}),msgEl=el("span",{class:"cmsg"});
 const test=el("button",{class:"cbtn sec",type:"button",text:"Test"});
 const am=acMsg[a.id];if(am){msgEl.textContent=am.text;msgEl.className="cmsg "+am.cls}
 test.onclick=async()=>{test.disabled=true;msgEl.textContent="Testing...";msgEl.className="cmsg";
  try{const rr=await fetch("/api/accounts/"+encodeURIComponent(a.id)+"/test",{method:"POST",headers:{"X-Review":"1","Content-Type":"application/json"},body:"{}"});let r={};try{r=await rr.json()}catch(x){}
   acMsg[a.id]={text:(r.message||r.error||("HTTP "+rr.status))+(r.quota?" (quota "+r.quota.used+"/"+r.quota.total+")":""),cls:r.ok?"ok":"bad"};loadAccounts().catch(()=>{});msgEl.textContent=acMsg[a.id].text;msgEl.className="cmsg "+acMsg[a.id].cls}
  catch(e){acMsg[a.id]={text:e.message,cls:"bad"};loadAccounts().catch(()=>{});msgEl.textContent=e.message;msgEl.className="cmsg bad"}finally{test.disabled=false}};
 const rc=el("button",{class:"cbtn sec",type:"button",text:"Reconnect"});
 rc.onclick=()=>{if(a.platform==="youtube"){if(!(AC.google||{}).client_secret){toast("Upload the Google client file first (Add a YouTube channel, below).",true);$("#ac-yt").scrollIntoView({behavior:"smooth",block:"center"});return}
   location.href="/oauth/google/start?account="+encodeURIComponent(a.id)}
  else{openTokenBox(a.connection);$("#ac-ig").scrollIntoView({behavior:"smooth",block:"center"})}};
 const sb=el("button",{class:"cbtn sec",type:"button",text:acOpen.has(a.id)?"Hide settings":"Settings"});
 sb.onclick=()=>{if(acOpen.has(a.id))acOpen.delete(a.id);else acOpen.add(a.id);renderAccounts()};
 const rm=el("button",{class:"cbtn dng",type:"button",text:"Remove"});
 rm.onclick=async()=>{if(!confirm("Remove "+(a.name||a.id)+" from the clipper?"+(a.platform==="youtube"?" Its stored YouTube login is deleted too.":" Its Instagram token connection stays until you remove it below.")+" Posts already made stay in your history."))return;
  rm.disabled=true;try{await post("/api/accounts/"+encodeURIComponent(a.id)+"/remove",{});acOpen.delete(a.id);toast("Removed "+(a.name||a.id));await loadAccounts()}catch(e){toast(e.message,true);rm.disabled=false}};
 acts.append(test,rc,sb,rm,msgEl);head.append(acts);
 if(!acOpen.has(a.id))for(const w of a.warnings||[])head.append(el("div",{class:"fmsg warn",text:w}))}
const acOpen=new Set(),acMsg={};
function renderAccounts(){
 if(!AC)return;const box=$("#ac-list"),accs=AC.accounts||[];
 // summary and secret storage line
 const yt=accs.filter(a=>a.platform==="youtube").length,ig=accs.filter(a=>a.platform==="instagram").length,au=accs.filter(a=>a.mode==="auto"&&a.enabled).length;
 $("#ac-sum").textContent=accs.length?`${yt} YouTube, ${ig} Instagram, ${au} on Auto`:"no accounts yet";
 const sEl=$("#ac-store");sEl.replaceChildren();
 if(AC.secret_backend==="keychain")sEl.append("Tokens are kept in your Mac's Keychain. "+accs.length+" account"+(accs.length==1?"":"s")+" ("+yt+" YouTube, "+ig+" Instagram), "+au+" on Auto.");
 else{sEl.append(el("span",{class:"fmsg warn",text:"The Keychain is not available, so tokens are kept in files in the data folder (readable only by you). "}),accs.length+" account"+(accs.length==1?"":"s")+" ("+yt+" YouTube, "+ig+" Instagram), "+au+" on Auto.")}
 // cards
 const have=new Map([...box.querySelectorAll(":scope>.ac-card")].map(c=>[c.dataset.id,c]));
 const ids=new Set(accs.map(a=>a.id));for(const [id,c] of have)if(!ids.has(id)){c.remove();have.delete(id)}
 let prev=null;
 for(const a of accs){let c=have.get(a.id);
  if(!c){c=el("div",{class:"ac-card","data-id":a.id},el("div",{class:"ac-head",style:"display:flex;flex-direction:column;gap:10px"}));have.set(a.id,c)}
  renderHead(a,c.querySelector(".ac-head"));
  let set=c.querySelector(".ac-set");
  if(acOpen.has(a.id)){if(!set){c.append(buildSettings(a))}}else if(set)set.remove();
  if(prev?prev.nextElementSibling!==c:box.firstElementChild!==c)box.insertBefore(c,prev?prev.nextElementSibling:box.firstChild);prev=c}
 if(!accs.length&&!box.querySelector(".help.none"))box.replaceChildren(el("div",{class:"help none",text:"No accounts yet. Connect a YouTube channel or an Instagram account below."}));
 else if(accs.length)box.querySelectorAll(".help.none").forEach(x=>x.remove());
 renderYtAdd();renderIgAdd();renderOld()}

// ---- add a YouTube channel
const GUIDE_YT=[
 "Open console.cloud.google.com and sign in with the Google account that owns your channels.",
 "Create a new project (the project name at the top > New project). Any name works.",
 "APIs & Services > Library: search for YouTube Data API v3 and press Enable.",
 "APIs & Services > OAuth consent screen (in the newer console: Google Auth platform). User type External. Fill in the app name and your email, then add every Google account you will sign in with as a Test user.",
 "Press Publish app (Audience > Publish app, so it says In production). If you skip this, Google keeps the app in Testing and every YouTube login expires after 7 days, so you would have to reconnect each week. Google may say the app is unverified when you sign in: that is expected for your own app, choose Advanced and continue.",
 "Credentials > Create credentials > OAuth client ID > Application type: Desktop app > Create, then Download JSON.",
 "Upload that downloaded file below. It is checked, stored in your Keychain and not shown again."];
let ytReplace=false;
function renderYtAdd(){
 const body=$("#ac-yt-body"),has=!!(AC.google||{}).client_secret;
 if(body.dataset.has===String(has)&&body.dataset.rep===String(ytReplace)&&body.children.length)return;
 body.dataset.has=String(has);body.dataset.rep=String(ytReplace);body.replaceChildren();
 const guide=el("details",{},el("summary",{class:"help",style:"cursor:pointer",text:"Step by step: get a Google client file (once)"}),el("ol",{class:"ac-guide",style:"margin-top:8px"},...GUIDE_YT.map(t=>el("li",{text:t}))));
 guide.open=!has;
 const up=()=>{const fi=el("input",{type:"file",accept:".json,application/json",id:"ac-cs-file"}),btn=el("button",{class:"cbtn",type:"button",text:"Upload client_secret.json"}),m=el("span",{class:"cmsg"});
  btn.onclick=async()=>{const f=fi.files&&fi.files[0];if(!f){m.textContent="Choose the downloaded file first.";m.className="cmsg bad";return}
   if(f.size>16384){m.textContent="That file is too large for a client_secret.json.";m.className="cmsg bad";return}
   btn.disabled=true;m.textContent="Checking...";m.className="cmsg";
   try{const text=await f.text();const r=await post("/api/google/client-secret",{json:text});m.textContent="Stored (client "+r.client_id_tail+").";m.className="cmsg ok";ytReplace=false;toast("Google client file stored");await loadAccounts()}
   catch(e){m.textContent=e.message;m.className="cmsg bad"}finally{fi.value="";btn.disabled=false}};
  return el("div",{class:"inl"},fi,btn,m)};
 if(!has){body.append(el("div",{class:"help",text:"Connecting a channel needs a one-time Google client file. It takes about five minutes."}),guide,up())}
 else{
  body.append(el("div",{},el("a",{class:"cbtn",href:"/oauth/google/start?account=new",text:"Connect a YouTube channel",style:"display:inline-block;text-decoration:none"})),
   el("div",{class:"help",text:"Google will ask which channel; pick a brand channel to add it. Repeat for each channel."}),guide);
  const rp=el("button",{class:"cbtn sec",type:"button",text:ytReplace?"Cancel":"Replace the Google client file"});rp.onclick=()=>{ytReplace=!ytReplace;renderYtAdd()};
  body.append(el("div",{},rp));if(ytReplace)body.append(up())}}

// ---- add Instagram accounts
const GUIDE_IG=[
 "The Instagram account must be a Professional account: Instagram app > Settings > Account type and tools > Switch to professional > Creator.",
 "Create a Meta developer app at developers.facebook.com > My Apps > Create app, with the Instagram use case (Manage messaging & content on Instagram). The app needs a Business portfolio for the Unified login tab to show.",
 "Open Use cases > Customize > API setup with Unified login > Create new configuration > Edit permissions. Turn on instagram_content_publish (and instagram_manage_insights if you want stats), keep the ones it insists on, and set the access token expiration to Never if offered. Use this configuration.",
 "Under Generate access tokens press Add account and invite the Instagram account as an Instagram Tester. Accept it on instagram.com > Settings > Website permissions > Apps and websites > Tester Invites.",
 "Press Generate token next to the account (this is a system user token, set to Never expire). The token is shown once: copy it.",
 "Paste it below and press Connect. Then press Add next to each Instagram account you want to post to. Never paste the token anywhere else."];
let igFound=null,igTokenFor=null,igMsg={text:"",cls:""};
function foundList(connId,accts){
 const w=el("div",{});w.append(el("div",{class:"help",text:accts.length?"Instagram accounts this token can reach:":"This token does not reach any Instagram account. Check the permissions and that the account is a Professional account and an Instagram Tester."}));
 for(const x of accts){const b=el("button",{class:"cbtn",type:"button",text:"Add"});
  const row=el("div",{class:"found-row"},el("span",{text:"@"+String(x.username||x.id).replace(/^@/,"")}));
  if(x.added)row.append(el("span",{class:"help",text:"already added"}));
  else{b.onclick=async()=>{b.disabled=true;try{const r=await post("/api/instagram/add",{connection:connId,ig_user_id:x.id});x.added=true;toast("Added @"+String(x.username||x.id).replace(/^@/,""));acOpen.add(r.account.id);await loadAccounts()}catch(e){toast(e.message,true);b.disabled=false}};row.append(b)}
  w.append(row)}
 return w}
function openTokenBox(connId){igTokenFor=connId;renderIgAdd(true)}
function tokenForm(connId,label){
 const tok=el("input",{type:"password",class:"cp-in",style:"flex:1;min-width:220px",placeholder:"Paste the access token",autocomplete:"new-password",autocapitalize:"off",spellcheck:"false","data-lpignore":"true"});
 tok.value="";const btn=el("button",{class:"cbtn",type:"button",text:label}),m=el("span",{class:"cmsg"});
 const run=async()=>{const v=tok.value.trim();if(!v){m.textContent="Paste the token first.";m.className="cmsg bad";return}
  btn.disabled=true;m.textContent="Checking with Meta...";m.className="cmsg";
  try{const body={token:v};if(connId)body.connection=connId;const r=await post("/api/meta/connect",body);
   igFound={conn:r.connection,accounts:r.accounts||[]};igTokenFor=null;igMsg={text:connId?"Token replaced.":"Connected.",cls:"ok"};await loadAccounts();renderIgAdd(true)}
  catch(e){m.textContent=e.message;m.className="cmsg bad"}finally{tok.value="";btn.disabled=false}};
 btn.onclick=run;tok.addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();run()}});
 return el("div",{class:"inl"},tok,btn,m)}
function renderIgAdd(force){
 const body=$("#ac-ig-body"),conns=AC.connections||[];
 const sig=JSON.stringify([conns.map(c=>[c.id,c.state,c.days_left,c.accounts]),igFound,igTokenFor,igMsg]);
 const ae=document.activeElement;if(!force&&body.dataset.sig===sig)return;
 if(!force&&ae&&body.contains(ae)&&ae.tagName==="INPUT"&&ae.value)return; // never wipe a half typed token on a background refresh
 body.dataset.sig=sig;body.replaceChildren();
 const guide=el("details",{},el("summary",{class:"help",style:"cursor:pointer",text:"Step by step: get an Instagram access token (Unified login)"}),el("ol",{class:"ac-guide",style:"margin-top:8px"},...GUIDE_IG.map(t=>el("li",{text:t}))));
 guide.open=!conns.length;
 body.append(guide);
 if(igMsg.text){body.append(el("div",{class:"cmsg "+igMsg.cls,text:igMsg.text}))}
 body.append(el("div",{class:"help",text:"Paste a token to connect. It is checked against Meta, stored in your Keychain and never shown again."}),tokenForm(null,"Connect"));
 if(igFound&&igFound.conn){body.append(foundList(igFound.conn,igFound.accounts))}
 if(conns.length){
  body.append(el("h4",{text:"Connections",style:"margin:6px 0 0;font-size:13px;color:var(--dim);font-weight:600"}));
  for(const c of conns){
   const k=c.state==="connected"?"ok":c.state==="expired"?"bad":"warn";
   const row=el("div",{class:"conn-row"},el("b",{text:(c.label||"Connection")+" ("+c.id+")"}),el("span",{class:"badge "+k,text:c.state==="connected"?"connected":c.state==="expired"?"token expired":"not connected"}),
    el("span",{class:"help",text:(c.token_kind==="system_user"?"never expires":(c.days_left!=null?"~"+Number(c.days_left).toFixed(0)+" days left":"expiry unknown"))+(c.accounts&&c.accounts.length?" · used by "+c.accounts.map(id=>(acById(id)||{}).name||id).join(", "):" · no accounts added")}));
   const re=el("button",{class:"cbtn sec",type:"button",text:"Re-list accounts"}),rp=el("button",{class:"cbtn sec",type:"button",text:"Replace token"}),rm=el("button",{class:"cbtn dng",type:"button",text:"Remove"});
   re.onclick=async()=>{re.disabled=true;try{const r=await j("/api/meta/"+encodeURIComponent(c.id)+"/accounts");igFound={conn:c.id,accounts:r.accounts||[]};igMsg={text:"",cls:""};renderIgAdd(true)}catch(e){toast(e.message,true);re.disabled=false}};
   rp.onclick=()=>{igTokenFor=igTokenFor===c.id?null:c.id;renderIgAdd(true)};
   rm.onclick=async()=>{
    if(!confirm("Remove the connection "+(c.label||c.id)+"? Its token is deleted from the Keychain."))return;rm.disabled=true;
    try{await post("/api/meta/"+encodeURIComponent(c.id)+"/remove",{});toast("Connection removed");igFound=null;await loadAccounts()}
    catch(e){
     if(c.accounts&&c.accounts.length&&confirm("These accounts use that connection: "+c.accounts.map(id=>(acById(id)||{}).name||id).join(", ")+". Remove them too?")){
      try{await post("/api/meta/"+encodeURIComponent(c.id)+"/remove",{force:true});toast("Connection and accounts removed");igFound=null;await loadAccounts()}catch(e2){toast(e2.message,true);rm.disabled=false}}
     else{if(!(c.accounts&&c.accounts.length))toast(e.message,true);rm.disabled=false}}};
   row.append(re,rp,rm);body.append(row);
   if(igTokenFor===c.id){const f=tokenForm(c.id,"Save new token");f.style.padding="6px 0";body.append(f)}}}}

// ---- old token files
function renderOld(){
 const m=AC.migration||{},files=m.files_safe_to_delete_after_check||[],box=$("#ac-old"),body=$("#ac-old-body");
 box.hidden=!files.length;if(!files.length){body.replaceChildren();return}
 const sig=JSON.stringify(files);if(body.dataset.sig===sig)return;body.dataset.sig=sig;body.replaceChildren();
 const cmd="rm -- "+files.map(quoteSh).join(" ");
 const cp=el("button",{class:"cbtn sec",type:"button",text:"Copy command"});cp.onclick=async()=>{toast(await copyText(cmd)?"Command copied. Run it in Terminal yourself.":"Could not copy; select the text and copy it.",false)};
 body.append(el("div",{text:"Your tokens now live in the Keychain. These older copies are still on disk and can be deleted once every account above tests OK:"}),
  el("ul",{style:"margin:0;padding-left:18px;font-size:13px"},...files.map(f=>el("li",{text:f}))),
  el("div",{class:"help",text:"The clipper never deletes them for you. To delete them, run this in Terminal:"}),
  el("pre",{class:"codebox",text:cmd}),el("div",{},cp))}

$("#ac-diag").onclick=async()=>{const b=$("#ac-diag");b.disabled=true;msg("#ac-diag-msg","Collecting...");
 try{const r=await fetch("/api/diagnostics");if(!r.ok)throw new Error("HTTP "+r.status);const t=await r.text();
  if(await copyText(t)){msg("#ac-diag-msg","Copied (secrets removed)","ok");toast("Copied (secrets removed)")}else msg("#ac-diag-msg","Could not copy to the clipboard","bad")}
 catch(e){msg("#ac-diag-msg",e.message,"bad")}finally{b.disabled=false}};
route();
})();
"""


# ---------------------------------------------------------------------------------------------------------------
# Feed view: one clip at a time, vertical snap scroll. It reuses the review page's own functions and buttons
# (openPicker for "Post to...", the #list click handler for reject/restore) and never talks to the server itself.
# Every string from the data goes in with textContent (titles and premises are AI text) or through esc().

FEED_CSS = r"""
:root{--fbar:48px}
.brain{grid-template-columns:repeat(2,minmax(0,1fr))}
#fbar{display:none;position:fixed;top:0;left:0;right:0;height:var(--fbar);z-index:9;background:var(--bg);border-bottom:1px solid var(--line);padding:0 12px;gap:8px;align-items:center;overflow-x:auto;white-space:nowrap}
#fbar select{background:var(--field);color:var(--txt);border:1px solid var(--line);border-radius:999px;padding:5px 8px;font:inherit;font-size:13px;max-width:130px;flex:none}
#fbar .fc{color:var(--dim);font-size:12px;flex:none;margin-left:auto}
body.feed:not(.cp){overflow:hidden}
body.feed:not(.cp) header{display:none}
body.feed:not(.cp) #fbar{display:flex}
body.cp #list.feed,body.cp #fbar{display:none}
#list.feed{display:block;position:fixed;top:var(--fbar);left:0;right:0;bottom:0;max-width:none;margin:0;padding:0;gap:0;overflow-y:auto;scroll-snap-type:y mandatory;overscroll-behavior:contain;background:#000;z-index:8}
#list.feed .slide{height:calc(100vh - var(--fbar));height:calc(100dvh - var(--fbar));scroll-snap-align:start;scroll-snap-stop:always;border:0;border-radius:0;box-shadow:none;background:#000;flex-direction:row;justify-content:center;align-items:center;gap:22px;padding:8px 16px;position:relative;overflow:hidden}
.slide .stage{position:relative;height:100%;aspect-ratio:9/16;max-width:100%;background:#0a0c10;border-radius:14px;overflow:hidden;flex:none;cursor:pointer}
.slide .stage video{width:100%;height:100%;max-height:none;aspect-ratio:auto;object-fit:contain;display:block;background:#000}
.slide .stage .prog{position:absolute;left:0;bottom:0;height:3px;width:0;background:var(--acc);pointer-events:none}
.slide .stage .pz{position:absolute;inset:0;display:none;align-items:center;justify-content:center;font-size:54px;color:#fffc;pointer-events:none;text-shadow:0 2px 12px #000}
.slide .stage.paused .pz{display:flex}
.slide .stage .mt{position:absolute;top:10px;right:10px;border:0;border-radius:999px;background:#000a;color:#fff;font:inherit;font-size:12px;padding:5px 10px;cursor:pointer}
.slide .novid{height:100%;width:100%;max-height:none}
.slide .ov{width:360px;max-width:100%;max-height:100%;overflow:auto;display:flex;flex-direction:column;gap:10px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px}
.slide .ft{margin:0;font-size:17px;line-height:1.3;font-weight:650;overflow-wrap:anywhere}
.slide .fp{color:var(--dim);font-size:13px;overflow-wrap:anywhere}
.slide .ov .meta{margin:0}
.slide .ov .row .b,.slide .ov .row .lnk{flex:1 1 auto}
.slide .ov .row{align-items:stretch}
.slide .kp{background:var(--acc-bg);color:var(--acc-text)}
@media(max-width:820px){
 #list.feed .slide{padding:8px 16px;display:block}
 .slide .stage{width:100%;height:100%;aspect-ratio:auto;max-width:none}
 .slide .ov{--txt:#eef0f6;--dim:#b9bfd0;--chip:#ffffff22;--line:#ffffff2a;position:absolute;left:16px;right:16px;bottom:8px;width:auto;max-height:58%;border:0;border-radius:0 0 14px 14px;padding:44px 12px 12px;gap:7px;background:linear-gradient(transparent,#000d 34%,#000f);pointer-events:none}
 .slide .ov>*{pointer-events:auto}
 #fbar{gap:6px;padding:0 8px;scrollbar-width:none}#fbar::-webkit-scrollbar{display:none}
 #fbar select{max-width:94px;font-size:12px;padding:5px 6px}
 #fbar .seg2 button{padding:6px 10px}
 .slide .ft{font-size:15px}
 .slide .ov .brain{grid-template-columns:repeat(3,minmax(0,1fr));gap:3px 8px}
 .slide .ov .bz{font-size:10px;gap:4px}
 .slide .ov .row .b,.slide .ov .row .lnk{padding:8px 6px;font-size:13px}
}
"""

FEED_HTML = r"""<div id="fbar" role="toolbar" aria-label="Feed controls"><span class="seg2"><button type="button" data-view="grid">Grid</button><button type="button" data-view="feed">Feed</button></span>
<select id="fstat" title="Status"></select><select id="fnich" title="Niche"></select>
<select id="fsort" title="Sort"><option value="brain">Brain score</option><option value="score">AI score</option><option value="new">Newest</option></select>
<span class="fc" id="fcnt"></span></div>"""

FEED_JS = r"""
(()=>{
const list=document.getElementById("list"),bar=document.getElementById("fbar");
const mk=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
let slides=[],idx=0,curId="",muted=true,io=null;
const fstat=document.getElementById("fstat"),fnich=document.getElementById("fnich"),fsort=document.getElementById("fsort"),fcnt=document.getElementById("fcnt");
fsort.value=feedSort;
fsort.onchange=()=>{feedSort=fsort.value;saveF();render()};
fnich.onchange=()=>{nicheF=fnich.value;saveF();render()};
fstat.onchange=()=>{cur=fstat.value;location.hash=cur;lastSig="";showN=PAGE_N;load(true)};
function ensureSrc(v){if(v&&!v.getAttribute("src")&&v.dataset.src){v.preload="auto";v.src=v.dataset.src}}
function vidOf(i){return slides[i]?slides[i].querySelector("video"):null}
function setCount(){fcnt.textContent=slides.length?(idx+1)+" / "+slides.length:"0"}
function activate(i){if(i<0||i>=slides.length)return;idx=i;curId=slides[i].dataset.id;
 slides.forEach((s,k)=>{const v=s.querySelector("video");if(!v)return;
  if(k===i){ensureSrc(v);v.muted=muted;const p=v.play();if(p&&p.catch)p.catch(()=>{})}else if(!v.paused)v.pause()});
 ensureSrc(vidOf(i+1));setCount()}
window.feedSync=(shown,filtered)=>{
 const opt=(v,t,sel)=>{const o=document.createElement("option");o.value=v;o.textContent=t;o.selected=sel;return o};
 fstat.replaceChildren(...TABS.map(([k,l])=>opt(k,l+" ("+(counts[k]||0)+")",k===cur)));
 fnich.replaceChildren(...[...document.getElementById("nich").options].map(o=>opt(o.value,o.textContent,o.value===nicheF)));
 fsort.value=feedSort;
 if(view==="feed")fcnt.textContent=shown.length?(idx+1)+" / "+shown.length:"0"};
window.feedStop=()=>{if(io){io.disconnect();io=null}list.querySelectorAll("video").forEach(v=>{v.pause();v.removeAttribute("src");v.load()});slides=[]};
function toggle(v){if(!v)return;if(v.paused){const p=v.play();if(p&&p.catch)p.catch(()=>{})}else v.pause()}
function setMuted(m){muted=m;list.querySelectorAll("video").forEach(v=>v.muted=m);list.querySelectorAll(".mt").forEach(b=>b.textContent=m?"Sound off (m)":"Sound on (m)")}
function slide(c){
 const base="/media/"+encodeURIComponent(c.id),can=["pending","rejected","failed"].includes(c.status),vid=c.status!=="skipped";
 const s=mk("div","card slide"+(c.banger?" banger":"")+(c.sensitive?" sens":""));
 s.dataset.id=c.id;s.dataset.sens=c.sensitive?(c.sensitive_reason||"flagged"):"";
 const st=mk("div","stage");
 if(vid){const v=document.createElement("video");v.className="vid";v.muted=muted;v.loop=true;v.playsInline=true;v.preload="none";v.poster=base+"/thumb.jpg";v.dataset.src=base+"/clip.mp4";
  const pr=mk("i","prog"),pz=mk("div","pz","▶"),mt=mk("button","mt",muted?"Sound off (m)":"Sound on (m)");mt.type="button";
  v.addEventListener("timeupdate",()=>{pr.style.width=(v.duration?v.currentTime/v.duration*100:0)+"%"});
  v.addEventListener("pause",()=>st.classList.add("paused"));v.addEventListener("play",()=>st.classList.remove("paused"));
  st.classList.add("paused");
  mt.onclick=e=>{e.stopPropagation();setMuted(!muted)};
  st.onclick=e=>{if(e.target===mt)return;if(!v.getAttribute("src"))ensureSrc(v);toggle(v)};
  st.append(v,pz,pr,mt)}
 else st.append(mk("div","novid","no video (skipped)"));
 const ov=mk("div","ov");
 ov.append(mk("h2","ft",c.title||""));
 if(c.hook)ov.append(mk("div","fp",(c.premise?"Premise: ":"Hook: ")+c.hook));
 const meta=mk("div","meta");
 if(c.banger)meta.append(mk("span","fire","🔥 BANGER"));
 meta.append(mk("span","who",(c.star?"⭐ ":"")+(c.display_name||c.channel||"")));
 const sc=mk("span","chip","score "+(c.score!=null?Number(c.score).toFixed(1):"?"));meta.append(sc);
 const bb=document.createElement("span");bb.style.display="contents";bb.innerHTML=brainBadges(c);meta.append(bb);
 if(c.duration)meta.append(mk("span","",Math.round(c.duration)+" s"));
 ov.append(meta);
 const extra=document.createElement("div");extra.style.display="contents";extra.innerHTML=brainHtml(c)+sensesHtml(c);ov.append(extra);
 if(c.sensitive)ov.append(mk("div","warnb","⚠️ REVIEW: "+(c.sensitive_reason||"flagged")));
 if(c.error)ov.append(mk("div","err",c.error));
 const pc=document.createElement("div");pc.style.display="contents";pc.innerHTML=postChips(c);ov.append(pc);
 const row=mk("div","row");
 if(vid&&c.status!=="uploading"){const b=mk("button","b post","Post to…");b.dataset.a="postto";row.append(b)}
 if(c.status==="pending"||c.status==="failed"){const b=mk("button","b rej","Reject");b.dataset.a="reject";row.append(b)}
 if(c.status==="rejected"||c.status==="failed"){const b=mk("button","b","Restore");b.dataset.a="restore";row.append(b)}
 const kp=mk("button","b kp","Keep ↓");kp.type="button";kp.onclick=()=>go(1);row.append(kp);
 if(vid){const a=mk("a","lnk","Open");a.href=base+"/clip.mp4";a.target="_blank";a.rel="noopener";row.append(a)}
 ov.append(row);s.append(st,ov);return s}
window.feedRender=(shown,filtered)=>{
 const keepId=curId,keepIdx=idx;
 if(io){io.disconnect();io=null}
 list.querySelectorAll("video").forEach(v=>v.pause());
 list.replaceChildren();slides=[];
 if(!shown.length){list.append(mk("div","empty",filtered?"No clips match these filters.":"Nothing here."));fcnt.textContent="0";return}
 for(const c of shown.slice(0,300)){const s=slide(c);slides.push(s);list.append(s)}
 let ti=slides.findIndex(s=>s.dataset.id===keepId);if(ti<0)ti=Math.min(keepIdx,slides.length-1);
 list.style.scrollSnapType="none";list.scrollTop=ti*list.clientHeight;
 io=new IntersectionObserver(es=>{for(const e of es){
   if(e.isIntersecting&&e.intersectionRatio>=.6)activate(slides.indexOf(e.target));
   else if(!e.isIntersecting){const v=e.target.querySelector("video");if(v&&!v.paused)v.pause()}}},{root:list,threshold:[0,.6]});
 slides.forEach(s=>io.observe(s));
 requestAnimationFrame(()=>{list.style.scrollSnapType="";activate(ti)})};
function go(d){if(!slides.length)return;const n=Math.max(0,Math.min(slides.length-1,idx+d));slides[n].scrollIntoView({behavior:"smooth",block:"start"})}
document.addEventListener("keydown",e=>{
 if(view!=="feed"||document.body.classList.contains("cp")||e.metaKey||e.ctrlKey||e.altKey)return;
 const t=(e.target&&e.target.tagName)||"";if(t==="INPUT"||t==="TEXTAREA"||t==="SELECT")return;
 if(popId)return;
 const k=e.key;
 if(k==="ArrowDown"||k==="j"){e.preventDefault();go(1)}
 else if(k==="ArrowUp"||k==="k"){e.preventDefault();go(-1)}
 else if(k===" "){if(t==="BUTTON"||t==="A")return;e.preventDefault();toggle(vidOf(idx))}
 else if(k==="m"){setMuted(!muted)}
 else if(k==="Escape"){setView("grid")}});
document.addEventListener("visibilitychange",()=>{if(document.hidden)list.querySelectorAll("video").forEach(v=>v.pause())});
window.addEventListener("hashchange",()=>{if(document.body.classList.contains("cp"))list.querySelectorAll("video").forEach(v=>v.pause())});
})();
"""
