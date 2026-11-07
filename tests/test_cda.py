"""HL7 CDA documents (discharge summaries) shown with their bundled stylesheet, or as plain sections."""
import base64
import io
import re
import zipfile

from conftest import PDF
from test_web import _upload

from curator import cda

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')

CDA = b'''<?xml version="1.0" encoding="utf-8"?><?xml-stylesheet type="text/xsl"\thref="default.xsl"?>
<ClinicalDocument xmlns="urn:hl7-org:v3"><title>Discharge Summary</title>
<component><structuredBody>
<component><section><title>Medications</title><text><table><thead><tr><th>Drug</th></tr></thead>
<tbody><tr><td>Made-up-ol 5 mg</td></tr></tbody></table></text></section></component>
<component><section><title>Plan</title><text><paragraph>Review in clinic<br/>two weeks</paragraph></text>
<entry><observationMedia><value mediaType="image/png"><reference value="logo.png"/></value></observationMedia></entry>
</section></component>
</structuredBody></component></ClinicalDocument>'''

XSL = b'''<?xml version="1.0"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:n1="urn:hl7-org:v3">
<xsl:output method="html"/>
<xsl:template match="/"><html><body><img src="logo.png"/><h1><xsl:value-of select="n1:ClinicalDocument/n1:title"/></h1>
<xsl:for-each select="//n1:section"><h2>styled <xsl:value-of select="n1:title"/></h2></xsl:for-each></body></html>
</xsl:template></xsl:stylesheet>'''

# A stylesheet that tries to read a local file: access control must stop it.
XSL_READS_FILE = XSL.replace(b'<xsl:value-of select="n1:ClinicalDocument/n1:title"/>',
                             b'<xsl:value-of select="document(\'/etc/hostname\')"/>')


def _zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in files:
            z.writestr(zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0)), data)
    return base64.b64encode(buf.getvalue()).decode()


def _export(files):
    return ('<?xml version="1.0" encoding="ISO-8859-1"?>\n<BPSEHRV2><BPSVersion>1.13</BPSVersion>\n'
            '<Demographics>\n<Patient><FIRSTNAME>Testy</FIRSTNAME><SURNAME>Cda</SURNAME><DOB>01/02/1950</DOB></Patient>\n'
            '</Demographics><CorrespondenceIn>\n'
            '<Document><DOCUMENTID>3</DOCUMENTID><CORRESPONDENCEDATE>03/01/2020</CORRESPONDENCEDATE>'
            '<CONTACTNAME>Hospital</CONTACTNAME><CATEGORY>Discharge Summary</CATEGORY><SUBJECT>Discharge</SUBJECT>'
            f'<DocumentPage><PageNo>1</PageNo><DocType>CDA</DocType><FileName></FileName><Content>{_zip(files)}</Content>'
            '</DocumentPage></Document>\n</CorrespondenceIn>\n</BPSEHRV2>\n').encode('iso-8859-1')


def test_is_cda():
    assert cda.is_cda(CDA)
    assert cda.is_cda(b'<?xml version="1.0"?><!-- x --><v3:ClinicalDocument xmlns:v3="urn:hl7-org:v3"/>')
    assert not cda.is_cda(b'<?xml version="1.0"?><BPSEHRV2/>')
    assert not cda.is_cda(PDF)


def test_cda_with_bundled_stylesheet(client):
    wid, _ = _upload(client, _export([('doc.XML', CDA), ('default.xsl', XSL), ('logo.png', PNG),
                                      ('sig.XML', b'<signedPayload/>')]), 'cda.xml')
    r = client.get(f'/w/{wid}/doc/bpdoc-3/part/0')
    page = r.get_data(as_text=True)
    assert r.mimetype == 'text/html' and 'sandbox' in r.headers['Content-Security-Policy']
    assert 'styled Medications' in page and 'Discharge Summary' in page
    assert re.search(r'<img src="data:image/png;base64,[A-Za-z0-9+/=]+"', page)
    # the download is unchanged: the document's own file
    assert client.get(f'/w/{wid}/doc/bpdoc-3/part/0?download=1').data == CDA


def test_cda_without_stylesheet_shows_plain_sections(client):
    wid, _ = _upload(client, _export([('doc.XML', CDA)]), 'cda.xml')
    page = client.get(f'/w/{wid}/doc/bpdoc-3/part/0').get_data(as_text=True)
    assert '<h2>Medications</h2>' in page and '<td>Made-up-ol 5 mg</td>' in page
    assert 'Review in clinic<br>two weeks' in page and 'styled' not in page


def test_stylesheet_cannot_read_files_and_falls_back():
    assert cda.run_stylesheet(XSL_READS_FILE, CDA) is None
    kind, page = cda.render(CDA, {'default.xsl': XSL_READS_FILE})
    assert kind == 'plain' and '<h2>Plan</h2>' in page


def test_stylesheet_cannot_use_external_entities():
    xml = (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/hostname">]>'
           b'<ClinicalDocument xmlns="urn:hl7-org:v3"><title>&e;</title></ClinicalDocument>')
    page = cda.run_stylesheet(XSL, xml)
    host = open('/etc/hostname', 'rb').read().strip()
    assert page is None or host not in page


def test_broken_stylesheet_falls_back():
    kind, _ = cda.render(CDA, {'default.xsl': b'<not-xsl'})
    assert kind == 'plain'
