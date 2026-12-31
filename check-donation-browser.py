"""FIN-05 smoke test. Run with Python Playwright and Chrome. No live requests."""
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
PUBLIC = set((ROOT / 'public-www.txt').read_text().splitlines())
SITE = 'https://www.bringupus.org'
PORTAL = 'https://member.bringupus.org'


def intercept(route):
    request = route.request
    url = urlsplit(request.url)
    name = url.path.lstrip('/')
    if request.method == 'GET' and request.url.startswith(SITE + '/') and name in PUBLIC:
        if name.endswith(('.html', '.js', '.css')):
            return route.fulfill(path=ROOT / name)
    if request.is_navigation_request() and request.url.startswith(PORTAL + '/'):
        return route.fulfill(content_type='text/html', body='<main>Portal fixture</main>')
    return route.abort()


def check(page, name, lang, selector, toggle=False):
    start = ('ko' if lang == 'en' else 'en') if toggle else lang
    page.goto(f'{SITE}/{name}?lang={start}')
    if toggle:
        page.locator(f'[data-language="{lang}"]').click()
    expected = f'{PORTAL}/?lang={lang}#donate'
    assert page.locator('html').get_attribute('lang') == lang, (name, lang)
    links = page.locator(selector)
    assert links.count(), (name, selector)
    for link in links.all():
        assert link.get_attribute('href') == expected, (name, lang, link.get_attribute('href'))
    links.first.click()
    page.wait_for_url(expected)
    assert page.locator('main').inner_text() == 'Portal fixture'


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page(service_workers='block', viewport={'width': 1440, 'height': 900})
    page.set_default_timeout(4500)
    page.route('**/*', intercept)
    for language in ('ko', 'en'):
        for section in ('index', 'members', 'join', 'mission', 'team', 'work'):
            check(page, section + '.html', language, 'a.give-now', toggle=True)
        guide = 'give-ko.html' if language == 'ko' else 'give.html'
        check(page, guide, language, 'a.cta[href*="#donate"]')
        print('PASS FIN-05 Chrome donation navigation', language)
    page.set_viewport_size({'width': 390, 'height': 844})
    for language in ('ko', 'en'):
        check(page, 'index.html', language, 'a.give-now', toggle=True)
        print('PASS FIN-05 narrow screen donation navigation', language)
    browser.close()
