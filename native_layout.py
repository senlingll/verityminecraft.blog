"""在构建期把已有的原生广告放在完整内容区之后。"""
import re
from pathlib import Path

UNIT = re.compile(
    r'<script\b[^>]*src="https://(?:pl\d+\.profitableratecpmnetwork\.com/[0-9a-f]{32}/invoke\.js|bauval\.org/21/[0-9a-f]{32})"[^>]*></script>\s*'
    r'<div id="container-[0-9a-f]{32}"></div>'
)
SHELL = re.compile(
    r'<(section|aside|div) class="[^"]*\b(?:native-ad-slot|ad-slot)\b[^"]*"[^>]*>\s*(?:<p class="ad-label">[^<]+</p>\s*)?(?:@UNIT@)?\s*</\1>'
)
EXCLUDE = re.compile(r'/(?:404|privacy(?:-policy)?|terms(?:-of-service)?|about|contact|auth[-_]callback|login|refund|my-orders|api-keys)(?:/|\.|$)', re.I)


def place_native(html, path):
    """
    在第二个完整内容区后插入单个已有广告，跳转页及非内容页不投放。

    :param html: str，构建后的页面文本
    :param path: str，站内相对路径
    :return: str，调整广告位置后的页面文本
    """
    unit = UNIT.search(html)
    if not unit or 'data-inline-native' in html:
        return html
    if len(UNIT.findall(html)) != 1:
        raise ValueError(f"Duplicate native banner: {path}")
    body = html[:unit.start()] + '@UNIT@' + html[unit.end():]
    wrapper = SHELL.search(body)
    label = 'Advertisement'
    if wrapper:
        match = re.search(r'aria-label="([^"]+)"', wrapper.group())
        if match:
            label = match.group(1)
        body = body[:wrapper.start()] + body[wrapper.end():]
    body = body.replace('@UNIT@', '')
    if EXCLUDE.search('/' + path) or re.search(r'<meta[^>]+http-equiv="refresh"', body, re.I):
        return body
    main = re.search(r'<main\b[^>]*>', body)
    start = main.end() if main else max(0, body.find('</header>'))
    end = body.rfind('</main>')
    if end < start:
        end = body.find('<footer', start)
    if end < start:
        return html
    boundaries = []
    level = 0
    for tag in re.finditer(r'<(/?)section\b[^>]*>', body[start:end], re.I):
        if not tag[1]:
            level += 1
        elif level:
            level -= 1
            if level == 0:
                boundaries.append(start + tag.end())
    pos = boundaries[1] if len(boundaries) >= 2 else end
    script, target = unit.group().split('</script>', 1)
    if not re.search(r'\sasync\b', script):
        script = script.replace('<script ', '<script async ', 1)
    slot = (f'<aside data-inline-native aria-label="{label}" '
            'style="box-sizing:border-box;width:min(100%,1080px);margin:32px auto;'
            'padding:0 16px;clear:both;grid-column:1/-1;text-align:center;overflow-wrap:anywhere">'
            f'<small style="display:block;margin-bottom:8px">{label}</small>'
            f'{target.strip()}{script}</script></aside>')
    return body[:pos] + slot + body[pos:]


def optimize_pages(directory):
    """
    仅更新输出目录内含原生广告的静态网页。

    :param directory: str，站点构建目录
    :return: None，文件就地更新
    """
    root = Path(__file__).resolve().parent / directory
    for page in root.rglob('*.html'):
        html = page.read_bytes().decode('utf-8')
        result = place_native(html, page.relative_to(root).as_posix())
        if result != html:
            page.write_bytes(result.encode('utf-8'))
