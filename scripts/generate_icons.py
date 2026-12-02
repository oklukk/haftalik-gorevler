"""Build PNGs from the approved SVG using optional cloud QA tools, not app deps.

Run: python3 scripts/generate_icons.py [--check]
Requires the same Python Playwright/system Chromium used by browser tests.
No downloads or network services are used. Source paths/gradient stay untouched.
"""
import argparse
from pathlib import Path
from xml.etree import ElementTree as ET
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CREAM = '#FAF9F4'
MASKABLE_SCALE = .76


def svg_for_png(source, size, maskable=False):
    if not maskable:
        return source.replace('width="44" height="44"', f'width="{size}" height="{size}"', 1)
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    original = ET.fromstring(source)
    canvas = ET.Element('{http://www.w3.org/2000/svg}svg', {
        'width': str(size), 'height': str(size), 'viewBox': '0 0 44 44'})
    ET.SubElement(canvas, '{http://www.w3.org/2000/svg}rect',
                  {'width': '44', 'height': '44', 'fill': CREAM})
    group = ET.SubElement(canvas, '{http://www.w3.org/2000/svg}g', {
        'transform': f'translate(22 22) scale({MASKABLE_SCALE}) translate(-22 -22)'})
    # The maskable canvas owns the full-square cream background; carry over
    # every symbol/gradient node verbatim, without the rounded source tile.
    group.extend(child for child in original if child.tag.rsplit('}', 1)[-1] != 'rect')
    return ET.tostring(canvas, encoding='unicode')


def render(page, source, size, maskable=False):
    page.set_viewport_size({'width': size, 'height': size})
    # Opaque cream also fills the SVG's rounded corners for OS-applied masks.
    page.set_content(f'<style>body{{margin:0;background:{CREAM}}}svg{{display:block}}</style>'
                     + svg_for_png(source, size, maskable))
    return page.screenshot()


def generate(check=False):
    source = (ROOT / 'icons/icon.svg').read_text()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='/usr/bin/chromium', headless=True,
                                    args=['--no-sandbox'])
        page = browser.new_page(device_scale_factor=1)
        for filename, size, maskable in [('icon-192.png', 192, False),
                ('icon-512.png', 512, False), ('apple-touch-icon.png', 180, False),
                ('maskable-512.png', 512, True)]:
            data = render(page, source, size, maskable)
            target = ROOT / 'icons' / filename
            if check:
                assert target.read_bytes() == data, f'Regenerate {filename} from icon.svg'
            else:
                target.write_bytes(data)
            print(f'{"CHECK" if check else "BUILD"}: {filename}, {size}×{size}')
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    generate(parser.parse_args().check)
