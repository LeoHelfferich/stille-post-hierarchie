import sys, os, time
from playwright.sync_api import sync_playwright
html, w, h = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); ts = [float(x) for x in sys.argv[4:]]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--allow-file-access-from-files'])
    pg = b.new_page(viewport={'width': w, 'height': h}); pg.on('pageerror', lambda e: print('ERR', e))
    pg.goto('file://' + os.path.abspath(html)); pg.wait_for_function('window.ready === true', timeout=20000)
    for t in ts:
        pg.evaluate(f'window.render({t})'); pg.screenshot(path=f'/tmp/snap_{os.path.basename(html)}_{t}_{int(time.time())%100000}.png')
    b.close()
