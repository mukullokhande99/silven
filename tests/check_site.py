"""Optional browser smoke checks; requires Python Playwright and Chromium."""
# SPDX-License-Identifier: Apache-2.0
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import sys
import threading
from urllib.parse import urlsplit, unquote


DOCS=Path(__file__).resolve().parents[1]/"docs"

class Links(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links=[]
        self.ids=set()
        self.feed(path.read_text())
    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if "id" in attrs:
            assert attrs["id"] not in self.ids
            self.ids.add(attrs["id"])
        for k in ("href","src"):
            if k in attrs:self.links.append(attrs[k])

count=0
for file in DOCS.glob("*.html"):
    for link in Links(file).links:
        u=urlsplit(link)
        if u.scheme or u.netloc:continue
        dest=file.parent/unquote(u.path) if u.path else file
        assert dest.is_file(), (file,link)
        if u.fragment:assert u.fragment in Links(dest).ids,(file,link)
        count+=1
print(f"{count} local link/anchor/asset references passed")
if "--links-only" in sys.argv:
    sys.exit(0)

from playwright.sync_api import sync_playwright

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(DOCS))) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}"
    with sync_playwright() as pw:
        kwargs={"headless":True}
        if os.environ.get("CHROMIUM_PATH"):kwargs["executable_path"]=os.environ["CHROMIUM_PATH"]
        browser=pw.chromium.launch(**kwargs)
        page=browser.new_page(viewport={"width":1280,"height":900})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(base+"/index.html")
        page.get_by_role("link",name="Try Silven").click()
        for example,expected in (("first","i32: 42"),("bindings","i32: 42"),("loop","i32: 55"),
                ("recursion","i32: 120"),("wide","i32: 1"),("overflow","T_OVERFLOW"),("typeError","E_TYPE")):
            page.locator("#example").select_option(example)
            page.get_by_role("button",name="Run code").click()
            page.wait_for_function("(x)=>document.querySelector('#result').textContent.includes(x)",arg=expected)
        page.get_by_role("textbox",name="Silven source code").fill("fn main()->i32{return 73;}")
        page.get_by_role("button",name="Run code").click()
        page.wait_for_function("document.querySelector('#result').textContent==='i32: 73'")
        page.get_by_role("textbox",name="Silven source code").fill("fn main()->i32{while(true){}return 0;}")
        page.get_by_role("button",name="Run code").click()
        page.wait_for_function("document.querySelector('#result').textContent.includes('P_LIMIT')")
        page.get_by_role("button",name="Reset example").click()
        assert page.locator("#status").inner_text()=="Ready"
        page.goto(base+"/learn.html")
        page.get_by_role("link",name="Run this example").click()
        assert page.locator("#example").input_value()=="first"
        for width in (1280,390):
            page.set_viewport_size({"width":width,"height":900})
            for name in ("index.html","learn.html","playground.html"):
                page.goto(base+"/"+name)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width,name)
        assert not errors,errors
        browser.close()
    server.shutdown()
print("Chromium: seven examples, editing, resource limit, reset, guide link and desktop/mobile layout passed")
