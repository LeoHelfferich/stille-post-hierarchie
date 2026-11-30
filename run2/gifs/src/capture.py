"""Render an HTML page frame-by-frame (window.render(t)) with headless Chrome, then encode GIF via ffmpeg palettegen."""
import sys, os, subprocess, shutil, json
from playwright.sync_api import sync_playwright

def capture(html, out_gif, w, h, fps, dur, previews=(), colors=256, scale=None, pfx=''):
    tmp = out_gif + ".frames"
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    n = int(round(fps * dur))
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome',
                              args=['--allow-file-access-from-files', '--force-color-profile=srgb'])
        pg = b.new_page(viewport={'width': w, 'height': h}, device_scale_factor=1)
        pg.goto('file://' + os.path.abspath(html))
        pg.wait_for_function('window.ready === true', timeout=30000)
        for i in range(n):
            t = i / fps
            pg.evaluate(f'window.render({t})')
            pg.screenshot(path=f'{tmp}/f{i:04d}.png')
        b.close()
    prev_dir = os.path.join(os.path.dirname(out_gif), 'frames_preview')
    base = os.path.splitext(os.path.basename(out_gif))[0]
    for s in previews:
        i = min(n - 1, int(s * fps))
        shutil.copy(f'{tmp}/f{i:04d}.png', f'{prev_dir}/{pfx}{base}_t{s:04.1f}s.png')
    vf = f"fps={fps}" + (f",scale={scale}:-1:flags=lanczos" if scale else "")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', f'{tmp}/f%04d.png',
        '-filter_complex', f"[0:v]{vf},split[a][b];[a]palettegen=max_colors={colors}:stats_mode=full[p];[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle",
        '-loop', '0', out_gif], check=True)
    if not os.environ.get('KEEP'): shutil.rmtree(tmp)
    print(out_gif, n, 'frames', round(os.path.getsize(out_gif) / 1e6, 2), 'MB')

if __name__ == '__main__':
    a = json.loads(sys.argv[1])
    capture(**a)
