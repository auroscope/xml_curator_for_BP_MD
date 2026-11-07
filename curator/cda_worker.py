"""Apply a CDA document's bundled XSLT stylesheet, in a separate process (see cda.py).

Run as a script with the interpreter's -I flag so that nothing from the working directory is imported. Reads
two length-prefixed byte strings from stdin (stylesheet, document) and writes the HTML to stdout. Exit code 2
means the transform failed; the message goes to stderr.

The stylesheet comes from inside the uploaded export, so it is treated as untrusted:
- no DTDs, external entities or network access when parsing either input;
- XSLT access control denies reading and writing files and the network (document(), xsl:include/import of
  other files, exsl:document);
- cda.py runs this process with a time limit and a memory limit.
"""
import struct
import sys


def _read(stream):
    (n,) = struct.unpack('>Q', stream.read(8))
    return stream.read(n)


def transform(xsl, xml):
    from lxml import etree
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False,
                             huge_tree=False)
    style = etree.fromstring(xsl, parser)
    xslt = etree.XSLT(style, access_control=etree.XSLTAccessControl.DENY_ALL)
    result = xslt(etree.fromstring(xml, parser))
    out = str(result).encode('utf-8')          # the page is served as UTF-8 whatever xsl:output says
    if not out.strip():
        raise ValueError('the stylesheet produced no output')
    return out


MEMORY_LIMIT = 1024 * 1024 * 1024             # bytes of address space


def main():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    except (ImportError, ValueError, OSError):
        pass
    stdin = sys.stdin.buffer
    xsl, xml = _read(stdin), _read(stdin)
    try:
        out = transform(xsl, xml)
    except Exception as e:                     # lxml raises several error types; all mean "use the fallback"
        sys.stderr.write(f'{type(e).__name__}: {e}'[:500])
        sys.exit(2)
    sys.stdout.buffer.write(out)


if __name__ == '__main__':
    main()
