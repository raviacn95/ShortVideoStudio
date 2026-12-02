from playwright.sync_api import sync_playwright

html = """
<!DOCTYPE html>
<html>
<head><script src="https://js.puter.com/v2/"></script></head>
<body>
<script>
    async function gen() {
        try {
            const img = await puter.ai.txt2img("Studio Ghibli anime style illustration of an airplane wing in flight, golden hour sky, vibrant watercolor", { model: "flux-schnell" });
            return img.src;
        } catch(e) {
            return "ERR: " + e.message;
        }
    }
</script>
</body>
</html>
"""

def main():
    print("Testing Puter.js in Playwright...")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html)
        res = page.evaluate("gen()")
        print("Result length:", len(str(res)))
        print("Result prefix:", str(res)[:80])
        browser.close()

if __name__ == "__main__":
    main()
