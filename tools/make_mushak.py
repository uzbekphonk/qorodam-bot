"""Mushakbozlik posti rasmlari (3 tilda): python tools/make_mushak.py"""
import asyncio, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
html = open(os.path.join(ROOT, "webapp/index.html"), encoding="utf-8").read()
A = html.index("/* ---------- qor odam (SVG) ---------- */") if "/* ---------- qor odam (SVG) ---------- */" in html else html.rindex("\n", 0, html.index("const SCALES"))
scene = html[A:html.index("/* ---------- bayram mushakbozligi (31")]
TXT = {"": ("Bayramingiz bilan!", "Biz bilan boʻlgan barchaga rahmat!"),
       ".ru": ("С праздником!", "Спасибо всем, кто был с нами!"),
       ".en": ("Happy New Year!", "Thank you for being with us!")}
PAGE = """<meta charset=utf8><style>*{margin:0;box-sizing:border-box}body{width:1080px;height:1350px;overflow:hidden;position:relative;
background:linear-gradient(#071230,#122a62 60%%,#1d4390);font-family:Nunito,"DejaVu Sans",sans-serif;color:#fff;text-align:center}
canvas{position:absolute;inset:0}#s{position:absolute;left:90px;top:455px;width:900px;height:945px;overflow:visible}
h1{position:absolute;top:70px;width:100%%;font-size:92px;font-weight:900;color:#ffcf3f;letter-spacing:-2px}
p{position:absolute;top:212px;width:100%%;font-size:47px;font-weight:800}</style>
<canvas id=c width=1080 height=1350></canvas><svg id=s viewBox="0 0 400 420"></svg><h1>%s</h1><p>%s</p><script>{%s
document.getElementById("s").innerHTML=scene({stage:5,progress:0,newYear:0});
let q=7;const R=()=>(q=(q*16807)%%2147483647)/2147483647,c=document.getElementById("c").getContext("2d");c.lineCap="round";c.globalCompositeOperation="lighter";
for(const [x,y,r,a,b] of [[190,480,200,"#ff6b81","#ffd45e"],[880,500,205,"#6fd3ff","#ffffff"],[560,400,130,"#ffd45e","#ffa94d"],[930,790,130,"#8cf5b5","#d6a4ff"],[110,850,120,"#d6a4ff","#ffffff"]])
 for(let i=0;i<150;i++){const t=R()*6.283,v=r*(i%%3?.55+.45*Math.sqrt(R()):.35*R()+.15),l=v*.17;c.strokeStyle=i%%4?a:b;c.lineWidth=2+3*R();c.globalAlpha=.55+.45*R();
  c.beginPath();c.moveTo(x+Math.cos(t)*v,y+Math.sin(t)*v+v*v*.0004);c.lineTo(x+Math.cos(t)*(v-l),y+Math.sin(t)*(v-l));c.stroke()}
}</script>"""
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); pg = await b.new_page(viewport={"width": 1080, "height": 1350})
        pg.on("pageerror", lambda e: print("JS:", e))
        for k, (h, p) in TXT.items():
            await pg.set_content(PAGE % (h, p, scene)); await pg.evaluate("document.fonts.ready"); await pg.wait_for_timeout(300)
            await pg.screenshot(path=os.path.join(ROOT, f"announcements/mushak{k}.png"))
        await b.close()
asyncio.run(main())
