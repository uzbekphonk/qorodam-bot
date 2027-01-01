"""Konkurs g'olibi posti: python tools/make_golib.py <kvitansiya.png> <xabar.png>
Kvitansiya oldindan qirqilgan bo'lsin (karta/hisob raqamlari va familiyalarsiz)."""
import asyncio, base64, os, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, "webapp/index.html"), encoding="utf-8").read()
scene = html[html.index("/* ---------- qor odam (SVG)"):html.index("/* ---------- bayram mushakbozligi (31")] if "/* ---------- qor odam (SVG)" in html \
    else html[html.rindex("\n", 0, html.index("const SCALES")):html.index("/* ---------- bayram mushakbozligi (31")]
NAME = ("Rayhona", "Hakimjonova")
TXT = {"": ("KONKURS GʻOLIBI", "1-oʻrin · sovgʻa topshirildi"), ".ru": ("ПОБЕДИТЕЛЬ КОНКУРСА", "1-е место · приз вручён"),
       ".en": ("CONTEST WINNER", "1st place · prize delivered")}
uri = lambda p: "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()
PAGE = """<meta charset=utf8><style>*{margin:0;box-sizing:border-box}body{width:1080px;height:1350px;overflow:hidden;position:relative;
background:linear-gradient(#071230,#122a62 60%,#1d4390);font-family:Nunito,"DejaVu Sans",sans-serif;color:#fff}
canvas{position:absolute;inset:0}#s{position:absolute;left:215px;top:470px;width:650px;height:682px;overflow:visible}
.h{position:absolute;top:66px;width:100%;text-align:center}.h b{display:inline-block;background:#e8394a;border-radius:22px;padding:14px 34px;font-size:40px;letter-spacing:2px}
.h h1{font-size:88px;line-height:1.08;font-weight:900;color:#ffcf3f;margin-top:24px;letter-spacing:-1px}.h p{font-size:38px;font-weight:800;margin-top:16px}
.r{position:absolute;left:60px;bottom:48px;width:960px;background:#fff;border-radius:28px;padding:20px 24px;box-shadow:0 18px 50px rgba(0,0,0,.45)}.r img{width:100%;display:block}
.m{position:absolute;right:50px;bottom:276px;width:440px;border-radius:30px;overflow:hidden;background:#262628;padding:14px 18px;box-shadow:0 10px 30px rgba(0,0,0,.45)}.m img{width:100%;display:block}</style>
<canvas id=c width=1080 height=1350></canvas><svg id=s viewBox="0 0 400 420"></svg>
<div class=h><b>@T</b><h1>@N</h1><p>@P</p></div><div class=r><img src="@R"></div><div class=m><img src="@M"></div><script>{@S
document.getElementById("s").innerHTML=scene({stage:5,progress:0,newYear:0});
let q=11;const R=()=>(q=(q*16807)%2147483647)/2147483647,c=document.getElementById("c").getContext("2d"),C=["#ffd45e","#ff6b81","#6fd3ff","#8cf5b5","#d6a4ff"];
for(let i=0;i<170;i++){const X=R()*1080,Y=R()*1000;if(Y<450&&X>150&&X<930)continue;c.save();c.translate(X,Y);c.rotate(R()*6);c.globalAlpha=.55+.4*R();c.fillStyle=C[i%5];c.fillRect(0,0,8+R()*9,16+R()*12);c.restore()}
}</script>"""
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); pg = await b.new_page(viewport={"width": 1080, "height": 1350})
        pg.on("pageerror", lambda e: print("JS:", e))
        for k, (h, p) in TXT.items():
            s = PAGE
            for a, v in (("@T", h), ("@N", "<br>".join(NAME)), ("@P", p), ("@R", uri(sys.argv[1])), ("@M", uri(sys.argv[2])), ("@S", scene)): s = s.replace(a, v, 1)
            await pg.set_content(s); await pg.wait_for_timeout(300)
            await pg.screenshot(path=os.path.join(ROOT, f"announcements/golib{k}.png"))
        await b.close()
asyncio.run(main())
