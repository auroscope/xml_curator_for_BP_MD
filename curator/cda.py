"""HL7 CDA documents (e.g. hospital discharge summaries), shown as their own stylesheet lays them out.

BP keeps a CDA attachment as a ZIP: the CDA XML first, then usually the sender's XSLT stylesheet (named in the
document's <?xml-stylesheet?> instruction), any pictures it refers to (a logo) and a signature file. The
stylesheet is applied on the server, in a separate process with file and network access denied and with time
and memory limits (cda_worker.py); pictures from the ZIP are embedded as data: URLs so the page needs nothing
else. When there is no stylesheet, or it fails, the sections are shown as plain headings, text and tables.
"""
import base64
import html
import os
import re
import struct
import subprocess
import sys

CDA_NS = 'urn:hl7-org:v3'
WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cda_worker.py')
TIMEOUT = 20                       # seconds
MAX_XSL = 5 * 1024 * 1024
MAX_XML = 20 * 1024 * 1024

_IMAGE_TYPES = {'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'gif': 'image/gif',
                'bmp': 'image/bmp'}
_STYLESHEET_PI = re.compile(rb'<\?xml-stylesheet\b([^?]*)\?>')
_HREF = re.compile(rb'''href\s*=\s*["']([^"']+)["']''')


def is_cda(data):
    """True for an HL7 CDA document (root element ClinicalDocument)."""
    head = data[:4096]
    head = re.sub(rb'<\?.*?\?>|<!--.*?-->', b'', head, flags=re.S)
    m = re.search(rb'<([A-Za-z_][\w.-]*:)?([A-Za-z_][\w.-]*)[\s>/]', head)
    return bool(m) and m.group(2) == b'ClinicalDocument'


def _base(name):
    return name.replace('\\', '/').rsplit('/', 1)[-1].lower()


def find_stylesheet(data, files):
    """The stylesheet the document names, else the only .xsl/.xslt file in the ZIP, else None."""
    by_name = {_base(n): d for n, d in files.items()}
    for m in _STYLESHEET_PI.finditer(data[:4096]):
        href = _HREF.search(m.group(1))
        if href:
            name = _base(href.group(1).decode('utf-8', 'ignore'))
            if name in by_name:
                return by_name[name]
    sheets = [d for n, d in files.items() if _base(n).endswith(('.xsl', '.xslt'))]
    return sheets[0] if len(sheets) == 1 else None


def run_stylesheet(xsl, data):
    """HTML bytes from the stylesheet, or None when it fails, is too big or takes too long."""
    if len(xsl) > MAX_XSL or len(data) > MAX_XML:
        return None
    payload = struct.pack('>Q', len(xsl)) + xsl + struct.pack('>Q', len(data)) + data
    try:
        p = subprocess.run([sys.executable, '-I', WORKER], input=payload, capture_output=True, timeout=TIMEOUT,
                           env={'PATH': os.environ.get('PATH', '/usr/bin:/bin')})
    except (subprocess.TimeoutExpired, OSError):
        return None
    return p.stdout if p.returncode == 0 and p.stdout.strip() else None


def embed_images(page, files):
    """Point <img src="logo.png"> (and similar) at the picture from the ZIP, as a data: URL."""
    images = {}
    for n, d in files.items():
        ext = _base(n).rsplit('.', 1)[-1]
        if ext in _IMAGE_TYPES:
            images[_base(n)] = f'data:{_IMAGE_TYPES[ext]};base64,'.encode() + base64.b64encode(d)

    def repl(m):
        uri = images.get(_base(html.unescape(m.group(3).decode('utf-8', 'ignore'))))
        return m.group(1) + m.group(2) + uri + m.group(2) if uri else m.group(0)

    return re.sub(rb'''(\bsrc\s*=\s*)(["'])([^"']*)\2''', repl, page, flags=re.I)


# ---- plain fallback --------------------------------------------------------------------------------------

def _q(tag):
    return f'{{{CDA_NS}}}{tag}'


def _local(el):
    return el.tag.rsplit('}', 1)[-1] if isinstance(el.tag, str) else ''


def _inline(el):
    """Text of a narrative element with <br/> as line breaks."""
    out = [html.escape(el.text or '')]
    for c in el:
        out.append('<br>' if _local(c) == 'br' else _inline(c))
        out.append(html.escape(c.tail or ''))
    return ''.join(out)


def _narrative(el):
    out = []
    for c in el:
        name = _local(c)
        if name == 'table':
            rows = []
            for tr in c.iter(_q('tr')):
                cells = ''.join(f'<{_local(td)}>{_inline(td)}</{_local(td)}>' for td in tr
                                if _local(td) in ('td', 'th'))
                rows.append(f'<tr>{cells}</tr>')
            out.append('<table class="rtf-table">' + ''.join(rows) + '</table>')
        elif name == 'list':
            items = ''.join(f'<li>{_inline(i)}</li>' for i in c if _local(i) == 'item')
            out.append(f'<ul>{items}</ul>')
        elif name in ('paragraph', 'content', 'caption'):
            out.append(f'<p>{_inline(c)}</p>')
        elif name == 'br':
            out.append('<br>')
        elif name:
            out.append(_narrative(c))
        if (c.tail or '').strip():
            out.append(f'<p>{html.escape(c.tail.strip())}</p>')
    if (el.text or '').strip():
        out.insert(0, f'<p>{html.escape(el.text.strip())}</p>')
    return ''.join(out)


def plain_html(data):
    """Document title, then each section's title and narrative. Raises ValueError when the XML cannot be read."""
    from lxml import etree
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    try:
        root = etree.fromstring(data, parser)
    except etree.XMLSyntaxError as e:
        raise ValueError(str(e)) from e
    out = []
    title = root.find(_q('title'))
    if title is not None and (title.text or '').strip():
        out.append(f'<h1>{html.escape(title.text.strip())}</h1>')
    for sec in root.iter(_q('section')):
        depth = sum(1 for a in sec.iterancestors(_q('section')))
        t = sec.find(_q('title'))
        if t is not None and ''.join(t.itertext()).strip():
            h = min(2 + depth, 6)
            out.append(f'<h{h}>{html.escape("".join(t.itertext()).strip())}</h{h}>')
        text = sec.find(_q('text'))
        if text is not None:
            out.append(_narrative(text))
    return '\n'.join(out)


def render(data, files):
    """('stylesheet', html bytes) or ('plain', body html str)."""
    xsl = find_stylesheet(data, files)
    if xsl is not None:
        page = run_stylesheet(xsl, data)
        if page is not None:
            return 'stylesheet', embed_images(page, files)
    return 'plain', plain_html(data)
