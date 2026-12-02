from playwright.sync_api import sync_playwright

html = """<!DOCTYPE html>
<html>
<head>
<script src="https://unpkg.com/roughjs@4.6.6/bundled/rough.js"></script>
</head>
<body style="margin:0; background:#F5F2EB;">
  <svg id="s" width="500" height="500"></svg>
  <script>
    window.onload = () => {
      const rc = rough.svg(document.getElementById('s'));
      document.getElementById('s').appendChild(rc.circle(250, 250, 200, {fill: '#D97757', roughness: 2}));
      window.isReady = true;
    };
  </script>
</body>
</html>"""

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={'width': 500, 'height': 500})
    page.set_content(html, wait_until='networkidle')
    page.wait_for_function("() => window.isReady === true")
    page.screenshot(path='test_rough.png')
    b.close()
print("Saved test_rough.png")
