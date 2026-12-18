"""Generate public launch media from the built site and fictional fixtures only."""
from pathlib import Path
import subprocess
import os
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "launch-media"
OUT.mkdir(exist_ok=True)
SITE = (ROOT / "_site").as_uri()
shots = []


def shot(name, anchor=None):
    if anchor:
        page.locator(anchor).first.evaluate("e => e.scrollIntoView({block:'start', behavior:'instant'})")
    page.evaluate("document.fonts.ready")
    path = OUT / (name + ".png")
    page.screenshot(path=str(path), animations="disabled")
    shots.append(path)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
    page = browser.new_page(viewport={"width": 1270, "height": 760}, reduced_motion="reduce")
    page.goto(SITE + "/index.html")
    page.evaluate("""() => {
      const icon = document.createElement('img');
      icon.src = 'wolf.png';
      icon.style = 'width:174px;height:190px';
      document.body.replaceChildren(icon);
      document.body.style = 'display:grid;place-items:center;width:240px;height:240px;min-height:0;margin:0';
    }""")
    page.evaluate("document.images[0].decode()")
    page.screenshot(path=str(OUT / "logo.png"), clip=dict(x=0,y=0,width=240,height=240))
    page.reload()
    shot("01-overview")
    page.get_by_role("link", name="Start a free challenge").click()
    expect(page.locator("#case-title")).to_have_text("The Critical Security Patch")
    shot("02-challenge")
    for button in page.locator("#reads button").all():
        button.click()
    shot("03-evidence", "#work")
    page.click('[data-action="window"]')
    for host in "ab":
        for op in ("snapshot", "drain", "patch", "restart", "check", "join"):
            page.click(f'[data-action="{op}-web-{host}"]')
            if op in ("drain", "join"):
                shot(f"step-{host}-{op}", "#case-title")
    page.click("#verify")
    expect(page.locator("#verdict")).to_have_text("Verified · 100/100")
    shot("05-result", "#review")
    with page.expect_download() as downloaded:
        page.click("#card")
    assert downloaded.value.path().read_bytes().startswith(b"\x89PNG")
    page.click("#continue-lab")
    expect(page.locator("#case-title")).not_to_have_text("The Critical Security Patch")
    page.goto(SITE + "/demo.html#infra")
    page.locator("#infra").wait_for()
    shot("04-infrastructure", "#infra")
    browser.close()

# Five gallery captures plus intermediate states. Hold each frame for reading.
captions = [
    "Vargr Labs   /   Practice before production",
    "Two servers need a patch. Can checkout stay online?",
    "Check the evidence and available capacity.",
    "Take one server out of rotation.",
    "Check the new build before returning it to service.",
    "Repeat the change on the second server.",
    "Both servers are back. Is checkout healthy?",
    "Verify recovery and review your decisions.",
    "Explore how infrastructure failures spread.",
    "Try a free lab at vargr-labs.pages.dev",
]
frames = shots + [shots[0]]
durations = [5,7,7,5,6,5,5,8,6,6]
manifest = "".join(f"file '{p.name}'\nduration {d}\n" for p,d in zip(frames,durations))
(OUT / "slides.txt").write_text(manifest + "file '01-overview.png'\n")
filters = ["fps=24", "pad=1280:840:5:0:color=0x050a14"]
start = 0
for caption,duration in zip(captions,durations):
    filters.append(f"drawtext=text='{caption}':fontcolor=0x41e7ff:fontsize=31:x=(w-text_w)/2:y=785:enable='between(t,{start},{start+duration-0.01})'")
    start += duration
common = ["ffmpeg","-v","error","-y","-f","concat","-i","slides.txt"]
subprocess.run(common + ["-vf",",".join(filters),"-t","60","-pix_fmt","yuv420p","-c:v","libx264","-movflags","+faststart","vargr-labs.mp4"],cwd=OUT,check=True)
subprocess.run(["ffmpeg","-v","error","-y","-ss","17","-i","vargr-labs.mp4","-t","28","-vf","setpts=PTS/4,fps=4,scale=640:-1","-loop","0","patch.gif"],cwd=OUT,check=True)
